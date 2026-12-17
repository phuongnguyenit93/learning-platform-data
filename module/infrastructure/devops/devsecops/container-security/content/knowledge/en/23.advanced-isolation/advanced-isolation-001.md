# When Default Isolation Fails to Meet the Threat Model

> **Chapter:** Advanced Isolation  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Focus:** Evaluating the trust boundaries of default Linux containers; identifying when shared-kernel isolation is no longer sufficient; choosing among hardening, user namespaces/rootless, sandboxed runtimes, lightweight VMs/microVMs, VMs, dedicated nodes or clusters, and confidential computing; and conducting practical verification on Docker/Kubernetes.  
> **Practice Principle:** Perform exercises only on synthetic data or authorized sandboxes. Do not run kernel exploits, attempt container escapes, or deploy privileged Pods, dangerous hostPath mounts, host networking, or cluster-wide RuntimeClass/CRI changes for testing. Examples containing placeholder images/digests **must not be deployed verbatim**.

A Linux container uses namespaces, cgroups, Linux capabilities, seccomp, and other control mechanisms to create a relatively isolated execution environment. This is an effective foundation for many moderately trusted applications. However, **a default container is not a separate virtual machine**: multiple containers still share the node's kernel. A kernel bug, misconfigured privilege assignment, accidental host path mount, or overly broad service account can allow an incident in one workload to impact other workloads.

Therefore, the architectural question is not **"Are Docker or Kubernetes secure?"**, but rather:

> **Given the specific assets, adversaries, granted permissions, and consequences of this system, is the default isolation boundary still sufficient, or must a more independent boundary be added?**

For example: an internal web service with audited source code that processes routine requests and stores no sensitive data may be suitable for a hardened container. Conversely, a CI platform running code submitted by untrusted users, a multi-tenant service with strict boundary-containment requirements, or a workload holding high-privilege decryption keys may require a sandboxed runtime with its own kernel, a dedicated VM/cluster, tighter identity/storage policies, or a confidential computing environment depending on the threat model.

**There is no "completely isolated" solution.** MicroVMs still depend on the hypervisor and host management plane; sandboxed runtimes still have an attack surface; dedicated nodes still carry network/storage/identity risks; TEEs do not fix application bugs on their own. A sound decision requires documented assumptions, residual risks, verification criteria, and operational viability.

## Learning Objectives

After this lesson, learners will be able to:

1. Describe the boundaries in a Linux container: namespaces, cgroups, capabilities, seccomp, AppArmor/SELinux, user namespaces, and the host kernel.
2. Identify *model-level* gaps that hardening only mitigates rather than eliminates: shared kernel, host integration, multi-tenant resource sharing, data access paths, and API permissions.
3. Write a threat model based on assets, attacker entry points, initial privileges, trust assumptions, attack paths, consequences, and risk appetite.
4. Recognize signs that warrant evaluating enhanced isolation: executing untrusted code, cross-tenant workloads, regulatory/data residency requirements, kernel/host privileges, high data sensitivity, or severe compromise consequences.
5. Distinguish rootless containers, user namespace remapping, restricted Pods, and sandboxed runtimes; avoid equating these solutions with VMs that have an independent kernel.
6. Compare gVisor, Kata Containers/microVMs, hypervisor VMs, dedicated nodes/clusters, and confidential containers across trust boundaries, compatibility, performance, and cost.
7. Understand the roles of `RuntimeClass`, CRI runtime handlers, node scheduling, admission policies, workload identity, and network/storage isolation in Kubernetes.
8. Recognize why taints/tolerations, node affinity, or separate namespaces **do not by themselves create a security boundary** between tenants.
9. Design defense-in-depth for image/supply chain, RBAC, ServiceAccounts, secrets, networking, storage, runtime, and incident response.
10. Build an access/threat matrix and make risk-based decisions rather than choosing technology by product name alone.
11. Conduct static reviews, offline simulations, and safe metadata checks without requiring exploits or cluster-admin privileges.
12. Establish acceptance criteria, metrics/negative tests, rollback plans, and runbooks for when sandbox or node isolation fails.

## 1. What Does Default Container Isolation Actually Protect?

### 1.1. A Container Does Not Boot Its Own Kernel

In the common Linux container architecture:

```mermaid
flowchart TB
  H["Physical host / virtual machine node"]
  K["A shared Linux host kernel"]
  R["Container runtime / CRI / kubelet"]
  A["Container A: web app"]
  B["Container B: batch worker"]
  C["Container C: another tenant"]
  H --> K
  K --> R
  R --> A
  R --> B
  R --> C
```

Containers have certain system "views" and permissions separated; the underlying operating system still provides syscalls and resource management. Consequently:

- A bug in **application** A can often be contained within container A if control layers are properly configured.
- A bug in the **kernel/shared runtime** can cross this boundary depending on the vulnerability, privileges, and exploitation mechanism.
- A container granted `--privileged`, host root mounts, the Docker socket, or broad kernel capabilities can break many baseline assumptions.
- A non-root container can still cause harm via mounted credentials, API RBAC, networking, and shared data.

The difference between a container and a VM lies in the **kernel boundary and trust domain**, not "containers are easy to attack so they should never be used." In practice, hardened containers are sufficient for many workloads, and misconfigured VMs can still be compromised.

### 1.2. Common Namespaces

| Linux namespace | What view/resource is separated? | What it does not solve |
|---|---|---|
| Mount | Mount table and filesystem view | Does not block hostPath or host mounts granted to the container |
| PID | Process identifier tree | Does not prevent impact via kernel flaws or privilege/hostPID |
| Network | Interfaces, routing, ports, network stack context | Does not replace Kubernetes NetworkPolicy or block egress through misconfigured CNI |
| IPC | Certain inter-process communication resources | Does not replace auth when containers in the same Pod use networking/shared volumes |
| UTS | Hostname/domain name | Not a data-sensitivity boundary |
| User | UID/GID and capabilities mapping per user namespace | Does not create a separate kernel; does not automatically block all kernel bugs |
| Cgroup | Cgroup namespace hides part of the cgroups view | Does not enforce limits on its own; requires controllers/limits |
| Time | Certain clock offset views when supported | Does not comprehensively isolate wall-clock/security policy |

Linux namespaces do not encompass every kernel resource: certain interfaces, device capabilities, kernel subsystems, filesystem mounts, or host integrations can remain shared interaction paths. Runtime and kernel versions determine the exact details.

### 1.3. Cgroups Are Resource Controls, Not a "Security Wall"

Cgroups help limit CPU, memory, PIDs, and certain resource budgets when supported by the kernel/runtime. They are crucial for mitigating:

- Cascading memory exhaustion/OOM.
- Fork bombs/process-count abuse.
- CPU contention between workloads.
- Uncontrolled resource consumption.

However, cgroup limits do not **encrypt data**, do not block all side channels, do not substitute for kernel memory safety, and do not guarantee absolute QoS in every scenario. A tenant within quota limits can still exploit a buggy kernel component or egress to sensitive services if networking/RBAC permits.

### 1.4. Linux Capabilities and `privileged`

A root process inside a container can still have its capabilities restricted. Some examples:

- `CAP_SYS_ADMIN` has an exceedingly broad scope and must be strictly restricted.
- `CAP_NET_ADMIN` can modify network settings within the corresponding namespace.
- `CAP_SYS_PTRACE` relates to process observation/debugging capabilities under certain conditions.
- `CAP_DAC_OVERRIDE` can bypass portions of DAC checks within privilege scope.
- `CAP_CHOWN` allows changing file ownership under certain conditions.

Exactly which operations a capability permits also depends on user namespaces, the kernel, and LSMs. Setting `privileged: true` or granting broad capabilities can turn a container into a high-privilege infrastructure component; never use it merely to resolve `Permission denied` or run a debugging utility.

### 1.5. Seccomp, LSM, and Root Filesystem

Commonly used layers:

- **Seccomp:** Reduces the syscall surface via a profile; `RuntimeDefault` is a baseline starting point if supported by the runtime.
- **AppArmor/SELinux:** Mandatory access control via profiles/labels/policies to restrict access to host/filesystems/processes.
- **`no_new_privs`/`allowPrivilegeEscalation: false`:** Restricts certain privilege-escalation paths across `exec`.
- **`readOnlyRootFilesystem: true`:** Prevents writes to the container root filesystem, though writable volumes still exist.
- **`capabilities.drop: ["ALL"]`:** Drops Linux capabilities, adding back only genuinely required and reviewed capabilities.
- **`runAsNonRoot` + numeric UID:** Reduces process privileges without creating a kernel boundary.

These controls **reduce attack surface and impact**; they do not prove that no kernel flaws remain or that every data path is isolated.

### 1.6. A Pod Is Not a Separate VM per Container

In Kubernetes, containers in the same Pod typically **share the network namespace** and may share volumes; the PID namespace can also be shared by configuration. A high-privilege sidecar can alter the threat model of an application container. Differing container names or images **do not** automatically separate trust domains:

- Pod localhost is reachable between containers.
- Shared volumes may contain secrets or credential data.
- Pod-level Linux group/security settings affect multiple containers.
- Sidecar/mutating webhook injection can add mounts/credentials post-render.

If two components genuinely belong to two separate tenants, do not place them in the same Pod and expect the container boundary to behave like two isolated VMs.

## 2. Trust Boundaries: Distinguishing "What Is Visible" from "What Can Be Impacted"

### 2.1. A Realistic Trust Boundary Diagram

```mermaid
flowchart LR
  U["Untrusted input / code / tenant"]
  APP["Application process"]
  NS["Linux namespaces, cgroup, seccomp, LSM"]
  K["Host kernel + CRI"]
  NODE["Node & peer Pods"]
  API["Kubernetes API / RBAC"]
  DATA["PVC / shared data / secrets"]
  NET["Network & cloud metadata"]
  U --> APP
  APP --> NS --> K --> NODE
  APP --> API
  APP --> DATA
  APP --> NET
```

An attacker does not necessarily need a "container escape" to cause a severe incident:

1. Achieve RCE in the app and read the mounted ServiceAccount token.
2. Use broad RBAC to read Kubernetes Secrets or create a privileged Pod.
3. Read another tenant's shared PVC via misconfigured groups/ACLs.
4. Query the cloud metadata endpoint and obtain a cloud identity.
5. Attack internal services via unrestricted egress.
6. Abuse imagePullSecrets, CI tokens, or registry credentials with push permissions.

Therefore, **upgrading runtime isolation** is only part of the answer. If credentials remain overly broad, a microVM will not prevent API abuse permitted to the app.

### 2.2. Three Planes to Examine

| Plane | Examples | Primary control layers |
|---|---|---|
| Data plane | Process syscalls, files, network, kernel, volumes | Namespaces/LSM/seccomp/VM/NetworkPolicy/ACLs |
| Control plane | Kubernetes API, admission, controllers, CRI operations | RBAC, API authn/authz, admission, audit, HA |
| Supply chain | Image registry, build runners, SBOM, CI secrets, provenance | Scanning, signed digests, runner isolation, secret scopes |

If control-plane credentials are leaked, an attacker can bypass data-plane boundaries by creating new workloads through the API (depending on RBAC and admission). If an image is replaced with a malicious artifact, a hardened runtime can reduce the blast radius but cannot guarantee that data the app is authorized to read is protected from that malicious code.

### 2.3. Risk by Tenant Relationship

- **Single trusted team, multiple microservices:** Hardened shared-kernel containers with policy and monitoring may be acceptable.
- **Multiple teams within one organization:** Tighter RBAC and network/secret/storage isolation are needed; evaluate the impact if one team is compromised.
- **Multiple customers/tenants with differing trust levels:** A shared kernel may exceed risk appetite; consider sandboxed runtimes, VMs, or node/cluster isolation.
- **User-provided code / plugins / untrusted CI:** Assume code may be malicious by default; require strong sandboxing and strict egress/credential/lifetime limits.
- **Confidential regulated workloads:** Beyond runtime, evaluate memory encryption, attestation, key release, data lifecycle, and the cloud operator threat model.

Do not decide based solely on Pod counts or namespace names. **Who controls the code and who bears the compromise impact** matter more than container count.

### 2.4. Impact of Mistakes

A container escape on a node running only synthetic data has a different impact than an escape on a node holding:

- High-privilege ServiceAccount/metadata credentials.
- KMS keys, database encryption keys, HSM access.
- HostPath or CSI volumes containing other customers' data.
- Container runtime sockets or kubelet credentials.
- Network paths to control-plane/admin systems.
- Billing, payments, or authentication workloads.

Risk is evaluated as **likelihood × impact** (which can use a qualitative scale), not merely the CVSS score of a kernel bug.

## 3. Write a Threat Model Before Choosing Technology

### 3.1. Minimum Inputs

| Component | Questions to answer |
|---|---|
| Asset | Which data, credentials, or availability must be protected? |
| Actor | Who can actively submit code, YAML, images, syscalls, or requests? |
| Entry point | Web API, CI job, notebook, plugin, untrusted image, shell? |
| Initial privilege | UID/GID/capabilities, SA RBAC, volumes, network egress? |
| Trust boundary | Where are App→container→kernel→node→cluster→cloud IAM boundaries? |
| Attack path | Are there paths to read secrets/hostPath/API/metadata or kernel surfaces? |
| Consequence | Data leak, lateral movement, integrity corruption, DoS, host takeover? |
| Existing mitigations | PSA, seccomp, userns, NetworkPolicy, isolation runtime, monitoring? |
| Residual risk | After mitigations, what can still happen and who accepts it? |
| Verification | What technical evidence measures assumptions without needing exploits? |

### 3.2. Example A — Moderately Trusted Internal API

**Workload:** A REST API developed by an internal team, image signed through CI, does not run user-supplied code, and customer data is separated via application authorization and dedicated PVCs.

**Attacker:** Can send HTTP input and potentially exploit app bugs; cannot directly push arbitrary images or create Pods.

**Reasonable initial design:** Restricted Pod, non-root, drop capabilities, RuntimeDefault seccomp, read-only rootfs if compatible, no SA token mounted when unneeded, scoped RBAC, NetworkPolicy/egress, secrets management, isolated PVCs, and runtime monitoring.

**Escalation trigger:** If the API processes top-secret data, runs on nodes alongside untrusted tenants, or adds untrusted code execution, evaluate VMs/sandboxes/dedicated infrastructure. Do not conclude a microVM is always needed for every REST API.

### 3.3. Example B — CI Running Stranger Pull Requests

**Workload:** Builds/tests code from a public repository; contributors can submit arbitrary code in Dockerfiles, test scripts, or build steps.

**Attacker:** Actively controls code executing inside the runner; may attempt to read CI secrets, metadata credentials, sibling jobs, or compromise the node.

**Boundaries to examine:**

1. Does the runner have a Docker socket, privileged mode, or DinD?
2. Is the runner shared/long-lived or ephemeral per job?
3. Are caches/artifacts from other tenants mounted?
4. Does the job have cloud credentials or network access to the control plane?
5. Does the worker have a dedicated VM/microVM or sandboxed container runtime?
6. Is the node recreated/reset after the job according to trust policy?

**Illustrative conclusion:** For arbitrary untrusted code, standard shared-kernel containers are usually **not a sufficiently safe default** when multiple customers share a node and cross-tenant impact is high. Consider disposable VMs/microVMs, network isolation, no ambient credentials, cache partitioning, and node lifecycle management.

### 3.4. Example C — Multi-Tenant Analytics

**Workload:** Users execute custom SQL extensions, notebooks, or self-written Python code.

**Risks:** Access to the host kernel, other tenants' data in RWX shares, GPU/device drivers, outbound networking, and sensitive environment variables.

**Design direction:** Sandbox per tenant/job, stricter egress, identity TTLs, no host devices unless necessary, storage isolation, and quotas. If the workload uses GPUs, you must evaluate **GPU driver/device isolation and DMA/IOMMU**; a separate VM still requires verifying pass-through/vGPU boundaries and does not guarantee them automatically.

### 3.5. Boundary-Based STRIDE Analysis

| STRIDE | Example in a container platform | Appropriate control |
|---|---|---|
| Spoofing | Reusing SA tokens/cloud credentials from another container | Scoped identity, short-lived tokens, no unnecessary mounts |
| Tampering | Writing to shared PVCs, altering image tags, hostPath writes | RO mounts, ACLs, immutable digests, registry protection |
| Repudiation | Unknown which job/tenant called the Kubernetes API | Audit identity, tracing, signed job metadata |
| Information disclosure | Reading host secrets, tenant memory/files/caches | Isolation runtime, no host mounts, network/data segregation |
| Denial of service | Memory/PID/IO contention, kernel panic | Cgroups, quotas, dedicated nodes, rate limits, fault domains |
| Elevation of privilege | Privileged Pods, broad capabilities, kernel exploits | PSA/admission, seccomp/LSM, userns, sandbox/VM boundaries |

STRIDE is a way to organize questions; it **does not by itself prove an attack path is exploitable**. Evidence regarding permissions, exposure, and the specific environment is required.

## 4. Signs That Default Isolation May Be Insufficient

### 4.1. Twelve Signals to Trigger an Architecture Review

1. **Running arbitrary/untrusted code** from customers, contributors, plugins, or data-science notebooks.
2. **Multi-tenant hosts** with mutually untrusted tenants whose data requires strict isolation.
3. **High-impact data/keys**: sensitive PII, financial transactions, authentication, signing keys, regulated records.
4. **Large kernel attack surface**: complex syscall/device/network/FS code paths requiring broad capabilities.
5. **Mandatory host integration**: `privileged`, `hostPID`, `hostNetwork`, hostPath, runtime sockets, device plugins.
6. **High-consequence container escape/lateral movement** because the node hosts privileged workloads or multiple tenants.
7. **Memory confidentiality requirements** against certain threat actors at the host/hypervisor/cloud-operator layer.
8. **Long-lived runners/workers** retaining caches, volumes, or credentials across multiple jobs/tenants.
9. **Weakly isolated shared resources**: cross-tenant RWX PVCs, shared GPUs, kubelet host paths, sockets.
10. **Incident history or security findings** indicating current boundaries have been bypassed or cannot be verified.
11. **Risk appetite/contractual/regulatory requirements** demanding dedicated tenancy, independent kernels, or cryptographic attestation.
12. **Inability to patch** the kernel rapidly while workloads are exposed to untrusted code, or needing stronger fault-domain independence.

A single signal does not automatically dictate using a microVM; it triggers a review to choose **the control matching the attack path**.

### 4.2. Cases Where Better Hardening Alone Is Sufficient

Not every security finding requires changing runtimes:

- Container running as root because the image wasn't fixed → fix UID/capabilities.
- App mounts a ServiceAccount token even though it doesn't use the API → disable auto-mount, reduce RBAC.
- Pod uses `latest` without digest pinning → enforce supply-chain and registry controls.
- Secrets placed in environment variables/logs → fix secrets handling.
- No egress policy → implement CNI NetworkPolicy/proxy enforcement.
- Overly permissive PVC groups/ACLs → segregate data/permissions.
- CI has ambient root credentials → trim permissions, secret scopes, and token TTLs.

Moving to a VM while keeping the flaws above **does not make them disappear**.

### 4.3. Threat Levels by Attacker Control

| Attacker can... | Where should the defense model begin? |
|---|---|
| Only send HTTP requests | Secure coding, input validation, WAF/rate limiting, hardened containers, monitoring |
| Upload files parsed by the app | Parser sandboxing/resource limits, FS/egress isolation, consider enhanced isolation per risk |
| Submit custom WASM/plugins in a restricted runtime | Review language sandbox and host calls, stronger isolation when escape impact is high |
| Run arbitrary native code in a job | Sandbox/microVM/ephemeral VM, no ambient credentials, dedicated fault domain |
| Push images and create Pods directly | Admission/supply-chain+RBAC policies, sandbox classes, and tenant separation |
| Hold root privileges on the host/node | Container boundary is untrusted; focus on host/cluster root controls, VM/cloud isolation, and incident response |
| Control Kubernetes cluster-admin | Many Pod policies can be altered/bypassed; separate admin planes/trust domains and audit |

### 4.4. Asking "What If a Container Escape Occurs?"

An effective thought experiment:

> If an attacker can execute code with the current process privileges, and assuming a kernel/CRI bug exists allowing them to cross the container boundary, which assets on the same node/cluster could be impacted?

There is no need to describe how to exploit the bug. List co-located workloads on the node, credentials, host mount paths, network reachability, data classification, ability to alter runtime sockets, and detection/recovery speed. If the impact exceeds risk appetite, you need to **add boundary separation**, not just raise a benchmark score.

## 5. Risk-Based Isolation Spectrum

### 5.1. Do Not Confuse "Stronger" with "Replacing All Controls"

Options can be pictured from minimal infrastructure changes to adding more independent boundaries:

```mermaid
flowchart TD
  A["Shared-kernel container + least privilege"]
  B["User namespaces / rootless + hardened policies"]
  C["Sandboxed container runtime: userspace kernel or VM boundary"]
  D["Dedicated VM/microVM per tenant/job"]
  E["Dedicated node / node pool / cluster / account"]
  F["Confidential computing + attestation per threat model"]
  A --> B --> C --> D --> E
  E -.->|"Combinable, not a linear rung"| F
  B -.->|"Can complement"| E
  C -.->|"Still needs RBAC/network/storage"| F
```

The diagram does not assert each row is strictly safer across every criterion. For instance:

- gVisor reduces direct exposure to the host kernel but has different compatibility/overhead than a VM.
- Kata adds a guest kernel and hypervisor boundary, yet device/virtio/host integrations remain an attack surface.
- Dedicated nodes separate scheduler/data-plane placement, but **do not separate the Kubernetes control plane** within the same cluster.
- Dedicated clusters/accounts better isolate administrative blast radius, yet provider IAM/shared services remain.
- Confidential containers aim to protect data in use from certain host-level threat actors; they do not automatically make the app, identity, or network secure.

### 5.2. Quick Decision Table

| Solution | Primary boundary | Suitable when | Does not solve automatically |
|---|---|---|---|
| Hardened Linux container | Namespaces/cgroups/LSM/seccomp/capabilities on shared kernel | Trusted code; shared-kernel risk is acceptable | Kernel escapes, excessive API credentials |
| User namespaces/rootless | UID/GID mapping and reduced host-root authority | Reducing container-root risk, nested workloads depending on design | Kernel flaws, host mounts/secret exposure |
| gVisor-like sandbox | Userspace kernel/syscall interception boundary | Less-trusted code needing to limit host kernel syscalls | All kernel/runtime bugs; storage/network identity |
| Kata/microVM sandbox | Guest kernel separated from host kernel via hypervisor | Untrusted code/multi-tenant compute needing clearer OS isolation | Hypervisor/VM escapes, cloud IAM, side channels |
| Per-job VM | Separate guest OS and independent lifecycle | Disposable untrusted CI, stronger per-tenant fault domain | Shared control-plane credentials, poor secret policies |
| Dedicated node/pool | Placement/host separation | High-impact workloads needing to avoid co-resident attackers | Cluster-admin/common control-plane compromise |
| Dedicated cluster/account | Stronger separation of API/control-plane/IAM and data plane | Regulated tenants, separate trust ownership | Shared cloud dependencies, configuration weaknesses |
| Confidential VM/container | Hardware-backed protected memory/attestation on supported platforms | Host/hypervisor confidentiality threat model | Malicious guest apps, compromised tenant API credentials |

### 5.3. Two Axes That Must Not Be Conflated

**Axis A — Compute execution isolation:** The ability of tenant code to impact the host kernel, hypervisor, or peer workloads.

**Axis B — Data/control-plane isolation:** Who has permission to mount volumes, read secrets, call Kubernetes/cloud APIs, create workloads, alter network policies, or access KMS?

A VM with strong compute isolation yet granted a `*:*` cloud IAM role remains dangerous. A hardened container with well-scoped secrets yet placed beside arbitrary untrusted code on a shared kernel still carries residual host-kernel risk.

### 5.4. Weighted Selection Criteria

| Criterion | Evaluation question |
|---|---|
| Attack surface | Which kernel syscalls/devices/networks/filesystems are exposed? |
| Isolation strength | Does it add a guest kernel/hypervisor or only change mappings? |
| Tenant boundary | Does Tenant A share a host kernel/control plane/data share with B? |
| Credential blast radius | Which tokens are issued and what are their TTLs/scopes? |
| Workload compatibility | Does it require ptrace/eBPF/FUSE/GPU/hugepages/host networking? |
| Performance | Cold start, syscall overhead, IOPS, networking latency, memory tax? |
| Operability | Runtime handlers, node images, upgrades, logs, debugging, backups? |
| Recovery | Can VMs/jobs/nodes be quickly recreated/reset and isolated? |
| Assurance | Are there tests, attestation, telemetry, and exact-version vendor support? |
| Cost | Workload density, VM/cluster costs, rollout, and operations? |

Document explicitly **which criteria are hard requirements**: for example, "arbitrary native code from 2 customers must not share a host kernel" cannot be satisfied merely by tuning resource requests/limits.

### 5.5. Scenario Recommendation Matrix (Not Rigid Rules)

| Hypothetical workload | Initial direction | Escalation trigger |
|---|---|---|
| Internal web service, reviewed code | Hardened container + PSA/RBAC/NetworkPolicy | Data sensitivity/tenancy or exploit impact increases |
| Job parsing untrusted files via native parser | Hardened + parser sandbox; consider gVisor/microVM | Parser executes code/untrusted native operations |
| Public pull-request CI | Per-job ephemeral VM/microVM or strong sandbox | Shared-kernel runners hold multiple tenants/secrets |
| SaaS notebook running arbitrary Python | Sandbox per tenant/job + isolated storage/egress | High-value cross-tenant exposure |
| CNI/CSI agent needing host privileges | Dedicated privileged node/system pool + review host controls | Host compromise impacts untrusted workloads |
| Customer-controlled containers | Sandboxed runtime and/or VM per customer | Contractual isolation/escape blast radius too large |
| Highly regulated signer/key service | Dedicated plane, KMS/HSM, possibly confidential compute | Host/cloud operator confidentiality requirement |
| Multi-tenant GPU ML | GPU-aware isolation, driver audit, node/VM strategy | GPU side-channel/device risk unacceptable |

In all cases, image scanning, secrets governance, vulnerability remediation, logging, and incident response remain mandatory.

## 6. "Blast Radius" and Residual Risk Modeling

### 6.1. Assessing Impact Across Boundaries

An incident can impact multiple levels:

```text
Level 0: Process / container
Level 1: Pod / shared volumes and localhost
Level 2: Node kernel / kubelet / peer Pods
Level 3: Namespace / shared PVC / network
Level 4: Kubernetes API / cluster admin plane
Level 5: Cloud account / registry / KMS / other clusters
```

This is solely an impact taxonomy; not every attack path progresses sequentially from Level 0→5. For instance, a mounted cloud IAM token can let an attacker reach cloud assets directly from Level 0 **without needing a container escape**.

### 6.2. Illustrating Two Configurations with the Same Process UID

| Attribute | App A | App B |
|---|---|---|
| Container UID | 10001 | 10001 |
| Privileged | false | false |
| SA token | Not mounted | Mounted |
| RBAC | No API permissions | List/watch Secrets in namespace |
| Volumes | Dedicated PVC | Shared RWX containing other tenants |
| Network egress | Backend API only | Reaches Kubernetes API/cloud metadata |
| Node | Dedicated trusted pool | Shared with untrusted CI jobs |

Although both are non-root, App B has larger attack paths and blast radius. Adding only a microVM for App B while leaving overly broad RBAC/list secrets and shared PVCs in place can still result in major data impact. You must **fix data/control-plane permissions concurrently** with compute isolation.

### 6.3. Attack Surface Reduction vs. Containment

- **Prevention:** Block creating privileged Pods, block unsigned images, prohibit hostPath, review CVEs.
- **Surface reduction:** Seccomp, drop capabilities, network egress restrictions, do not mount tokens.
- **Containment:** Sandbox guest kernels, per-tenant VMs, dedicated nodes/clusters, quotas.
- **Detection:** eBPF/audit/runtime events, anomalous API access, SIEM alerts.
- **Recovery:** Ephemeral runner resets, immutable redeploys, credential rotation, snapshot restores.

Do not collapse everything into a single metric like "container security 95%"; controls measure different dimensions and depend on distinct assumptions.

### 6.4. Accountable Risk Acceptance Policy

An approved architecture should document:

```yaml
# DOCUMENTATION EXAMPLE — not a Kubernetes resource.
risk_decision_id: ISO-RISK-LAB-001
asset: "customer-job-compute"
trust_level: "untrusted-native-code"
attacker_starting_access: "arbitrary-code-inside-job"
impact_if_host-compromised: "cross-tenant-compute-and-secrets"
non-negotiable_requirement: "no-cross-tenant-host-kernel-sharing"
selected_isolation: "per-job-microvm"
additional_controls:
  - "no-ambient-service-account-token"
  - "per-job-ephemeral-storage"
  - "egress-allowlist"
  - "signed-base-image"
  - "tenant-scoped-identity"
residual_risks:
  - "hypervisor-or-guest-breakout"
  - "allowed-application-data-exfiltration"
  - "cloud-control-plane-access-if-IAM-misconfigured"
verification_owner: "platform-security"
review_trigger: "runtime-upgrade-or-severity-one-incident"
approval_status: "needs-review"
```

This template documents **why** microVM was chosen. Do not treat a `selected_isolation` field in a record as proof that the live system actually uses microVMs.

## 7. Container-Level Hardening: Must Come Before or Alongside Advanced Isolation

### 7.1. Baseline for Moderately Trusted Code

A hardened Pod typically prioritizes:

- Images from controlled sources, digest pinning, CVE scanning, and SBOMs.
- Non-root process, explicit numeric UID/GID, appropriate file permissions.
- Drop all Linux capabilities, adding back the absolute minimum only when needed.
- `allowPrivilegeEscalation: false`.
- `seccompProfile: RuntimeDefault`; AppArmor/SELinux profiles where supported.
- `readOnlyRootFilesystem: true` when application-compatible; bounded writable `emptyDir`/PVCs.
- No `privileged`, host namespaces, hostPath, host devices, or runtime sockets.
- No automatic ServiceAccount token mount if the app does not use the Kubernetes API.
- Appropriate CPU/memory/PID resource budgets and quotas.
- Namespace default-deny egress/ingress per CNI support and necessary allowlists.
- Dedicated ServiceAccount with least-privilege RBAC.
- No root/KMS/admin credentials in Pod env or image layers.
- Auditing, rollout/canary/rollback, and runtime detection.

### 7.2. Baseline Pod YAML for Review

```yaml
# REFERENCE CONFIGURATION; image digest/SA are placeholders, do not deploy verbatim.
apiVersion: v1
kind: Pod
metadata:
  name: hardened-service
  namespace: isolation-lab
  labels:
    app: hardened-service
spec:
  serviceAccountName: app-no-api
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    runAsGroup: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/org/api@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
```

**No guarantee this manifest runs immediately:** The `app-no-api` ServiceAccount must exist in the namespace, the image must have a valid digest, and the app must be compatible with non-root/RO rootfs, memory/PIDs, and FS permissions. Cluster Pod Security Admission/RuntimeClass/CSI/NetworkPolicy also affect execution. This example illustrates a **baseline**, not proof of isolation.

### 7.3. Why `readOnlyRootFilesystem` Does Not Hide Credentials

A read-only rootfs prevents writes to the image filesystem; it **does not prevent reading** files mounted at `/var/run/secrets`, does not block writes to RW PVCs, and does not isolate the network namespace from other containers in the Pod. Tokens can still be exfiltrated from a compromised process. Secret scopes/lifetimes, group permissions, and separate identities are still required.

### 7.4. When Hardening Conflicts with Compatibility

An application may need to write caches/logs or bind a low port; solutions:

1. Direct logs to stdout/stderr.
2. Configure caches into a size-limited `emptyDir` or dedicated storage.
3. Use a non-privileged port whenever possible.
4. Remove dependencies requesting `CAP_SYS_ADMIN` if not strictly required.
5. Test startup/cold-start/error paths and profilers in staging.
6. If privileges are still required, place the workload in a **separate operational tier** with approval rather than relaxing the entire namespace.

Do not default to adding capabilities or disabling seccomp to fix errors before identifying the actual syscall/permission involved.

### 7.5. Pod Security Admission and Complementary Policies

PSA `restricted`/`baseline` helps set Pod-level limits for many privileged settings, but does not:

- Control all cloud IAM credentials.
- Automatically verify image signatures.
- Guarantee user namespaces or microVMs are actually in use.
- Prove NetworkPolicy enforcement.
- Protect against all kernel flaws.
- Decide which tenant may mount a PVC based on data classification.

What is needed is a **policy matrix** coordinating PSA, RBAC, signed images, admission for RuntimeClass/host mounts, network/storage controls, and actual runtime evidence.

## 8. User Namespaces and Rootless: Reducing Host-Root Risk Properly

### 8.1. Internal Numeric UID Is Not the Host UID

A user namespace maps UIDs/GIDs inside the container/Pod to different IDs on the host. For example:

```text
Inside namespace: uid 0
Host mapped uid: 100000 (illustrative)

Inside namespace: uid 1000
Host mapped uid: 101000 (illustrative)
```

When supported and properly configured, root inside a user namespace **does not mean host root**, and capabilities are scoped to the user namespace. This reduces the blast radius of some cases where a container process holds UID 0 or manipulates files.

### 8.2. User Namespaces Do Not Provide a Separate Kernel

User namespaces:

- Reduce some host UID/capability authority.
- Can reduce container process attack impact when filesystem mapping is configured correctly.
- Interact with volume/ID mapping, storage, and runtime support.

However:

- They still invoke the host kernel.
- Some userns-related kernel attack surfaces may differ or expand if configured broadly.
- They do not stop cloud API/SA token exfiltration.
- They do not replace NetworkPolicy, SELinux/AppArmor, or seccomp.
- They do not automatically separate cross-tenant workloads into independent VMs.

**"Remapped UIDs" cannot be used as proof of absolute kernel-escape immunity.**

### 8.3. Rootless Docker Differs from Non-Root Containers

| Concept | What changes | What is not guaranteed |
|---|---|---|
| App runs `USER 10001` | Process UID inside container | Docker daemon may still run as root on the host |
| Docker `--user 10001:10001` | Runtime process UID/GID | Does not make the daemon rootless |
| Docker userns-remap | Maps container UIDs to subuids on the host | Does not replace security of all mounts/devices |
| Rootless Docker Engine | Daemon + containers run without host-root by design | All network/storage features compatible or immune to kernel bugs |
| Kubernetes Pod user namespaces | UID/GID mapping for Pods when kernel/runtime/cluster support it | All Pods/PVCs/CSIs work automatically |

Choose the right control for the threat model. If an attacker compromises a container on a rootful Docker host with the Docker socket mounted, running the app as non-root typically does not stop Docker API access if socket permissions allow it.

### 8.4. Kubernetes `hostUsers: false` Is a Conditional Option

Kubernetes supports Pod user namespaces in versions, runtimes, storage, and kernels that meet requirements; an **illustrative** example:

```yaml
# DEPENDS ON KUBERNETES VERSION / RUNTIME / NODE / VOLUME SUPPORT.
# DO NOT APPLY WITHOUT CHECKING FEATURE AND COMPATIBILITY.
apiVersion: v1
kind: Pod
metadata:
  name: userns-lab-demo
  namespace: isolation-lab
spec:
  hostUsers: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.invalid/org/worker@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Do not** assume every Kubernetes version accepts this field or that every node supports mappings. Check:

1. Kubernetes API/schema version and feature support.
2. Kernel capabilities and CRI runtime version.
3. Filesystem/idmapped mounts/CSI/storage compatibility.
4. Pod security policies and incompatible fields.
5. Effective host UID/GID mapping via sanitized platform telemetry.
6. App/sidecar and backup/restore file ownership behavior.

### 8.5. If Volume Ownership Appears "Strange"

Userns/ID mapping can cause `stat` to display different numeric UIDs/GIDs on the host side. Never "fix" this with `chown -R` on a production PVC without understanding the mapping, as it can corrupt data belonging to other workloads. Coordinate with the storage owner, CSI provider, snapshot/restore tests, and migration scope.

### 8.6. Rootless Is Not Automatically a Sandbox for Arbitrary Code

A rootless runner sharing a kernel/node with another tenant still carries a host kernel attack surface and shared-resource network/storage paths. For arbitrary hostile native code, evaluate a sandbox/VM boundary even when rootless is enabled, depending on breakout consequences.

## 9. Seccomp, LSM, Syscalls, and the Host Kernel Attack Surface

### 9.1. Why Does the Syscall Surface Matter?

A native process in a container communicates with the Linux kernel via syscalls. The kernel executes logic across filesystems, networking, memory management, namespaces, IPC, `io_uring`, device handling, and many other subsystems depending on the kernel/version. A bug in a kernel code path can have effects extending beyond the calling process.

This yields two risk-reduction directions:

1. **Reduce callable syscalls/permissions** via seccomp, capabilities, LSMs, rootless/userns, and device restrictions.
2. **Separate the kernel boundary** when the threat model demands it, such as a guest kernel in a VM or a userspace-kernel sandbox with its own mechanisms.

These approaches should be combined rather than picking only one.

### 9.2. `RuntimeDefault` and Custom Seccomp Profiles

Example:

```yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
```

`RuntimeDefault` requests the runtime to apply its default profile; the blocked syscall list and behavior depend on the runtime/version. It is useful as a baseline, yet **is not identical across containerd, CRI-O, and sandbox runtimes**. `Localhost` can reference a node-local profile as supported by Kubernetes, requiring managed lifecycle/configuration.

Custom seccomp profiles can block additional syscalls, but must:

- Be built from legitimate workload behavior, not a single ad-hoc test.
- Test cold starts, high load, failure paths, upgrades, and debug/backup operations.
- Have an owner/version and rollback plan.
- Not force the app to disable the profile entirely because one uncommon syscall was missed.

### 9.3. What Resources Do AppArmor/SELinux Protect?

LSMs can constrain process access to files, capabilities, network operations, or domain transitions by policy. Configurations differ by distribution/runtime:

- AppArmor uses profiles/path-oriented restrictions.
- SELinux uses labels/types and policy-based mediation.

Do not assume every Linux node runs the same LSM or has policy set to `enforcing`. Verify provider/node support, test denials in a sandbox, and check audit data. **Never** disable SELinux/AppArmor cluster-wide just to run an image.

### 9.4. `CAP_SYS_ADMIN` and Host Integrations Alter Assumptions

Many system workloads need to interact with the kernel/host:

- CNI networking agents.
- CSI node plugins.
- Observability/eBPF node agents.
- Device/GPU drivers.
- Debug/forensics components.

They may require host namespaces/mounts or capabilities. Do not place these workloads in the same trust domain as untrusted tenant code on the same node if host compromise consequences are severe. Use dedicated system node pools, minimal hostPath mounts, appropriate seccomp/LSM rules, image signing, and controlled runtime access.

### 9.5. `/var/run/docker.sock` Is an Entry Point to the Runtime Control Plane

A container with the Docker/container runtime socket mounted can control the daemon/runtime within socket and API permissions; in many rootful Docker setups, that access is equivalent to very high host-level privilege. Non-root `runAsUser` does not protect if group/socket permissions still allow API calls.

**Do not mount the runtime socket** into application/CI jobs solely to build images. Prefer remote/isolated builders and least-privilege workload identities. If a product genuinely requires node runtime access, segregate nodes/roles, protect the API, and audit.

### 9.6. eBPF Does Not Mean "Kernel Escape"

eBPF is used for networking/observability/security and has a verifier and permission model that vary by kernel. Privileged eBPF operations can expose additional kernel-facing capabilities if granted to an untrusted tenant.

For node agents requiring eBPF:

- Identify exact kernel features and minimal permissions.
- Do not grant host-wide eBPF privileges to application Pods.
- Separate agent runtimes from untrusted workloads when necessary.
- Verify updates/kernel compatibility and audit.

Do not assume every eBPF agent is inherently dangerous; the risk lies in **privileges and code trust**.

### 9.7. Kernel CVE Threat Modeling Requires the Right Approach

When a kernel/CRI CVE involves namespaces, userns, or filesystems:

1. Identify which kernel/node image/CRI versions are actually affected.
2. Check vendor advisories and exploit prerequisites.
3. Evaluate code trust and node co-tenancy.
4. Patch/replace nodes through the change process.
5. If immediate patching isn't possible, reduce surface/entry paths, isolate untrusted workloads, or move to sandboxes/VMs if feasible.
6. Review runtime telemetry/incident indicators and residual risk.

Do not build proof-of-concept exploits in production to "verify a CVE"; rely on vendor confirmation, inventory, and authorized sandboxes.

## 10. Kubernetes Pods/Namespaces/Nodes: Logical Isolation vs. Security Isolation

### 10.1. A Kubernetes Namespace Is Not a Linux Kernel Namespace

A Kubernetes `Namespace` provides naming/authorization/quota scoping for API resources. It does not automatically:

- Separate Pod kernels.
- Block traffic between namespaces.
- Encrypt shared PVCs.
- Block reading ServiceAccount tokens.
- Partition cloud IAM permissions.
- Prevent the scheduler from placing Pods from multiple namespaces onto the same node.

Conversely, Linux namespaces operate at the kernel process-resource level and do not replace Kubernetes RBAC. The two concepts share a name but serve different purposes.

### 10.2. Taints, Tolerations, and Affinity Are Not Hard Security Boundaries

Kubernetes scheduling controls:

- `nodeSelector` and node affinity help **select nodes**.
- `taints/tolerations` allow/restrict the scheduler when placing Pods per taints, yet a toleration is permission **to be considered during scheduling**, not mandatory node affinity.
- `topologySpreadConstraints` distribute workloads across topologies.
- `RuntimeClass.scheduling` can add nodeSelector/tolerations for the corresponding runtime.

**Limitation:** These mechanisms do not create a hypervisor boundary and do not stop an actor who can modify Pod specs/taints/labels or holds node admin access. For dedicated node requirements, you must combine:

1. Node labels set by a trusted platform and protected from arbitrary kubelet modification via appropriate mechanisms (NodeRestriction/Node authorizer when configured).
2. Admission policies controlling tenant node selectors/affinity/tolerations.
3. RBAC protecting Pod creation and Node/RuntimeClass edits.
4. Dedicated node pool provisioning/host access policies.
5. Corresponding runtime/sandbox, network/storage/IAM controls.

### 10.3. Pod Security Admission Is a Baseline, Not a VM Switch

PSA `restricted` can block many inappropriate privileged Pod settings. However, it does not convert a shared-kernel container into a VM, does not ensure `runtimeClassName` points to a sandbox runtime, and does not perform tenant-aware scheduling on its own.

A sandboxed Pod still requires PSA/runtime hardening within platform compatibility. A VM-based Pod with `hostNetwork`, a shared privileged sidecar, or overly broad cloud IAM still has security gaps.

### 10.4. ServiceAccounts Are a Path Outside the Filesystem/Kernel

When an app suffers RCE, if the Pod has a mounted ServiceAccount token and `list secrets` RBAC, an attacker can call the Kubernetes API over the network even if the container runtime is gVisor/Kata/VM. You need:

- `automountServiceAccountToken: false` for workloads not calling the Kubernetes API.
- Dedicated ServiceAccount per workload/role.
- Minimal RBAC and never granting cluster-admin.
- Short-lived bound tokens/audience-specific projected tokens if needed.
- Scoped cloud workload identity trust policies.
- API auditing and network egress restrictions.

**Reducing credential privileges often delivers major benefits even before changing runtimes.**

### 10.5. Shared PVCs Break Strong Compute Boundaries

Two Pods running in separate VM sandboxes that mount the same RWX share with `0777` group permissions or broad ACLs can still read/modify each other's data. A VM sandbox does not fix POSIX ACLs on an NFS/SMB backend.

Design storage per tenant:

- Separate PVCs/backing stores by trust domain.
- Named ACL/group policies and read-only mounts where appropriate.
- Encryption key management and backup/snapshot isolation.
- No hostPath/raw block host devices outside reviewed use cases.
- Monitor metadata ownership/volume mounts post-admission.

### 10.6. NetworkPolicy Depends on the CNI

NetworkPolicy is an API describing traffic selection/policy. **You cannot assume it is active if the CNI/plugin does not implement enforcement.** A default-deny policy is just YAML if enforcement is missing or network paths bypass CNI scope.

Verify:

1. CNI plugin and network policy implementation.
2. Namespace/Pod selectors and ingress/egress policy types.
3. Required DNS, control-plane, metadata, and registry endpoints.
4. Egress to the cloud metadata server (provider-specific).
5. Pod `hostNetwork`/node-local services and exceptions.
6. Negative connectivity tests inside the sandbox.

Network isolation does not replace compute isolation when multiple tenants share a host kernel.

## 11. RuntimeClass: The Bridge to the Runtime Handler

### 11.1. Kubernetes Does Not Automatically Switch to a Sandbox Just by Setting a Name

`RuntimeClass` is a cluster-scoped resource used to select the container runtime handler corresponding to CRI on nodes. A `RuntimeClass` may point to:

- A standard runtime.
- A sandboxed runtime.
- A VM-based runtime.
- A specialized runtime with distinct scheduling/overhead behavior.

**A name like `runtimeClassName: kata` or `gvisor` does not by itself prove the Pod is running on a guest kernel/microVM.** The platform must configure the right handler, node support, runtime image/version, and verify live behavior.

### 11.2. Example RuntimeClass (Platform-Owned; Do Not Apply in Lab)

```yaml
# CLUSTER-SCOPED ILLUSTRATION. DO NOT CREATE/MODIFY ON A SHARED CLUSTER.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandboxed-lab
handler: sandboxed-handler
overhead:
  podFixed:
    cpu: "100m"
    memory: "128Mi"
scheduling:
  nodeSelector:
    isolation.example.invalid/runtime: sandbox-capable
  tolerations:
    - key: "isolation.example.invalid/sandbox-nodes"
      operator: "Equal"
      value: "true"
      effect: "NoSchedule"
```

The numbers, handler, label, and taint are **hypothetical**, not resource recommendations for specific gVisor/Kata setups. The runtime handler must exist on nodes; `overhead.podFixed` is budgeting for runtime overhead and does not measure the exact cost of every application.

### 11.3. Example Workload Referencing RuntimeClass

```yaml
# REVIEW ONLY: class/SA/image do not exist in the hypothetical cluster.
apiVersion: batch/v1
kind: Job
metadata:
  name: sandboxed-parser
  namespace: isolation-lab
spec:
  backoffLimit: 0
  template:
    spec:
      runtimeClassName: sandboxed-lab
      serviceAccountName: no-api-access
      automountServiceAccountToken: false
      restartPolicy: Never
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: parser
          image: registry.example.invalid/org/parser@sha256:REPLACE_WITH_APPROVED_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: 1
              memory: 512Mi
          volumeMounts:
            - name: input
              mountPath: /input
              readOnly: true
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: input
          configMap:
            name: fake-parser-input
        - name: scratch
          emptyDir:
            sizeLimit: 64Mi
```

**Do not run**: This is a structural sample for discussion. The Job lacks concrete data/commands, and ConfigMap/SA/runtime handler/digest are fake; do not assume flags are enforced by a sandbox runtime identically to the default kernel runtime.

### 11.4. Scheduler and Runtime Must Align

For a Pod to genuinely use a sandbox handler:

1. Cluster admin provisions RuntimeClass with the exact handler.
2. CRI runtime on target nodes has registered that handler and runtime images/components.
3. Labels/taints/affinity direct the Pod to the right node pool.
4. Admission prevents tenants from picking the default runtime when policy mandates sandboxing.
5. Pod creation/kubelet logs/metrics verify the handler was selected and the workload ran properly.
6. CI/static checks validate Pod templates across Deployment/Job/CronJob/StatefulSet.
7. Negative tests verify omitting `runtimeClassName` or swapping to a weaker class outside exceptions is blocked.

A Pod with a schema-valid `runtimeClassName` on a node missing the handler can fail at scheduling/kubelet/runtime. That is a **runtime provisioning error**, not a passing sandbox security check.

### 11.5. `overhead` and QoS Have Operational Impact

Per-Pod/VM sandboxes incur higher CPU/memory overhead than shared-kernel containers. `RuntimeClass.overhead` helps the scheduler and kubelet account for fixed overhead where supported; measure:

- Sandbox/VM creation and startup times.
- Memory/CPU usage of the guest kernel, proxy/shim, and host components.
- Pod/node density and scheduling pressure.
- CPU throttling, OOMs/restarts, disk/network I/O.
- HPA/autoscaling/cluster-autoscaler behavior.

Do not copy `100m/128Mi` from examples as a universal default; it depends on the runtime workload profile.

### 11.6. RuntimeClass Is a High-Impact Control

Tenants should only be allowed to select a RuntimeClass matching their workload classification. If using admission to enforce `runtimeClassName`, the policy must:

- Check **default omission** (missing field).
- Check allowed values per namespace/SA/data classification.
- Check injected containers and controllers' Pod templates.
- Disallow user-set exception annotations to bypass policy.
- Have a platform owner, expiry, and audit trail.

Cluster-scoped RuntimeClass objects are protected by RBAC. Do not create an "insecure" class for arbitrary tenant selection just to work around compatibility.

### 11.7. RuntimeClass Does Not Replace Node Isolation When Workloads Need Host Devices

Sandbox runtimes vary in device/volume/privilege support. GPUs or complex device-driver passthrough can open boundaries to the host in unique ways. If host-device access is required, evaluate specifics with the vendor/runtime, IOMMU/SR-IOV/vGPU, and node separation; do not assume any RuntimeClass named sandbox supports GPUs safely.

## 12. gVisor-Style Sandboxed Runtimes: Reducing Host Kernel Exposure

gVisor implements many system calls via a userspace kernel layer instead of letting the application directly invoke the full host syscall surface.

### 12.1. Architectural Concept

gVisor is a sandboxed container runtime project with a layer implementing many Linux system calls in userspace (commonly called the **userspace kernel** or Sentry). Platform/systrap/KVM integration mechanisms and I/O components vary by version/configuration.

```mermaid
flowchart TB
  A["Untrusted application"]
  B["Sandbox userspace kernel / Sentry"]
  C["I/O proxy / runtime support"]
  D["Host kernel and node"]
  A --> B
  B --> C
  C --> D
```

Compared to standard shared-kernel containers, many syscalls pass through the sandbox interface layer rather than directly executing all code paths in the host kernel as requested by the app. However, **the host kernel still exists**, and sandbox code, proxies, I/O implementations, and kernel communications still have a vulnerability surface.

### 12.2. When Is It Suitable?

- Running untrusted scripts/CI tasks without requiring specialized kernel features.
- Multi-tenant web workers or sandboxed processing needing a POSIX-like Linux environment.
- Workloads that can be tested and tolerate syscall/filesystem/network compatibility differences.
- Reducing the host kernel attack surface without operating a full VM image per job under the chosen model.

### 12.3. Limitations Requiring Testing

| Area | Question |
|---|---|
| Syscalls | Does the app use syscalls not yet fully supported by the sandbox runtime? |
| Network | Do TCP/UDP/DNS, loopback, packet processing, and performance match expectations? |
| Filesystem | Are mount/overlay/FUSE/inotify/io_uring/xattrs/mmap behaviors compatible? |
| Process tools | Are ptrace/profiling/perf/debugging restricted? |
| Devices | Are GPUs, RDMA, block devices, eBPF, or custom kernel modules needed? |
| Performance | Do heavy syscalls/file I/O cause unacceptable latency increases? |
| Isolation | What privileges and security updates apply to the sandbox I/O proxy/host integrations? |
| Operations | Logs, crash dumps, metrics, runtime upgrades/rollbacks, and CVE patching? |

Do not assert specific compatibility or benchmarks from assumptions; measure for your **gVisor version, execution platform, workload, kernel, and storage/network stack**.

### 12.4. gVisor Does Not Mean a Separate Guest Kernel

In gVisor's userspace-kernel model, the sandbox provides many Linux kernel functions to the application, but is not equivalent to a full virtualized Linux guest kernel like Kata/microVMs. This distinction matters when writing a requirement such as "each tenant requires an independent kernel":

- A policy requiring **avoiding direct invocation of many host-kernel syscalls** may fit gVisor.
- A policy requiring **a separate guest kernel isolated by a hypervisor** must evaluate a VM-based runtime such as Kata/microVMs.

Sandbox mechanisms have multiple implementations/version dependencies; never infer blanket guarantees solely from the word "sandboxed."

### 12.5. Data, Identity, and Networking Still Require Separation

Even when code runs under gVisor:

- If the Pod holds a ServiceAccount token, the application can still call the Kubernetes API per RBAC.
- If network egress is open, the app can exfiltrate data it is allowed to read.
- If an RWX PVC is mounted, POSIX ACLs/backend permissions still govern access.
- If inputs contain secrets, processing code can read secrets within the app's granted scope.

Sandboxes mitigate one class of attack paths without fixing credential/IAM logic. Ephemeral identities, eliminating unnecessary mounts, and egress controls remain mandatory for untrusted jobs.

### 12.6. How to Verify Safely

- Cross-check RuntimeClass → CRI handler → supported nodes with the platform owner.
- Inspect runtime versions/configs and vendor docs rather than relying on Pod labels.
- Run app smoke/integration tests in an **authorized sandbox**.
- Measure cold starts, CPU/memory, and file/network I/O on synthetic data.
- Test failure modes and rollbacks; do not run container-escape exploits.
- Verify the effective SA/volumes/network permissions of admitted Pods.

## 13. Kata Containers and MicroVMs: Adding a Guest Kernel/Hypervisor Boundary

### 13.1. Model

Kata Containers places container workloads inside a lightweight virtual machine; a Pod sandbox can run within a VM boundary depending on runtime configuration. The guest kernel handles many process syscalls, while the hypervisor and host-side agents/proxies handle communication with the node.

```mermaid
flowchart TB
  H["Host node / hypervisor and host kernel"]
  V["Lightweight VM boundary"]
  GK["Guest Linux kernel"]
  P["Pod containers / application processes"]
  HS["Host-side VM agent / runtime integration"]
  H --> V --> GK --> P
  H --> HS
  HS --> V
```

**What changes:** Application code does not directly share **the same kernel instance** as in a standard Linux container; it runs under a guest kernel behind a hypervisor boundary. Still, escape possibilities can exist through the hypervisor, virtio devices, guest-host channels, volume/network integrations, or management planes.

### 13.2. What Is a MicroVM?

MicroVM typically refers to a minimal VM that trims emulated hardware/devices/firmware and optimizes startup/footprint compared to traditional full VMs. Some ecosystems use Firecracker or another hypervisor depending on setup. **Kata Containers** is a runtime framework that can support different hypervisors; **Firecracker** is a VMM/microVM implementation. Do not treat the two names as identical products or assume Kata uses Firecracker without checking configuration.

### 13.3. Benefits in an Appropriate Threat Model

- Separates the host kernel from the guest kernel for workloads.
- Reduces certain cross-tenant kernel attack paths when workloads run in separate guest boundaries.
- Creates clearer fault domains for crashes/guest issues within hypervisor support.
- Can sandbox arbitrary code or multi-tenant service Pods when configured properly.
- Enables separate guest OS/kernel patch/lifecycle management depending on the platform.

### 13.4. Limitations and Tradeoffs

| Topic | Mandatory question |
|---|---|
| VM boundary | Does each Pod/job/tenant get its own VM, or do multiple containers share a VM? |
| Guest kernel | How is the kernel image updated/scanned/verified for provenance? |
| Host hypervisor | What are the VMM/hypervisor versions and CVE patch SLAs? |
| Volumes | What semantics and permissions apply to shared mounts/virtio-fs/9p/block pass-through? |
| Network | Where are veth/tap/vsock/network egress policies enforced? |
| Credentials | Do SA tokens/cloud metadata appear inside the guest? |
| Devices | What isolation guarantees exist for GPU/FPGA/accelerator passthrough? |
| Density | What is the VM memory overhead and peak concurrent Pod count? |
| Startup | Do boot/cold-start SLOs hold for short jobs? |
| Debug | Does logging/exec/profiling require adding host privileges? |
| Recovery | Can compromised VMs/jobs be destroyed/recreated cleanly? |

Guest VMs still require image scanning, RBAC, network/storage isolation, and appropriate runtime monitoring; adding a VM changes only the compute boundary.

### 13.5. A Pod with Two Containers Can Share a VM

VM-per-Pod does not mean VM-per-container. An app and sidecar in the same Pod may share the guest VM, localhost/volumes, or Pod workload identity. If two tenants do not trust each other, never pack them into one Pod/guest VM merely because "Kata is enabled."

### 13.6. Firecracker, Kata, and Kubernetes Scheduling

When a platform uses a microVM-based runtime:

1. RuntimeClass handler must point to the correct CRI integration.
2. Nodes must have kernel virtualization support and runtime binaries.
3. Guest kernel/root filesystems must have provenance and a patch process.
4. Networking/CSI/secret injection must be compatible.
5. Scheduler must account for overhead and allowed node pools.
6. Admission must mandate the proper class for untrusted workloads.
7. Health/drift telemetry must confirm VM isolation is actively operating.

Do not run commands to install hypervisors/CRI on a production cluster for a lab exercise.

### 13.7. A VM Sandbox May Still Be Insufficient If Tenants Require External Trust Isolation

Two separate guest VMs on the same host can still share:

- Physical CPU/cache/NUMA/memory controllers (side-channel/fault-domain questions).
- Hypervisor and host management.
- Network/underlying storage infrastructure.
- Cloud IAM/control plane.

If a contract requires dedicated physical tenancy or host-level anti-co-residence, node/host placement separation or dedicated hardware/cloud options beyond microVMs are needed.

## 14. Dedicated VMs, Node Pools, and Clusters: Separating Co-Tenancy and Control Planes

### 14.1. Three Common Separation Tiers

| Design | What is separated? | What is not automatically separated? |
|---|---|---|
| Per-job disposable VM | Guest kernel/lifecycle per job | Physical host/hypervisor/cloud account |
| Dedicated node pool in same cluster | Host kernel and node resources across workload classes | Kubernetes API server, cluster-admin, shared registry/KMS |
| Dedicated Kubernetes cluster/account | API/control plane and cloud IAM per trust domain (if configured properly) | Organization-level IAM/shared services, provider admins, network links |

A tainted node pool does not stop tenants if they can edit Pod tolerations/node selectors; admission/RBAC ownership is required. A separate cluster may still share registry credentials and KMS roles — cross-cluster trust must be reviewed.

### 14.2. Per-Job Ephemeral VMs Are Especially Useful for CI

Safer CI design for arbitrary code:

```text
Untrusted PR:
  -> Scheduler creates a job identity with a TTL.
  -> Provisions a disposable VM/microVM in an isolated node pool.
  -> Pulls a signed base image and secret-free source snapshot.
  -> Builds/tests with an egress allowlist and no registry push credentials.
  -> Exports artifacts through a validated and scanned gate.
  -> Tears down the VM/disk/network identity after the job.
  -> Rotates/revokes scoped temporary credentials, audits run metadata.
```

Key points:

- Avoid reusing workspaces/caches across tenants without key isolation.
- Protect output artifacts from untrusted provenance.
- Never give PR jobs access to signing keys/release tokens.
- Separate trusted release pipelines from untrusted test pipelines.
- Recreate the sandbox after each job instead of trying to "scrub" a long-lived host that ran arbitrary code.

### 14.3. Dedicated Node Pools for Privileged Agents

A CSI/CNI/observability DaemonSet may need host privileges and be unable to run under gVisor/Kata due to node integration requirements. In that case, separate:

- Privileged system workloads onto specialized node pools per product constraints.
- Application tenants onto nodes not hosting unnecessary additional agents.
- Signed agent images, restricted hostPath scopes, node-level LSMs, and auditing.
- Node upgrade lifecycles and short patch SLAs.
- Cluster RBAC/admission protecting rights to deploy/modify DaemonSets.

**Limitation:** Common CNI/CSI agents often must run on nearly every node to provide core functionality, so they cannot always be completely separated from app nodes. Threat models must evaluate the privileges of mandatory co-resident agents and the option of platform-managed components.

### 14.4. Is a Separate Cluster Worth It?

Ask:

1. Does the tenant genuinely require separating cluster-admin/IAM from other tenants?
2. Are there contractual audit/compliance mandates requiring isolation?
3. Can cross-cluster network peering/ingress/egress be restricted?
4. Do shared registries, CI/CD, secrets/KMS, DNS, or observability introduce cross-cluster risks?
5. Are staffing/SLOs sufficient for multi-cluster patching/upgrades/backups/DR?
6. Are workload density and cost acceptable?

Cluster separation reduces some blast radius at the cost of higher operational complexity. Do not proliferate clusters without identity governance, policy-as-code, baselines, and drift detection.

### 14.5. When Dedicated Hosts/Physical Tenancy Are Needed

Some use cases demand anti-co-residence or a host-administrator threat model exceeding runtime/VM capabilities on shared hardware. Consider:

- Dedicated bare-metal hosts.
- Cloud dedicated host/single-tenant hardware options.
- Trusted hardware attestation/secure boot per requirements.
- Host OS/hypervisor patching/auditing and restricted management.

Do not assume every dedicated node pool is a **dedicated physical server**; cloud nodes can be VMs running on shared provider hardware.

## 15. Confidential Containers and TEEs: Protecting Data in Use Under a Specific Model

### 15.1. What Risk Does Confidential Computing Address?

Confidential computing typically uses a Trusted Execution Environment (TEE) or confidential VM technology to protect **memory/data in use** from certain untrusted infrastructure layers, depending on hardware/platform features and the threat model. It can combine remote attestation so an external party verifies workload/TEE measurements before releasing keys.

Commonly cited technologies include AMD SEV-SNP, Intel TDX, and other TEE/secure enclave models; **specific guarantees differ**, including memory isolation, integrity protection, attestation evidence, device/I/O trust, and cloud management.

### 15.2. How It Differs from Standard VM Isolation

VM-based runtimes primarily target isolating guest/host execution. Confidential VMs add memory protection/attestation against adversaries such as host administrators or hypervisor threats under supported hardware models.

Do not conclude:

- "Code running in a TEE cannot be hacked."
- "The system can never leak data."
- "Confidential VMs block all side channels."
- "Remote attestation guarantees the app has no RCE."
- "Kubernetes cluster-admin cannot disrupt the service."

Guest OS/apps still have vulnerabilities; I/O, metadata, side channels, and lifecycle management may fall outside guarantees.

### 15.3. Remote Attestation and Key Release

A conceptual flow:

```mermaid
sequenceDiagram
  participant App as Confidential workload
  participant TEE as TEE / Confidential VM
  participant Att as Attestation verifier
  participant KMS as Key release service
  App->>TEE: Launch guest/workload
  TEE-->>Att: Evidence + platform measurements
  Att->>Att: Verify signature, freshness, policy
  Att-->>KMS: Approved attestation result
  KMS-->>App: Release scoped key over authenticated channel
```

**Critical limitations:** Evidence, nonces/freshness, reference measurements, certificate chains, verifier trust, key binding, and replay protection must all be properly engineered. Attesting the guest/base image does not prove all application secrets/access controls are handled safely.

### 15.4. Considerations When the Cloud/Host Operator Is in the Threat Model

If processed data requires confidentiality from certain privileged infrastructure operators, evaluate:

- Hardware TEE feature support on instances/nodes.
- Guest image signing/measurements and trusted bootstrap.
- Remote attestation verifier/KMS trust policies.
- Side-channel/memory rollback/snapshot migration risks.
- Data ingress/egress, shared volumes, and log redaction.
- Disaster recovery when keys are not released or TEEs are unavailable.
- Update policies: updating the guest kernel/image changes measurements.

Do not deploy TEEs from a single Helm value without provider integration, key lifecycle management, and attestation testing.

### 15.5. Confidential Containers Do Not Replace Cluster Security

In Kubernetes, confidential workloads remain subject to:

- Admission/RBAC/ServiceAccount control planes.
- Image/supply-chain integrity.
- NetworkPolicy/CNI and identity federation.
- Storage ACLs/encryption outside the TEE.
- Node placement, maintenance/HA.
- Secrets logging/backups and incident response.

A Pod inside a confidential VM can still **exfiltrate plaintext itself** if application code is compromised and egress permits. Confidential computing addresses **a specific set of attacker assumptions**, not secure application design.

## 16. Compatibility, Performance, and Cost: Changing Boundaries Changes Operational Assumptions

### 16.1. What Types of Overhead Exist?

| Criterion | Standard hardened container | Sandboxed userspace-kernel | VM/microVM sandbox |
|---|---|---|---|
| Startup | Usually low | May add runtime initialization | Adds VM/guest boot, depending on optimization |
| Memory | App + relatively low runtime overhead | Adds sandbox processes/buffers | Guest kernel, VMM, VM-related memory |
| Syscalls | Primarily host Linux kernel | Mediation/userspace implementation | Guest kernel + virtualization transitions |
| Filesystem | Native mount/runtime storage path | Sandbox I/O layer/compatibility impact | Host-guest shared FS/virtual block path |
| Networking | CNI/kernel path | Sandbox network stack integration | VM networking/tap/vsock/virtio integration |
| Devices | Depends on container/runtime privileges | Often restricts many kernel/device features | Passthrough/virtualization compatibility needs evaluation |
| Debug/profiling | Standard container runtime tooling | Some syscall/tooling restrictions | Guest+host observability integration |
| Security boundary | Shared host kernel | Mediated access to host kernel | Guest kernel/hypervisor separation |

This is a conceptual comparison table, **not a benchmark**. A gVisor configuration for CPU-bound code may sit closer to baseline than syscall-heavy apps, while an optimized microVM has different startup characteristics than a full VM. Measure on target nodes/providers/kernels/drivers.

### 16.2. Workload Benchmarks Must Align with Security Goals

Minimum benchmark scope:

1. **Cold start p50/p95/p99:** From Pod creation to readiness.
2. **Steady-state CPU/memory:** Both app and runtime overhead, scheduler capacity.
3. **Syscall-heavy throughput:** File access/small I/O/process management on fixtures.
4. **Network latency/bandwidth:** DNS, HTTPS, service-to-service, egress proxies.
5. **Storage:** PVC mounts, fsGroup, CSI behavior, large/small file IOPS.
6. **Resilience:** Node restarts, runtime upgrades, guest crashes, and redeploys.
7. **Compatibility:** Seccomp/LSM, DNS, signals, multi-container Pods, init containers, sidecars.
8. **Observability:** Logs, metrics, traces, crash dumps/redaction.
9. **Security posture:** Final Pod spec, RuntimeClass/handler, guest kernel updates, IAM/egress.
10. **Cost:** Node density, VM memory tax, storage/network overhead, operational support.

Do not benchmark against production tenant data or generate heavy load without approval; use synthetic data profiles and quotas.

### 16.3. Metrics Easily Misread

- A `Running` Pod does not prove the sandbox guest VM actually booted with the expected handler.
- Kubernetes `runtimeClassName` indicates only the requested spec choice, not node runtime verification.
- `kubectl top pod` may underreport host-side VM overhead.
- A single idle benchmark reveals nothing about burst concurrency and noisy neighbors.
- Deleting/restoring data from PVCs can skew I/O results due to caching.
- `CPU throttling` from overly tight limits can be mistaken for runtime syscall overhead.
- Image pull latency and init container startup can overshadow VM boot time.

Measure across **multiple runs, identical workload/infra baselines, variance, resource limits, and timestamps**.

### 16.4. Compatibility-Driven Fallback Choices

When an app fails to run under a sandbox runtime:

1. Identify which syscall/FS/network/device requirement failed.
2. Check runtime version/support/known limitations.
3. Try refactoring dependencies or altering storage/network integrations.
4. If falling back to a weaker runtime is required, obtain risk-owner review and compensating controls.
5. For high-risk arbitrary code, **never silently fall back to the shared-kernel default runtime** merely for availability.
6. Consider per-job VMs or dedicated nodes if gVisor/Kata lack a required feature.

Fallbacks must be pre-defined and enforced at admission, never letting a user simply remove `runtimeClassName`.

## 17. Networking, Storage, and Identity After Increasing Compute Isolation

### 17.1. "Not Sharing a Kernel" Does Not Mean "Cannot Call APIs"

Compute sandboxes can still give Pods full TCP/IP connectivity. A compromised app inside a guest VM can still send requests to:

- The Kubernetes API if reachability and credentials/RBAC allow.
- Cloud metadata/instance APIs if egress is unblocked.
- Internal databases/caches if network segmentation is weak.
- Webhook endpoints, artifact stores, secret brokers, and control-plane proxies.

Build a **workload egress matrix** rather than merely applying default-deny while forgetting DNS/registry/KMS needs.

### 17.2. Network Policy and Cloud Metadata

Target policy example for untrusted code:

```text
Allow:
  Approved DNS resolver
  Artifact upload endpoint over HTTPS
  Controlled dependency mirrors if needed by the job

Deny:
  Kubernetes API (unneeded by job)
  Cloud instance metadata (job does not use cloud IAM)
  Internal admin databases
  Other tenants' service endpoints
  Node-local control services
```

Verify actual egress enforcement via CNI/network firewalls/proxies inside the **sandbox**, especially `hostNetwork`/node/external address cases. Do not treat NetworkPolicy as a host-level/hypervisor-wide policy covering every traffic path.

### 17.3. Token/Credential Blast Radius

| Credential | Risk if read by arbitrary code | Better design |
|---|---|---|
| Kubernetes SA bearer token | Call API per RBAC, potentially create/read resources | Do not mount if unused; narrow RBAC, audience/TTL |
| Cloud workload identity token | Exchange for cloud credentials per trust policy | Scoped IAM, federation conditions, no unnecessary injection |
| Registry push token | Push malicious images or overwrite tags | Release pipeline only, scoped short-lived tokens |
| CI signing key | Sign untrusted artifacts | Never grant to untrusted PR jobs; signing service/HSM |
| Database password | Read/modify customer data | Per-job read-only/rate-limited credentials or none |
| API secret in env | Leaked via logs/error dumps/process inspection | Secret broker + policy + redaction/rotation |

Do not claim a short-TTL token is harmless: an attacker can use it immediately while valid. Shrinking blast radius requires reducing both scope and accessibility.

### 17.4. Shared Data/Volumes in Sandboxes

In VM-based containers, data may be exposed via virtio-fs, block devices, CSI volumes, object-store gateways, or other mount paths. Verify:

- Which side enforces file ACLs and `readOnly` mounts?
- Are host-paths/shares shared between tenants?
- Are fsGroup/group mappings and snapshot permissions supported?
- Does the driver mount a privileged host daemon/helper?
- Can data leak via caches, logs, crash dumps, or tempfiles?
- Does job teardown delete/detach storage and revoke access?

A sandboxed VM mounting a permissive RWX `/shared` volume lets Tenant A modify Tenant B's data **without escaping the hypervisor**.

### 17.5. A Pod with a Privileged Sidecar

Moving the main container to a sandbox runtime while an injector adds a sidecar mounting a cloud identity volume or host interface can weaken boundaries:

- Does Pod-level RuntimeClass apply to all containers as expected?
- Does the sidecar share networking/volumes inside the guest?
- What container/guest/host permissions does the sidecar hold?
- Does injection alter securityContext, mounts, or ServiceAccount settings?
- Does validation check the final mutated admitted Pod?

Do not inspect only the main container's source YAML.

### 17.6. Key Release with Confidential Workloads

If KMS issues keys only after attestation, you also need:

- Authenticated channels binding attestation to the key session.
- Fresh nonces/replay protection.
- Trust anchor policies for hardware/TEE/measurements.
- Update flows when guest images/kernels change measurements.
- Revocation/incident response for verifier/KMS compromise.
- Per-tenant data key scoping and auditing.

Never write unencrypted keys into images, Pod annotations, or CI logs to "troubleshoot attestation."

## 18. Supply-Chain Security and Vulnerability Response for Sandbox Runtimes

### 18.1. Increasing Isolation Expands the Patch Inventory

For shared-kernel Pods, patch inventory already includes:

- Application dependencies/image packages.
- Host OS/kernel and container runtime/CRI.
- CNI/CSI, kubelet, API server.

With sandboxing, add:

- Userspace kernel/sandbox runtime components.
- VMM/hypervisor and host-side agents/proxies.
- Guest kernel/rootfs images when VM-based.
- Runtime handler configs, guest image digests/cert trust.
- Confidential TEE firmware/attestation agents/verifiers when used.

**An outdated sandbox runtime can introduce additional attack surface**, even though the original goal was stronger isolation.

### 18.2. Provenance for Guest Kernels and Base Images

For Kata/microVMs:

1. Maintain an inventory of guest kernel image digests/build IDs.
2. Verify download sources and signatures/attestations when supported.
3. Assign owners, vulnerability advisory reviews, and patch SLAs.
4. Run regression tests for guest boot, PVC/network, and resource overhead.
5. Maintain staged rollouts/canaries and rollbacks.
6. Have an incident plan when hypervisor/runtime CVEs strike.

Do not scan only the **application OCI image** while ignoring the guest kernel/rootfs and host-side VM components.

### 18.3. Image Signatures Do Not Guarantee Runtime Isolation

A signed image proves certain properties regarding source/identity/integrity when verification is properly deployed; it does not prove:

- Absence of 0-days.
- RuntimeClass mapping to a VM.
- Absence of ServiceAccount tokens.
- Code will not exfiltrate data over allowed networks.
- Guest/host kernels are free of CVEs.

Conversely, a sandbox runtime does not prove an image passed SCA/SBOM checks. Supply chain and isolation are complementary controls.

### 18.4. Recommended Control Chain

```mermaid
flowchart TD
  A["Source & dependencies"]
  B["CI test, SCA/SBOM, policy scanning"]
  C["Signed digest / provenance"]
  D["Registry promotion/retention"]
  E["Helm/Kustomize render Pod template"]
  F["Admission: image, PSA, RuntimeClass, SA, volumes"]
  G["Sandboxed runtime / VM + network/storage controls"]
  H["Runtime detection, patching, drift monitoring"]
  A --> B --> C --> D --> E --> F --> G --> H
```

CI protects legitimate GitOps paths; API admission protects direct API writes per permissions/constraints; runtime/VM protects behavior after the Pod runs. If an actor holds cluster-admin/cloud IAM root, separate trust domains are needed to keep controls from being disabled.

### 18.5. Responding to Critical Sandbox Runtime CVEs

Actions:

- Identify exact sandbox runtime/guest kernel/VMM versions in use.
- Identify affected Pods/tenants/nodes via inventory, not by testing exploits.
- Prioritize patching platform runtimes/host/guest images.
- If no patch is available yet, reduce code exposure or move high-risk workloads to another verified fault domain.
- Never silently fall back to runc/shared kernel; any fallback requires risk approval.
- Monitor indicators of compromise and identity/data-plane impacts.
- Retest RuntimeClass handler mappings and security properties after upgrades.

Do not treat a cluster-wide `kubectl rollout restart` as a substitute for an incident assessment and upgrade plan.

## 19. Verifying an Isolation Decision from Source to Runtime

### 19.1. Three Levels of Evidence

| Level | Can prove | Does not prove |
|---|---|---|
| `PASS_CONFIG` | Manifests/values/policies properly request RuntimeClass, SA, PSA, network, volumes | Real node runs the handler/VM |
| `PASS_ADMISSION` | API server allows/denies Pods per policy; final Pod spec is correct | Container runtime booted the sandbox safely |
| `PASS_OPERATIONAL` | Runtime/guest evidence, app smoke tests, performance, isolation config, and monitoring pass | No new vulnerabilities will ever arise |

If a contract mandates "tenants do not share a host kernel," `PASS_CONFIG` with `runtimeClassName: kata` is **insufficient**. Evidence from platform runtime deployment/host/guest verification and placement policy is required.

### 19.2. Client/GitOps Inventory

For each workload:

```text
Workload/namespace/owner:
  ...
Data classification/tenant:
  ...
Source commit + image digest:
  ...
Pod template runtimeClassName:
  ...
ServiceAccount / RBAC:
  ...
Volume/PVC mounts and readOnly flags:
  ...
Network egress allowlist:
  ...
Admission policy/exception IDs:
  ...
Target node pool and runtime handler:
  ...
Guest/kernel/VMM versions (if applicable):
  ...
Test evidence and risk owner:
  ...
```

Do not store bearer tokens, kubeconfigs, or raw customer data in this record.

### 19.3. Fields to Inspect on an Admitted Pod

```bash
# READ-ONLY COMMANDS — run by learners with authorized access in the lab namespace.
kubectl get pod POD_NAME -n isolation-lab \
  -o jsonpath='{.metadata.name}{"\t"}{.spec.runtimeClassName}{"\t"}{.spec.nodeName}{"\n"}'

kubectl get pod POD_NAME -n isolation-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\t"}{.spec.automountServiceAccountToken}{"\n"}'

kubectl get pod POD_NAME -n isolation-lab \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.securityContext.privileged}{"\t"}{.securityContext.allowPrivilegeEscalation}{"\n"}{end}'
```

**Limitation:** An empty JSONPath output may mean the field is unset rather than false. `spec.runtimeClassName` is the **requested value**, not confirmation that the handler is operating. Node names, groups/labels may be internal metadata; do not paste raw outputs into public tickets.

### 19.4. Inspecting RuntimeClass/CSIDriver Within Granted Permissions

```bash
# Names metadata only; cluster-scoped read permission is not granted by default.
kubectl get runtimeclass -o name

# Run only when the platform owner permits viewing a specific class.
kubectl get runtimeclass RUNTIME_CLASS_NAME \
  -o jsonpath='{.metadata.name}{"\t"}{.handler}{"\t"}{.overhead.podFixed.memory}{"\n"}'
```

Never modify/delete active RuntimeClasses or CRI configs; one class name may serve multiple tenants and changing a handler can impact the entire cluster.

### 19.5. Runtime Evidence Goes Beyond Pod Metadata

The platform owner must provide:

- CRI handler mapping on the **node that ran the Pod** and runtime version.
- Runtime-specific indication that the sandbox VM/userspace-kernel actually started.
- Guest kernel/VMM image/version/provenance, if VM-based.
- Node label/taint enforcement and admission class restrictions.
- Measured sandbox startup/compatibility metrics.
- Guest network/storage integration and access tests.
- Approved exceptions, security alerts, and patch SLAs.

Learners must never run privileged debug Pods or read runtime sockets to "verify" VM boundaries in production. Use sanitized platform evidence or a dedicated sandbox.

### 19.6. False Positives to Avoid

- `runtimeClassName: sandboxed-lab` present in source while the chart fails to render the field.
- API accepts `runtimeClassName` yet scheduling fails because nodes lack the handler.
- Pod runs on a node labeled `sandbox-capable` while the actual handler remains the default runtime.
- A VM per Pod is created, yet tokens/volumes/network allow the tenant to read unauthorized data.
- Image is signed, yet the guest kernel/VM runtime is unpatched.
- Node pool has taints, yet users can add tolerations/labels themselves.
- Confidential VM is enabled, yet attestation/key release does not enforce the right identity.
- CNI NetworkPolicy exists, yet is not enforced by the CNI.

### 19.7. Expected Negative Tests

In an authorized sandbox:

1. Workload classified as untrusted omits RuntimeClass → admission must deny if policy mandates it.
2. Workload selects default class instead of approved class → deny.
3. Valid trusted workload uses approved class → allow.
4. Actor lacking RBAC attempts to edit RuntimeClass → authorization deny.
5. User adds an unapproved exception label → still deny.
6. Unneeded token has automount false yet manual projection adds a token → policy review.
7. Pod runtime handler absent on node → scheduling/runtime failure alerted, no silent fallback.
8. Guest VM launches successfully yet egress exceeds allowlist → network test fails.
9. Shared RWX ACL allows reading synthetic data from another tenant → data isolation test fails.
10. Outdated guest/host runtime version → vulnerability gate/patch plan fails.

**Do not use exploits** to prove security: negative tests covering policies, synthetic network/volume access, permissions, handler mappings, and compatibility suffice to test key assumptions.

## 20. Lab A — Offline Threat-Model Workshop (No Cluster Needed)

### 20.1. Objective

Lab A is completely **offline**: no containers, Kubernetes, VMs, cloud accounts, or real data files. Learners construct a threat model, identify where default isolation falls short, and select controls per risk path.

### 20.2. Four Hypothetical Workloads

| Workload | Who controls the code? | Data/impact potential | Environment |
|---|---|---|---|
| A — Internal HTTP API | Internal team; signed image | Customer metadata, read-only DB | Shared app node pool |
| B — Public PR runner | Anonymous contributor | Build artifacts, no secrets needed | Shared CI host running multiple tenants |
| C — Notebook SaaS | Paying customers submitting arbitrary Python | Per-tenant datasets, cloud storage | Node pool with GPUs |
| D — Payment signing service | Internal team + approval | Signing keys, compliance | Shared cluster/control plane |

### 20.3. Questions Learners Must Answer

1. Which assets must be protected? Separate confidentiality, integrity, and availability.
2. Where does the attacker start? HTTP input, arbitrary native code, cloud IAM, or node admin?
3. Which tokens/volumes/network paths can the attacker read **without escaping**?
4. If kernel isolation is bypassed, which Pods/tenants on the node are impacted?
5. What hardening is needed even without changing runtimes?
6. Which attack paths does userns/rootless reduce? Does it provide a separate kernel?
7. Is gVisor compatible with the workload/devices/syscalls?
8. Does Kata/microVM/VM-per-job satisfy the independent kernel requirement?
9. Are dedicated nodes/clusters needed to separate host/control-plane co-tenancy?
10. Is confidential computing genuinely within the threat model (host operator)?
11. Which negative tests/attestations prove the conditions are met?
12. Who accepts residual risk and when must it be re-reviewed?

### 20.4. Suggested Solution Directions

**A:** Hardened container + scoped ServiceAccount/NetworkPolicy/PVC, image scanning, and runtime monitoring are usually a sensible starting point. If high-impact data or other node co-tenancy demands it, increase isolation per review.

**B:** Arbitrary hostile code; evaluate per-job ephemeral VMs/microVMs or a strong sandbox runtime with isolated caches/secrets/egress. Never give untrusted PR jobs signing/release credentials.

**C:** Sandbox/VM per tenant/job; evaluate GPU/device driver isolation, data storage partitioning, egress, and API tokens. Userns alone does not solve all GPU/kernel risks.

**D:** Dedicated trust domain/cluster or host per risk, HSM/KMS, signing process isolation; confidentiality against the operator can add TEE/attestation. A microVM alone while exposing signing keys to a main process vulnerable to RCE is insufficient.

These directions are **starting points**, not replacements for evaluating the target environment.

### 20.5. Submission Template

```text
Workload:
  ...
Attacker:
  ...
Initial access:
  ...
Host-kernel risk:
  ...
Credential/data-plane risk:
  ...
Selected runtime:
  ...
Required independent boundary:
  ...
Residual risk:
  ...
Verification and negative tests:
  ...
Risk owner/review trigger:
  ...
```

Evaluation is based on the **mapping of threat path → control → evidence**, not on picking the "fanciest" technology.

## 21. Lab B — Static Review of Kubernetes Pods/RuntimeClasses

### 21.1. Objective and Limits

Lab B reads only **hypothetical** YAML, requiring no cluster connection. Do not apply cluster-scoped `RuntimeClass` objects and do not edit CRI/containerd configs. Learners identify misconfigurations and propose remediations.

### 21.2. Risky Manifest (Anti-Pattern Only)

```yaml
# DO NOT DEPLOY. Deliberately risky manifest lacking multiple safeguards.
apiVersion: v1
kind: Pod
metadata:
  name: untrusted-job-unsafe
  namespace: isolation-lab
  labels:
    job-type: untrusted-code
spec:
  # runtimeClassName missing: may run on default shared-kernel runtime.
  hostNetwork: true
  hostPID: true
  automountServiceAccountToken: true
  containers:
    - name: runner
      image: registry.example.invalid/untrusted/code:latest
      securityContext:
        privileged: true
      volumeMounts:
        - name: host-data
          mountPath: /host
  volumes:
    - name: host-data
      hostPath:
        path: /
        type: Directory
```

This is not an execution recipe; there are no run commands or exploitation instructions. Identify at least **eight risk points**:

- Pod uses host network.
- Pod uses host PID namespace.
- Privileged container.
- Host root bind mount.
- Auto-mounts SA token for a job not using the API.
- Mutable image tag without digest pinning/provenance.
- Omits an approved RuntimeClass.
- Lacks capability/privilege-escalation limits.
- Lacks `runAsNonRoot` or security profiles.
- Lacks resource budgets.
- Lacks egress restrictions or tenant-specific PVCs.

### 21.3. Reduced-Privilege Sample for Discussion

```yaml
# DOCUMENTATION SAMPLE; runtime class/SA/ConfigMap/digest do not exist yet.
apiVersion: batch/v1
kind: Job
metadata:
  name: untrusted-job-reviewed
  namespace: isolation-lab
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 600
  template:
    metadata:
      labels:
        job-class: sandboxed-untrusted
    spec:
      runtimeClassName: sandboxed-lab
      serviceAccountName: no-api-access
      automountServiceAccountToken: false
      restartPolicy: Never
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: runner
          image: registry.example.invalid/team/runner@sha256:REPLACE_WITH_APPROVED_DIGEST
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
          volumeMounts:
            - name: input
              mountPath: /input
              readOnly: true
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: input
          configMap:
            name: fake-input
        - name: scratch
          emptyDir:
            sizeLimit: 128Mi
```

This is **manifest-level privilege reduction**, not automatic proof of sandbox isolation. For real deployment, you must have:

1. Approved digest/image compatible with UID/RO rootfs.
2. Configured RuntimeClass handler, patched guest/kernel/VMM, and proper node pool.
3. Existing SA/ConfigMap/namespace and accurate data boundaries.
4. NetworkPolicy/egress/metadata endpoint restrictions enforced by CNI/platform.
5. Storage isolation and ephemeral identity/teardown.
6. Admission policy mandating the class for untrusted workloads.
7. Runtime smoke/negative tests on target infra.

### 21.4. Comparison Table of the Two Manifests

| Control | Deliberately flawed manifest | Reduced-privilege manifest | Remaining verification gap |
|---|---|---|---|
| Host namespaces | `hostNetwork/hostPID: true` | Requests no host namespaces | Admitted Pod fields/PSA |
| Container privilege | `privileged: true` | `privileged: false`, caps dropped | Runtime actual privileges |
| Host files | Host `/` mounted | ConfigMap input + scratch | Final PVC/network/host paths |
| Identity | Auto-mounted API token | `automountServiceAccountToken: false` | Manual injected tokens/SA RBAC |
| Image | Mutable `latest` | Digest placeholder to replace | Signature/scan/provenance |
| Runtime | Default | `runtimeClassName: sandboxed-lab` | CRI handler/guest evidence |
| Resources | No limits | Requests/limits | PIDs/IO and runtime overhead |
| Lifecycle | Long-lived Pod | Job TTL after finished | Runner/VM cleanup, snapshots |
| Tenant data | Host root mount | Scoped input/read-only | Storage ACLs/isolation |

### 21.5. Questions That Must Be Answered

1. If `runtimeClassName` is omitted, which default runtime will the Pod use? Is that allowed?
2. If SA `no-api-access` does not exist, will the Pod be admitted or fail? At which step should this be checked?
3. If the image cannot run as UID 65532, should `runAsNonRoot` be removed?
4. If building container images is needed, must the Docker socket be mounted? Can an isolated builder be used?
5. If the sandbox runtime lacks FUSE or GPU support, what fallback is appropriate?
6. If Job TTL deletes the object yet volumes or cloud credentials remain, what cleanup is needed?
7. If the Pod is admitted yet the node lacks the runtime handler, which layer owns the error?
8. If an attacker has a RoleBinding to edit Namespace labels, can they evade policy scope?
9. If cloud metadata egress is unblocked, does a microVM reduce IAM risk?
10. What evidence proves the job used a real sandbox rather than just a Pod field?

### 21.6. Lab Conclusion

A good code review catches both **configuration flaws** and **assurance gaps**. Flipping `privileged` to `false` helps, but is insufficient if the tenant still holds broad secrets/RBAC/shared volumes or the class is never enforced.

## 22. Lab C — Offline Threat-Based Isolation Simulation in Python

### 22.1. Scope

This script illustrates how to turn **threat assumptions** into review conditions. It uses only the Python standard library over fixed in-memory dictionaries, **without** reading/writing files, calling APIs, creating containers, or probing kernels or networks. Lesson authors **do not execute** this program; learners may run it in their own lab environment if desired.

**Do not** use this model as a production risk-scoring engine: real risk reviews require inventory, architecture, vendor/driver evidence, and risk-owner sign-off.

### 22.2. Intentionally Simple Logic

1. If a workload has **identified credential/data exposure**: fix or restrict that first; do not mark PASS simply because a VM was selected.
2. If protection against the host/hypervisor operator is required: evaluate confidential computing, attestation, and key lifecycle.
3. If the requirement is an independent kernel boundary: evaluate VMs/microVMs and guest kernel evidence.
4. If running multi-tenant untrusted code without a hard independent-kernel requirement: evaluate sandbox runtimes/VMs.
5. If no escalation signal exists: a hardened container may serve as baseline.
6. In all cases, final approval requires **verification evidence**.

### 22.3. Script

```python
#!/usr/bin/env python3
"""Offline architecture-review fixture, not a real security policy engine."""

WORKLOADS = [
    {
        "name": "internal-api",
        "untrusted_native_code": False,
        "cross_tenant": False,
        "requires_independent_kernel": False,
        "host_operator_in_threat_model": False,
        "broad_credential_or_shared_data": False,
    },
    {
        "name": "public-pr-runner",
        "untrusted_native_code": True,
        "cross_tenant": True,
        "requires_independent_kernel": True,
        "host_operator_in_threat_model": False,
        "broad_credential_or_shared_data": False,
    },
    {
        "name": "notebook-review",
        "untrusted_native_code": True,
        "cross_tenant": True,
        "requires_independent_kernel": False,
        "host_operator_in_threat_model": False,
        "broad_credential_or_shared_data": False,
    },
    {
        "name": "confidential-key-service",
        "untrusted_native_code": False,
        "cross_tenant": False,
        "requires_independent_kernel": True,
        "host_operator_in_threat_model": True,
        "broad_credential_or_shared_data": False,
    },
    {
        "name": "overprivileged-workload",
        "untrusted_native_code": False,
        "cross_tenant": False,
        "requires_independent_kernel": False,
        "host_operator_in_threat_model": False,
        "broad_credential_or_shared_data": True,
    },
]


def suggest(workload):
    # A VM never substitutes for fixing excessive API/data permissions.
    if workload["broad_credential_or_shared_data"]:
        return "FIX_DATA_AND_IDENTITY_BOUNDARY_FIRST"

    if workload["host_operator_in_threat_model"]:
        return "CONFIDENTIAL_COMPUTING_ATTESTATION_REVIEW"

    if workload["requires_independent_kernel"]:
        return "VM_OR_MICROVM_BOUNDARY_REVIEW"

    if workload["untrusted_native_code"] and workload["cross_tenant"]:
        return "SANDBOX_OR_VM_REVIEW"

    return "HARDENED_CONTAINER_BASELINE"


EXPECTED = {
    "internal-api": "HARDENED_CONTAINER_BASELINE",
    "public-pr-runner": "VM_OR_MICROVM_BOUNDARY_REVIEW",
    "notebook-review": "SANDBOX_OR_VM_REVIEW",
    "confidential-key-service": "CONFIDENTIAL_COMPUTING_ATTESTATION_REVIEW",
    "overprivileged-workload": "FIX_DATA_AND_IDENTITY_BOUNDARY_FIRST",
}

for item in WORKLOADS:
    decision = suggest(item)
    print(item["name"], "=>", decision)
    assert decision == EXPECTED[item["name"]]

assert len(WORKLOADS) == 5
print("LAB PASS")
```

### 22.4. Expected Output

```text
internal-api => HARDENED_CONTAINER_BASELINE
public-pr-runner => VM_OR_MICROVM_BOUNDARY_REVIEW
notebook-review => SANDBOX_OR_VM_REVIEW
confidential-key-service => CONFIDENTIAL_COMPUTING_ATTESTATION_REVIEW
overprivileged-workload => FIX_DATA_AND_IDENTITY_BOUNDARY_FIRST
LAB PASS
```

### 22.5. Must Explain Model Limitations

- `VM_OR_MICROVM_BOUNDARY_REVIEW` does not mean every VM product meets the requirement.
- `SANDBOX_OR_VM_REVIEW` does not mean gVisor is always better than runc for every workload.
- `CONFIDENTIAL_COMPUTING_ATTESTATION_REVIEW` does not prove hardware/keys/attestation are available.
- `HARDENED_CONTAINER_BASELINE` does not mean "zero escape risk."
- `FIX_DATA_AND_IDENTITY_BOUNDARY_FIRST` does not mean advanced isolation isn't needed after fixing permissions.

### 22.6. Negative Tests

1. Change `internal-api` to execute untrusted code on a shared-tenant host → guidance must change.
2. Change `notebook-review` to require an independent kernel → review VMs/microVMs.
3. Set `broad_credential_or_shared_data=True` on `public-pr-runner` → prioritize fixing permissions; VM may still be needed.
4. Add `host_operator_in_threat_model=True` to `internal-api` → require confidential computing review.
5. Add a `has_gpu` field and explain why the code alone is insufficient to evaluate device isolation.
6. Add a `regulatory_dedicated_host` field and propose a node/physical-placement review branch.
7. List three cases where the script gives wrong advice due to synthetic inputs or missing data.

Learners must not delete assertions to produce `LAB PASS`.

## 23. Lab D — Read-Only Kubernetes Metadata and Dry-Run in a Sandbox

### 23.1. Prerequisites

Lab D is **optional**, executed only when an `isolation-lab` namespace, sandbox cluster, and RBAC are provisioned by the platform owner. Do not use cluster-admin kubeconfigs, run privileged Pods, edit RuntimeClass/CRI handlers, install Kata/gVisor/Firecracker, or test kernel exploits. If lacking permissions, complete Labs A–C without cluster operations.

### 23.2. Verify Principal Permissions

```bash
# Run when granted view permissions in the lab namespace.
kubectl auth can-i get pods -n isolation-lab
kubectl auth can-i create pods -n isolation-lab
kubectl auth can-i get runtimeclasses
```

`kubectl auth can-i` queries the authorizer for the current identity; it **does not** prove which runtime a Pod used. If lacking permission, do not use `--as=system:admin` or someone else's token to "test."

### 23.3. Inspect Published RuntimeClasses in the Sandbox

```bash
# List names only, if cluster-scoped read permission is granted.
kubectl get runtimeclass -o name

# Read only the name and handler of the operator-designated class.
kubectl get runtimeclass RUNTIME_CLASS_NAME \
  -o jsonpath='{.metadata.name}{"\t"}{.handler}{"\n"}'
```

If the tool reports Forbidden or resource not found, record the exact error. **Do not create a RuntimeClass** to fix the lab; cluster-scoped classes affect other Pods.

### 23.4. Read an Existing Lab Pod

```bash
kubectl get pod POD_NAME -n isolation-lab \
  -o jsonpath='{.metadata.name}{" | "}{.spec.runtimeClassName}{" | "}{.spec.nodeName}{"\n"}'

kubectl get pod POD_NAME -n isolation-lab \
  -o jsonpath='{.spec.automountServiceAccountToken}{"\n"}'

kubectl get pod POD_NAME -n isolation-lab \
  -o jsonpath='{range .spec.volumes[*]}{.name}{" "}{end}{"\n"}'
```

**Conditions:** This is a lab Pod authorized by the owner. Commands read metadata only; do not dump token/Secret contents or container environments. An empty field may mean "unset" — do not assume defaults are secure.

### 23.5. Dry-Run to Test API Policy Without Launching Containers

With an owner-approved non-secret manifest containing a valid image digest or non-deploy fixture:

```bash
# Client dry-run: does not invoke server-side admission.
kubectl create --dry-run=client -f pod-isolation.lab.yaml

# Only when allowed to use API server dry-run in the sandbox namespace.
# API server admission may run, yet the Pod is NOT persisted.
kubectl create --dry-run=server -f pod-isolation.lab.yaml -o yaml
```

Do not treat a passing server dry-run as proof that:

- A VM booted or the runtime handler exists on nodes.
- NetworkPolicy is enforced.
- The image is signed/CVE-free.
- Node co-tenancy goals are met.
- The guest/hypervisor is secure.
- The app runs properly with its syscalls/storage APIs.

If server dry-run is rejected because a webhook doesn't support dry-run, RBAC, or policy, safely record the reason (printing no credentials) and request platform owner review.

### 23.6. Comparing Source vs. Admitted Pod

| Evidence | Source | Scope of conclusion |
|---|---|---|
| Helm/Kustomize rendered `runtimeClassName` | CI source | Intent to use class |
| API-accepted Pod spec | Server dry-run/stored Pod spec | Admission/field configuration accepted |
| RuntimeClass handler | RuntimeClass resource | Handler name registered |
| Node CRI config/telemetry | Platform owner | Actual handler exists and was selected |
| Guest VM/kernel evidence | Runtime-specific metrics | Pod/job has the designed VM boundary |
| Egress/ACL tests | Sandbox network/storage | Actual data/control-plane isolation |
| Runtime health/latency | Logs/metrics | Compatibility/performance and recovery |

### 23.7. When to Stop the Lab

- Requests involve reading Kubernetes Secrets/tokens, private keys, or registry credentials.
- The learner is asked to mount `hostPath: /` or the Docker socket into a Pod to inspect the node.
- The platform lacks permissions or sandbox feature support.
- Testing could disrupt runtime handlers/services of other tenants.
- Creating/modifying cluster-scoped RuntimeClass/Admission policies outside authorized scope is required.

In these cases, record `BLOCKED_BY_SCOPE` and rely on owner-provided evidence. Never bypass controls to earn lab credit.

## 24. Lab E — Advanced Runtime Architecture & Incident Tabletop

### 24.1. Scenario

A SaaS platform allowing customers to run Python notebooks:

```text
Tenants: A and B, mutually untrusted code
Current runtime: Linux shared-kernel containers
Existing controls: non-root, seccomp RuntimeDefault, resource quotas
Network: outbound internet open, metadata server reachable
Storage: shared RWX cache between A/B
Identity: each job has an SA with fairly broad RBAC
Incident: tenant A job attempted to access tenant B's data (success unclear)
Business request: "switch all notebooks to Kata immediately"
```

### 24.2. Ten Questions

1. Does changing RuntimeClass fix shared PVC/cache ACLs?
2. Which risks do userns/rootless resolve? What remains?
3. Is an independent kernel a hard requirement?
4. How well do Kata/gVisor support current GPU/notebook/syscall workloads?
5. Who has permission to modify RuntimeClass/Namespace labels and create Pods directly?
6. If a job holds metadata/cloud IAM tokens, does a guest VM stop exfiltration?
7. Does NetworkPolicy have CNI enforcement? Where are metadata server restrictions placed?
8. Are dedicated nodes/clusters required by customer contracts?
9. Was Tenant B's data read/modified, and what auditing is needed?
10. How will rollout, canarying, migration, cache isolation, guest patching, and rollback work?

### 24.3. Remediation Plan Before Switching Runtimes

**Phase 0 — Contain/audit:** Partition cache/volume access by owner, preserve metadata/audit logs, check API/cloud IAM usage, do not delete evidence or run exploits.

**Phase 1 — Fix data-plane risks:** Separate caches/PVCs per tenant, trim RBAC, disable unneeded auto-mounted tokens, block metadata egress.

**Phase 2 — Define independent-boundary requirement:** Select userspace-kernel sandboxes, VMs/microVMs, or dedicated pools per threat model and workload compatibility.

**Phase 3 — Pilot:** Deploy a subset of workloads on synthetic data onto prepared nodes/runtimes; measure guest evidence, p95 latency, syscalls, GPU/FS, network deny tests, and job lifecycle.

**Phase 4 — Admission enforcement:** Block tenants from choosing default runtime/privileged mode, validate Pod templates, ensure no silent fallback.

**Phase 5 — Rollout/monitor:** Canary, staged tenant migration, alerts, spare capacity, guest updates, security-approved rollback.

### 24.4. BLOCK Conditions

- RuntimeClass exists only by name, without handler/node/guest evidence mapping.
- Tenants A/B still share writable data without proper authorization.
- PR/notebook code is granted registry push/signing secrets or cluster-admin.
- Egress to metadata/control plane remains open without a use case.
- Silent fallback to shared-kernel runtime exists for arbitrary code.
- No guest/VMM/kernel patch owner or monitoring is defined.
- App/FS/GPU compatibility or rollback has not been tested.
- Proposers mistakenly believe "we have microVMs so IAM/ACLs aren't needed."

### 24.5. Tabletop Outcome Report Template

```yaml
# DOCUMENTATION RECORD, not a deployable resource.
review_id: ADV-ISO-LAB-001
workload: multi-tenant-notebook
threat_actor: arbitrary-customer-code
assets:
  - tenant-datasets
  - cloud-service-credentials
  - peer-node-workloads
current_boundary: shared-host-kernel
mandatory_fix_before_cutover:
  - separate-tenant-storage
  - reduce-service-account-rbac
  - block-unused-cloud-metadata
proposed_boundary: vm-based-sandbox
target_runtime_class: sandboxed-lab
evidence_required:
  - handler-and-guest-kernel
  - cross-tenant-negative-access-tests
  - app-compatibility-and-performance
  - admission-no-fallback-policy
  - guest-and-host-patch-runbook
review_status: NEEDS_REVIEW
```

This contains synthetic data for practice; never mark a real platform PASS without tests and approval.

## 25. CI/CD, Admission, and Policy-as-Code for Enhanced Isolation

### 25.1. Enforcing Runtime by Workload Classification

For workloads classified as `untrusted-native-code`, a baseline policy can require:

- `runtimeClassName` within the sandbox allowlist.
- No privileged mode, hostNetwork/hostPID/hostIPC, or dangerous hostPath mounts.
- ServiceAccount with zero Kubernetes API permissions if unneeded.
- Image digests/signed provenance per promotion policy.
- Namespaces/node pools protected against tenant self-edits of labels and exceptions.
- CPU/memory/PID budgets and lifetime policies.
- Per-tenant network egress and storage isolation.
- No broad host devices/sidecars outside reviewed exceptions.

Do not turn a `runtimeClassName` field into a complete security promise. Admission checks **intent** and can reject field violations; runtime/handler/guest evidence must be verified separately.

### 25.2. Engine-Agnostic Policy Summary Template

```yaml
# PSEUDOPOLICY — not a Kubernetes resource; DO NOT APPLY.
policy_id: ISO-UNTRUSTED-001
target:
  workload_class: untrusted-native-code
  scope: namespaces-managed-by-platform
requirements:
  approved_runtime_classes:
    - sandboxed-lab
  require_non_root: true
  require_drop_all_capabilities: true
  require_no_privilege_escalation: true
  forbid:
    - privileged
    - hostPID
    - hostIPC
    - hostNetwork
    - hostPath
    - unrestricted-device-access
  default_service_account_token: false
  external_network: explicit-allowlist
  data_storage: per-tenant-isolated
  image: digest-plus-provenance-review
exceptions:
  require:
    - owner
    - exact-workload-and-namespace
    - reviewed-security-justification
    - approver
    - expiry
verification:
  - "rendered-pod-template"
  - "admitted-pod-spec"
  - "runtime-handler-and-guest-evidence"
  - "negative-egress-and-storage-tests"
```

A production implementation can use ValidatingAdmissionPolicy/CEL, Kyverno, Gatekeeper/OPA, or platform-specific controllers by version. Policy engines cannot read every node runtime detail from YAML alone; inventory/telemetry is required.

### 25.3. Native CEL Can Check Class, Not Prove a Guest VM

**Illustrative** expression example for Pods:

```yaml
# HYPOTHETICAL FRAGMENT of a ValidatingAdmissionPolicy.
# Do not copy/apply directly; review version/schema and Binding.
validations:
  - expression: "has(object.spec.runtimeClassName) && object.spec.runtimeClassName == 'sandboxed-lab'"
    message: "Untrusted Pod must request approved sandboxed RuntimeClass"
```

Key reminders:

- The rule applies only when matching Pod requests and bound/enforced in the right scope.
- Pod templates in Deployments/CronJobs need CI/static checks; controller-created Pods go through API admission separately.
- To genuinely enforce on untrusted groups, namespace/SA/label classification must be **trusted and governed**.
- A user with permission to change namespace labels/mutating webhooks/RuntimeClass can break guardrails if RBAC is flawed.
- CEL does not prove the host node installed the sandbox runtime properly or that the guest kernel is patched.

### 25.4. Never Use Caller-Controlled Opt-Outs

Anti-pattern:

```yaml
metadata:
  annotations:
    isolation.example.invalid/skip-sandbox: "true"
```

If a developer/tenant can simply add this annotation to use the default runtime, that is a **client-controlled bypass**, not a security exception. Exceptions require an identity owner/approver, namespace/workload scope, expiry, audit logs, and policy enforcement that cannot be self-forged.

### 25.5. Validate Helm/Kustomize Rendered Manifests

A chart having:

```yaml
# values.yaml — chart-specific, not a Kubernetes schema.
runtimeClassName: sandboxed-lab
podSecurityContext:
  runAsNonRoot: true
isolation:
  requireSandbox: true
```

Can still fail to render `spec.template.spec.runtimeClassName` if the template ignores the value or a production overlay overrides it back to default. CI must:

1. Render exact profiles/values/overlays.
2. Check Pod templates per Deployment/Job/CronJob/StatefulSet/DaemonSet.
3. Run negative tests: missing class or non-allowlisted class.
4. Verify ServiceAccounts, sidecar injection, host mounts, networking, and PVCs.
5. Compare desired manifests against admitted Pod metadata post-rollout.

### 25.6. Two-Tier Gate for Runtime Isolation

| Gate | Scope | Evidence |
|---|---|---|
| Source/CI | Workload classification, signed image, runtimeClassName, privileges, identity, mounts | Rendered manifests, policy tests, commit/revision |
| API admission | Final Pod + namespace identity/scope + allowed runtime class | Admission allow/deny, stored Pod spec |
| Node/runtime | CRI handler, guest VMM/kernel, scheduled pool, startup/sandbox telemetry | Platform owner attestation/metadata |
| Data/network | Tenant ACLs, egress deny/allow, SA/cloud credentials | Negative tests and access evidence |
| Operational | Performance, patching, restarts, rollbacks, incident detection | SLOs/baselines/runbooks |

**Do not treat CI PASS as Runtime PASS.** A Pod may be accepted by the API server while the node lacks the handler, runtime compatibility fails, or network policy is unenforced.

### 25.7. Platform Change Ownership

Changes requiring platform/security owner approval:

- Creating/editing/deleting RuntimeClasses.
- CRI handler configs, sandbox runtimes/VMMs/guest images.
- Node pool labels/taints and admission scopes.
- Pod Security Admission namespace standards or exceptions.
- CNI network policies protecting clusters/tenants.
- CSI volume topology/permission semantics.
- KMS/attestation verifier trust policies.

Application teams can propose requirements/manifests; they should not be granted cluster-admin to alter runtime infrastructure.

### 25.8. Negative Tests During Upgrades

- Changing runtime handler version → prove Pods still enter the sandbox without fallback.
- Changing guest kernel image → verify signed image/attestation policies and workload compatibility.
- Changing Helm values → ensure production templates do not lose the class.
- Changing PSP/PSA policies/exceptions → ensure untrusted Pods cannot become privileged.
- Changing CNI/network rules → metadata/cluster egress remains blocked.
- Changing CSI mount paths → Tenant A cannot read Tenant B synthetic data.
- Changing webhook deployments → fail-closed/fail-open as approved without locking out the platform.
- Changing node pools → high-risk workloads never schedule onto default pools.

## 26. Troubleshooting: When a Sandboxed Pod Fails to Run or Misses SLOs

### 26.1. Symptom Matrix

| Symptom | Possible cause | Safe verification |
|---|---|---|
| Pod `Pending`, no fitting node | RuntimeClass scheduling/node labels/taints/resource overhead | Pod events, nodes/runtime class metadata via read permissions |
| Pod reports missing runtime handler | CRI node has not registered handler matching RuntimeClass | Platform runtime inventory and redacted node logs |
| Prolonged `ContainerCreating` | Guest boot, image pull, VM init, CSI mount | Events/metrics timeline; separate boot vs. storage delays |
| Pod accepted yet sandbox fails to start | Missing hypervisor/KVM support, host permissions, VMM crash | Platform node/runtime logs; do not make Pod privileged |
| gVisor app fails syscall | Unsupported syscall or differing behavior | Official compatibility docs, app integration tests |
| App fails to mount PVC | Incompatible CSI/virtio-fs/9p/block mapping | Driver/runtime compatibility/volume metadata |
| NFS/SMB permission errors | Userns/guest UID mapping or backend ACLs | Read-only stat/ACLs on synthetic files, storage owner |
| Networking differs from baseline | Sandbox network stack/vsock/CNI integration | DNS/HTTP negative+positive tests, policies |
| p99 cold start rises | VM boot/guest kernel/image pull/pool capacity | Observability breakdown, tune scheduling/capacity |
| OOM where app previously worked | Unaccounted runtime guest memory overhead | `RuntimeClass.overhead`, node memory, limits |
| GPU/device fails to work | Sandbox lacks passthrough/driver support | Vendor support matrix and authorized device tests |
| Missing logs/profiles | Runtime-specific observability integration | Logging agents, guest-vs-host telemetry, permissions |
| Strange userns file owners | UID/GID mappings differ from host/PVC | Review idmap and filesystem metadata, no `chown -R` |
| Right RuntimeClass name yet still shared-kernel | Misconfigured handler or class points to default | Runtime evidence; treat as security blocker |
| Sandboxed Pod still reads API secrets | Overly broad SA token/RBAC | Review SA/TokenRequest/network/API audit |
| Tenant A reads Tenant B shared RWX | Misconfigured backend ACL/mount policy | Scope volumes/ACLs, no data copied into logs |
| TEE attestation fails | Measurements/nonce/verifier cert/trust mismatch | Redacted verifier logs and KMS policies |
| Confidential VM receives no key | KMS withholds release due to attestation/policy | Key lifecycle/attestation metadata, never log raw keys |
| Runtime upgrade causes outage | Guest kernel/driver/CRI version mismatch | Staging rollback, version compatibility matrix |
| Difficult node drains | VM shutdown/guest cleanup/CSI detach | Node maintenance runbook and capacity |
| Jobs finish yet volumes/caches remain | Insufficient teardown/TTL/storage lifecycle | Operator cleanup inventory, snapshots/credentials |

### 26.2. Layering Failures

```mermaid
flowchart TD
  A["Workload fails requirements"]
  B{"Manifest/admission valid?"}
  C["CI/PSA/RBAC/RuntimeClass policy review"]
  D{"Scheduled to node with handler?"}
  E["Node pool, taints/labels, CRI mapping"]
  F{"Sandbox boots successfully?"}
  G["Hypervisor/runtime/guest kernel logs & resources"]
  H{"App/volume/network compatible?"}
  I["Compatibility/CSI/CNI/UID mapping tests"]
  J{"Data/identity boundary intact?"}
  K["RBAC, tokens, ACLs, egress controls"]
  L["SLO, audit & release validation"]
  A --> B
  B -->|"No"| C
  B -->|"Yes"| D
  D -->|"No"| E
  D -->|"Yes"| F
  F -->|"No"| G
  F -->|"Yes"| H
  H -->|"No"| I
  H -->|"Yes"| J
  J -->|"No"| K
  J -->|"Yes"| L
```

Never fix a handler error by deleting `runtimeClassName` from a high-risk Pod. If the threat model requires a VM boundary, fallback must halt/trigger review or switch to an alternative backend with an equivalent boundary.

### 26.3. Inspection Order on an Authorized Sandbox

1. **Pod conditions/events:** Unscheduled, mount failure, or container runtime error?
2. **RuntimeClass object:** Valid name/handler/overhead/scheduling fields?
3. **Node readiness/capability:** Does the node pool support KVM/hypervisor runtime?
4. **CRI integration:** Does the handler exist and are runtime image/kernel updated?
5. **Guest startup logs:** Boot failure, disk/image/volume/network errors?
6. **Application logs:** Unsupported syscalls, permission errors, startup faults?
7. **Identity/network:** SA token, cloud metadata, DNS/egress requirements?
8. **Operational SLOs:** Cold start, memory, throughput, error rates; compare to baseline.

Never print full Kubernetes Secrets/kubeconfigs, never SSH into production nodes outside authorized scope, and never run privileged debug Pods to grab runtime sockets.

### 26.4. When Seccomp/LSM and Sandboxes Conflict

Certain syscalls required by the sandbox runtime/guest integration may be blocked by node profiles, or an app needs a syscall unsupported by the sandbox. You must:

- Identify **which side** was denied: guest app, sandbox Sentry, hypervisor process, or host LSM.
- Use logs/metrics/official docs instead of guessing.
- Adjust profiles within runtime owner scope and test regressions.
- Never disable seccomp/SELinux cluster-wide.
- If incompatible and the workload is untrusted, choose another isolation architecture with risk approval.

### 26.5. TEE and Attestation Failures

When a confidential workload fails to receive keys:

- Check hardware/firmware/guest measurements/versions and attestation verifier trust.
- Check nonce/freshness and certificate chains.
- Verify whether KMS attestation policy was updated after a guest image upgrade.
- Check network routes to verifier/key broker, DNS/TLS.
- Check quotas/permissions/incident blocklists.
- Never switch to "issue plaintext keys without attestation" for fast recovery without break-glass approval.

### 26.6. Distinguishing Performance Regression from Security Failure

A sandbox with slow startup yet intact boundaries may need capacity/tuning. A Pod that starts fast yet actually uses default `runc` instead of a policy-mandated VM class **is a security failure**, even if the app is healthy. Metrics must cover correctness, performance, and security evidence; never decide on p95 latency alone.

## 27. Incident Response: Suspected Container Escape or Tenant Boundary Breach

### 27.1. Incident Classification

| Incident | Indicators | Priority action |
|---|---|---|
| Suspected container escape | Host/runtime activity diverges from baseline; node integrity alert | Isolate node/workloads per IR, preserve evidence |
| Credential exfiltration | Anomalous SA/cloud API usage | Revoke/reduce privileges, check API audits and data access |
| Cross-tenant file access | Misconfigured shared volume ACLs, anomalous access logs | Quarantine dataset, preserve metadata/logs |
| Sandbox fallback bypass | High-risk Pod using default runtime | Halt further Pod creation, determine scope and class enforcement |
| Guest/hypervisor vulnerability | Vendor advisory affecting VMM version | Patch/isolate affected nodes, risk decision |
| Untrusted CI cache leak | Artifact contains prior tenant data | Suspend runner class, investigate cache/reset lifecycle |
| TEE attestation compromise | Flawed evidence/trust policy, improper key release | Halt key release, rotate keys per IR, verify measurements |
| Privileged sidecar drift | Mutator adds hostPath/capabilities | Roll back policy/sidecar, review admitted Pods and node exposure |
| Availability attack | Job storm causes host/cluster resource exhaustion | Rate limits/quotas/isolation, traffic shaping/scale response |

### 27.2. 12-Step Runbook

1. **Detect:** EDR/runtime/audit alerts, abnormal system calls/host mounts, SA access, resource exhaustion.
2. **Classify:** Confidentiality, integrity, availability; determine what privileges the adversary obtained/used.
3. **Scope:** Workload UID, Pod namespace, RuntimeClass/handler, node, tenant, image digest, identities, volumes.
4. **Contain:** Under incident commander direction, restrict API/network access and isolate the node pool/job queue; avoid destroying evidence.
5. **Preserve:** Host/guest/runtime logs, audits, metadata, image/guest digests, Kubernetes events, and snapshots per forensic procedures.
6. **Determine boundary status:** Did the Pod actually enter the sandbox/VM; was there a fallback/handler mismatch?
7. **Identity assessment:** SA tokens, cloud IAM, registry/signing keys, KMS grants, and scopes requiring revocation/rotation.
8. **Data assessment:** PVCs/shared storage/egress/application logs; which tenant datasets could have been read/written?
9. **Patch/isolate:** Vendor kernel/CRI/guest/VMM advisories, replace nodes/VMs under a controlled plan.
10. **Restore:** Recreate ephemeral sandboxes from trusted images, rotate credentials, restore data/backups if needed.
11. **Verify:** Negative access tests, handler evidence, patched versions, runtime monitoring, and customer impact.
12. **Postmortem:** Root cause, blast radius, detection gaps, approvals, follow-ups, and threat model review.

### 27.3. Do Not Run Self-Made "Container Escape Tests"

When a kernel vulnerability is suspected:

- Do not run public exploits/PoCs in production to see if you can break out of a container.
- Do not open ad-hoc root shells on nodes or use privileged Pods for "quick investigation."
- Do not paste full memory dumps, customer data, or Secrets into tickets/chats.
- Do not wipe hosts/guests before preserving forensic evidence unless directed by the incident commander for containment.
- Rely on vendor advisories, node/CRI/runtime inventories, and authorized forensic tooling.

Safe verification focuses on **configuration, privileges, runtime evidence, negative network/storage tests, and patch status**.

### 27.4. When the Attacker Does Not Need an Escape

If a process suffers RCE and reads a cloud token:

1. Compute isolation may still be functioning properly.
2. The attacker can call APIs authorized for that token.
3. Revoke/rotate the token, reduce IAM/RBAC, and audit access.
4. Check which data was read/written and patch the application.
5. Never conclude a VM boundary failed when all indicators point to credential misuse.

Distinguishing root causes prevents fixing the wrong control and missing ongoing risks.

### 27.5. If the Sandbox Runtime Itself Is Compromised

Evaluate:

- Affected runtime/guest/VMM versions and node/tenant scope.
- Which host resources the attacker may have touched across guest-host channels.
- Sibling workloads sharing the same host kernel/hypervisor.
- Credentials/logs/volumes potentially impacted.
- VM teardown and host rebuild/reimage requirements.
- Workloads that fell back to other runtimes or older guest versions.

Do not assume VM teardown alone is enough if there is evidence of host compromise; the trust root of the host/management plane may need full restoration.

### 27.6. User-Data-Free Evidence Template

```yaml
# INCIDENT RECORD — illustrative, not a Kubernetes resource.
incident_id: ADV-ISO-IR-LAB-001
category: suspected-runtime-boundary-bypass
tenant_scope: "unknown-pending-investigation"
workload: untrusted-job-sample
namespace: isolation-lab
requested_runtime_class: sandboxed-lab
actual_runtime_handler: "VERIFY_FROM_PLATFORM_TELEMETRY"
node_and_guest_versions: "REDACTED_METADATA"
evidence:
  - "sanitized-api-audit-reference"
  - "runtime-handler-status"
  - "guest-image-digest-reference"
  - "node-security-alert-reference"
containment: "incident-commander-approval-required"
credentials_review: pending
storage_review: pending
restore_status: pending
owner: platform-security
status: investigating
```

Never record raw ServiceAccount tokens, cloud credentials, keys, image registry auth, or real tenant data in records.

## 28. Fourteen Practical Scenarios and Isolation Decisions

### Scenario A — Internal Web API with Audited Source Code

A team proposes moving all web APIs not executing user code to microVMs immediately because "containers share a kernel and aren't safe." The app currently uses the default ServiceAccount token, `latest` image tag, and open network egress.

**Assessment:** The threat model includes HTTP RCE, yet existing credential/data-control risks are likely more immediate than lacking a separate guest kernel. **Priority:** non-root/caps/seccomp/LSM, image digest+scan/provenance, scoped SA, egress policy, storage isolation, runtime monitoring; evaluate VMs later if residual kernel/co-tenancy risk exceeds appetite.

**Lesson:** Do not use microVMs to avoid fixing basic security hygiene.

### Scenario B — Public PR CI with Docker Socket

Build jobs run untrusted contributor code, bind-mount the host Docker socket to build images, and share nodes with the release pipeline.

**Risk:** Host runtime API access can grant control over containers/host per socket permissions; signing/release credentials are exposed. Non-root containers or `readOnlyRootFilesystem` do not fix socket access.

**Solution:** Separate untrusted PR jobs from release pipelines, use builders that do not require the host Docker socket, use per-job disposable VMs/microVMs with short-lived/no sensitive credentials, isolate caches/egress, and enforce placement.

### Scenario C — Notebook SaaS with GPUs

Each customer gets a separate Pod, `runAsNonRoot`, and default-deny NetworkPolicy, yet the GPU device plugin allocates the same physical GPU across multiple tenants.

**Risk:** Device driver/GPU memory/side-channel/isolation models may not match CPU namespaces. A VM-based runtime may restrict or lack GPU passthrough support depending on driver/version.

**Solution:** Perform a GPU threat model, verify vendor isolation support, device/IOMMU mapping, node pool segregation, sandbox compatibility, storage ACLs, and IAM. Never claim VMs automatically guarantee vGPU tenant separation.

### Scenario D — Sandboxed Pod Still Reads Kubernetes Secrets

A Kata-based Pod has its own guest kernel, yet its application ServiceAccount is bound to `get/list secrets` and the default token is mounted.

**Risk:** RCE in the app can use the API credential directly from inside the guest without breaking out of the VM boundary.

**Solution:** Separate SAs per workload, minimize RBAC, disable token auto-mounting when unneeded, apply appropriate audience/TTL, restrict API egress, and monitor audit logs. **MicroVMs protect the host kernel; they do not automatically revoke API tokens.**

### Scenario E — Tainted Node Pool Where Tenants Set Tolerations

Platform creates a dedicated node pool for confidential workloads, yet tenants have `create pods` and can set arbitrary tolerations/node selectors; the cluster lacks admission controls over placement.

**Risk:** Untrusted Pods can schedule onto the protected node pool if node/toleration conditions match, violating co-residence policy.

**Solution:** Trusted labels and NodeRestriction where applicable, RBAC/admission controlling tolerations/affinity/runtime class, inventory of actual node placement, and auditing. Taints are not an independent security boundary.

### Scenario F — RuntimeClass Named "kata" with Wrong Handler

Manifest sets `runtimeClassName: kata`, and the API accepts the Pod. The platform owner discovers the actual CRI handler points to the default container runtime on some nodes.

**Risk:** Policy claims tenant kernel independence, while Pods may actually share the host kernel.

**Solution:** Block/review affected workloads, fix handler/node provisioning, add admission+node attestation/runtime telemetry, and run negative tests against silent fallback. Never mark PASS from the class name alone.

### Scenario G — Outdated Unpatched Guest Kernel

The host kernel has been patched, yet the guest kernel image inside Kata VMs for many jobs is outdated.

**Risk:** Vulnerabilities in the guest/agent/virtio integration or workload escape paths persist; a host-only patch inventory misses them.

**Solution:** Manage SBOM/provenance and CVE inventories for guest kernels/rootfs/VMMs, run staged rollouts, test compatibility, and reset ephemeral VMs. Do not scan only the application OCI image.

### Scenario H — gVisor Lacks a Syscall Needed by the App

An app uses a kernel feature or tracing tool unsupported by the sandbox runtime. The developer wants to remove `runtimeClassName` so the workload runs right away.

**Risk:** For arbitrary code, falling back to a shared kernel may violate a hard requirement.

**Solution:** Review the syscall dependency, adapt the app/tooling, or select a VM-based alternative/dedicated node with an equivalent boundary; fall back only when approved by the risk owner with transparent policy adjustments. Never silently switch to a weaker runtime.

### Scenario I — Two MicroVMs Still Share an RWX Cache

Tenants A and B run in separate guest VMs, yet both mount an RWX PVC with broad group write permissions and no per-tenant ACLs.

**Risk:** An attacker modifies/deletes the other tenant's files through valid mount permissions without breaking the VM.

**Solution:** Separate PVCs/caches, enforce strict ACLs/`readOnly` flags, mount allowlists, stable GIDs, and storage logging. Run negative access tests on synthetic data; never treat microVMs as a substitute for filesystem permissions.

### Scenario J — PSA Restricted with Untrusted CI Code

Namespace is `restricted`, apps are non-root/caps dropped/seccomp enabled, yet customers upload native plugins running inside host-kernel containers on nodes shared with other tenants.

**Analysis:** PSA is a Pod privilege baseline; it does not isolate the host kernel. If the threat model requires protection against arbitrary attacker-controlled syscalls, a sandbox/userspace-kernel/VM or dedicated host boundary is required.

**Solution:** Move untrusted code to a higher runtime isolation class, trim identity/egress/storage, and verify actual handlers and compatibility.

### Scenario K — Confidential VM Suffers RCE and Exfiltrates Data Itself

A workload runs in a confidential VM with successful attestation and receives KMS keys. The application has an RCE bug; the attacker uses the app's legitimate privileges to decrypt data and send it to an allowed endpoint.

**Analysis:** TEEs defend against certain privileged infrastructure threats; they do not stop authorized code inside a trusted guest from using keys.

**Solution:** Secure coding, least-privilege APIs, scoped/conditional keys, egress restrictions, anomaly detection, rotation, and application isolation. Never claim "we use TEEs so data cannot leak."

### Scenario L — Privileged CSI Node Agent Co-Located with SaaS Tenants

A system DaemonSet requires `hostPath` and `CAP_SYS_ADMIN` to serve volumes; customer notebooks run on the same nodes.

**Risk:** The agent is a privileged co-resident component; compromising the agent can widen host risk. Conversely, workload sandboxing does not reduce the agent's privileges.

**Solution:** Minimize hostPath/permissions, use signed agent images, node-level hardening, security advisories, segregate trust domains where feasible, and review agents required on all nodes.

### Scenario M — VM Overhead Causes Service to Miss SLOs

An organization moves all short-lived jobs to microVMs, but p99 startup and memory/node capacity exceed budget.

**Analysis:** Runtime isolation imposes real costs; evaluations should not rely solely on short CPU-bound benchmarks.

**Solution:** Profile cold-start phases, RuntimeClass overhead, autoscaling/capacity, image/guest optimizations, batching, or select a different sandbox architecture **if hard security requirements remain satisfied**. Never disable security runtimes under latency pressure without risk review.

### Scenario N — Incident Reveals High-Risk Pods Running on Default Runtime

A production chart overlay drops `runtimeClassName`, while admission checked only the base Git source rather than the final Pod. Several jobs ran on shared-kernel nodes.

**Risk:** Mandatory threat boundaries became ineffective even though the CI base template previously passed.

**Solution:** Contain jobs, audit affected Pods/nodes/tenants, fix rendered values/overlays, enforce Pod-level admission, and verify handler and guest evidence; review the breach window and credentials/data. Never trust source settings in place of actual runtime state.

## 29. Fifteen Self-Assessment Exercises

### Exercise 1 — Explain the Shared-Kernel Model

Sketch two containers on one Linux host and two guest VMs on one hypervisor. List what namespaces/cgroups/capabilities/seccomp/LSM protect and why default containers do not have separate guest kernels.

### Exercise 2 — Practice STRIDE

A service parses customer-uploaded PDFs. Identify spoofing, tampering, information disclosure, DoS, and elevation-of-privilege risks. Select controls before and after an advanced isolation requirement is introduced.

### Exercise 3 — Attacker Privileges

Compare two attackers: A sends HTTP input only; B submits arbitrary native code to a CI job. List syscall, credential, and file/network capabilities, and explain why B typically needs a stronger boundary.

### Exercise 4 — Rootless/User Namespaces

Explain differences among `USER 10001` in a Dockerfile, `docker --user`, Docker rootless daemon, `userns-remap`, and Kubernetes Pod `hostUsers: false` where supported. Which one creates a separate guest kernel?

### Exercise 5 — Docker Socket Risk

A non-root CI container can access the rootful host's Docker socket. Explain why non-root UID/RO rootfs does not ensure host isolation. Propose an appropriate builder/VM/job lifecycle without using real daemon manipulation commands.

### Exercise 6 — gVisor vs. Kata

Compare userspace-kernel mediation and a guest-kernel/hypervisor boundary. For an app requiring GPU/FUSE/ptrace, list compatibility tests and when an alternative must be chosen.

### Exercise 7 — RuntimeClass

Explain the meaning of `RuntimeClass.handler`, `overhead`, and `scheduling`. Does a Pod with `runtimeClassName: sandboxed-lab` running successfully prove kernel independence? What additional data is needed from the node/CRI?

### Exercise 8 — Node Pools Are Not a Security Boundary

A node pool has taints, yet tenants can freely add tolerations and pick arbitrary node labels. Write the missing policies: trusted labels, RBAC/admission, RuntimeClass, and negative placement tests.

### Exercise 9 — Cross-Tenant RWX PVC

Two VMs share a `0777` NFS RWX volume. Explain the attack path without a container escape. Propose PVC/ACL separation, backend encryption, reader/writer roles, and tests using synthetic files.

### Exercise 10 — Cloud Identity and Secrets

A workload uses a microVM yet holds an SA token with `list secrets` and reachable cloud metadata. Design blast-radius reduction and explain why a VM boundary does not fix RBAC/network IAM.

### Exercise 11 — Confidential Computing

State the threat actors targeted by TEEs/confidential VMs, the meaning of remote attestation, nonce/freshness/key release, and residual risks from guest RCE/egress. When is a TEE unnecessary?

### Exercise 12 — CI/Admission Controls

Design a rule requiring an approved RuntimeClass for untrusted Pods. Detail how to protect namespace labels, CI checks for rendered Deployments/CronJobs, Pod-level admission, exception owners/expiries, and node handler verification.

### Exercise 13 — Python Lab

Using `advanced_isolation_review.py` built from the Section 22 fixture:

1. Verify the 5 expected decisions.
2. Change `internal-api` to execute arbitrary code and comment on the result.
3. Add a host-operator threat and evaluate confidential review.
4. Add broad credentials to the PR runner; which boundary must be fixed first?
5. List at least 7 real-world inputs the script does not evaluate (GPU, kernel version, runtime handler, CSI, egress, IAM, node tenancy, cost).

### Exercise 14 — Performance and Rollback

After deploying Kata, p99 startup rises and 5% of jobs fail due to guest FS mounts. Draft a plan covering baseline/sandbox metric measurement, compatibility, patching, canarying, fallback policy, and **BLOCK** conditions if hard isolation requirements are lost.

### Exercise 15 — Write a Security Architecture Approval

A SaaS has 50 tenants running arbitrary notebooks, a shared GPU node pool, Kubernetes SA credentials, an RWX shared cache, and a private registry; the business requires "no tenant can read another tenant's data or attack the host."

Write:

1. Asset/attacker/trust-boundary graph.
2. Attack paths **without** needing a container escape.
3. Host kernel/device attack paths and residual risks.
4. Sandbox/VM/node/cluster selection per hard requirements.
5. Network egress, SA/RBAC, cloud IAM, PVC/cache, and GPU isolation.
6. Supply chain for app images/guest kernels/VMMs.
7. RuntimeClass admission and namespace policies, no fallback.
8. Runtime evidence for handler/guest/node placement.
9. Positive/negative sandbox tests and throughput benchmarks.
10. Rollout, backup/teardown/incident runbooks.
11. Cost/operability and risk-owner approval.
12. Conclusion of `PASS_CONFIG`, `PASS_ADMISSION`, `PASS_OPERATIONAL`, or `BLOCK/NEEDS_REVIEW`.

**Criterion:** Never claim "microVMs solve everything" or "non-root Pods are enough"; specify concrete controls per attack path backed by real evidence.

## 30. Architecture, Deployment, and Operations Checklist

This checklist applies by **workload class + tenant trust domain + runtime/node pool**. Mark `N/A` only with an explanation; keep `UNKNOWN` items as `NEEDS_REVIEW` rather than turning them into `PASS`.

### 30.1. Threat Model and Assets

- [ ] Controllers of source code, images, job scripts, plugins, and tenant datasets identified.
- [ ] Trusted internal code distinguished from arbitrary untrusted native code.
- [ ] Data classification, customer contractual requirements, and regulatory constraints documented.
- [ ] Determined whether the host kernel, hypervisor, cloud operator, and cluster-admin are in the threat model.
- [ ] All accessible secrets, SA tokens, cloud IAM roles, KMS keys, and registry credentials inventoried.
- [ ] Co-located Pods/tenants on the same node, PVCs, GPUs, and network planes listed.
- [ ] Confidentiality/integrity/availability consequences and blast radius categorized.
- [ ] Non-escape attack paths reviewed (RBAC, metadata service, RWX ACLs, egress).
- [ ] Risks from kernel/device/CRI and host management systems documented.
- [ ] Residual risk statement, risk owner, approval, and review triggers established.

### 30.2. Container Hardening Baseline

- [ ] Images have digest pinning, scanning, and SBOM/provenance per policy.
- [ ] Appropriate non-root numeric UID/GID; root not used needlessly.
- [ ] Linux capabilities drop ALL; any re-added capabilities justified specifically.
- [ ] `allowPrivilegeEscalation: false` and `RuntimeDefault` seccomp applied when compatible.
- [ ] AppArmor/SELinux policies verified on nodes/providers when supported.
- [ ] Root filesystem read-only if app-compatible; writable paths scoped/limited.
- [ ] No `privileged`, hostPID/hostIPC/hostNetwork, host root paths, or runtime sockets unless required.
- [ ] CPU/memory/PIDs and storage/network quotas sufficient to limit DoS.
- [ ] ServiceAccount token not auto-mounted if the workload does not use the Kubernetes API.
- [ ] ServiceAccounts/RBAC, secrets, and imagePullSecrets individually scoped with TTLs.
- [ ] Hardening baseline not presented as proof of a separate guest kernel.

### 30.3. User Namespaces/Rootless

- [ ] Distinguished non-root apps, userns mapping, rootless daemons, and VM sandboxes.
- [ ] Kubernetes version/CRI/kernel support verified for `hostUsers: false` if used.
- [ ] Effective UID/GID mapping does not break storage/backup permission semantics.
- [ ] Host runtime sockets/devices not exposed merely because UIDs are remapped.
- [ ] Rootless networking/ports/mounts compatibility tested.
- [ ] Understood that userns still exposes a host kernel attack surface.
- [ ] Patching/monitoring in place for the host kernel and runtime.

### 30.4. Sandboxed Runtime/VM Boundary

- [ ] Runtime class selected by workload threat classification, not merely the label "sandbox."
- [ ] `RuntimeClass.handler` maps to the right CRI runtime on target nodes.
- [ ] Node kernel/hypervisor/runtime/VMM capabilities verified by the platform.
- [ ] gVisor-like userspace-kernel and Kata-like guest-VM models clearly distinguished.
- [ ] If an independent guest kernel is required, live guest/hypervisor evidence exists.
- [ ] Guest kernel/rootfs/VMM versions, image digests, and CVE SLAs governed.
- [ ] No silent fallback to the default shared-kernel class.
- [ ] Multi-container Pod/sidecar shared trust boundaries reviewed.
- [ ] Device/GPU/FUSE/ptrace/io_uring/network/CSI compatibility tested per workload.
- [ ] `RuntimeClass.overhead` and scheduler capacity measured, not copied from sample numbers.
- [ ] Readiness/startup latency/SLO baselines and canary/rollback established.
- [ ] No exploits or privileged debug Pods run to "verify" isolation.

### 30.5. Placement and Tenancy

- [ ] Node/pool labels trusted; admission controls selectors/tolerations.
- [ ] Taints/affinity treated purely as scheduler controls, never advertised as VM boundaries.
- [ ] Kubernetes namespaces not confused with Linux namespaces.
- [ ] Actors allowed to alter Nodes/Namespaces/RuntimeClasses/cluster-wide policies restricted.
- [ ] Node separation/VMs/dedicated clusters used where hard requirements demand.
- [ ] Hypervisor/host physical co-tenancy residual risks documented.
- [ ] System CNI/CSI/observability agents reviewed for host privileges and co-residence.
- [ ] Shared cluster-admin/KMS/registry/DNS across tenants/clusters evaluated.

### 30.6. Data, Networking, and Identities

- [ ] PVCs/RWX/caches/object storage segregated per tenant or protected by effective ACLs/permissions.
- [ ] Read-only mounts not confused with immutable backends when other writers exist.
- [ ] NetworkPolicy/CNI enforcement verified, including metadata/control-plane exceptions.
- [ ] Egress to cloud metadata, internal admin services, and sibling tenants restricted if unneeded.
- [ ] SAs/RBAC do not grant `list secrets`, `create privileged Pods`, or cluster-admin outside use cases.
- [ ] Cloud IAM federation subjects/audiences/TTLs/permissions verified.
- [ ] No signing/release/registry push credentials accessible to untrusted jobs.
- [ ] Shared build caches/artifacts have tenant isolation, signing/provenance, and cleanup.
- [ ] VM teardown deletes/revokes ephemeral credentials/volumes/snapshots per retention policy.
- [ ] No claim that VMs protect app-readable data from RCE inside the app itself.

### 30.7. Confidential Computing (If in Threat Model)

- [ ] Host/hypervisor operator threat model clearly defined.
- [ ] Hardware/platform TEE support, firmware, and guest image measurements attested.
- [ ] Remote attestation verifier trust, nonce/freshness, and key release binding designed.
- [ ] KMS withholds secrets on failed attestation outside approved exceptions.
- [ ] Side-channel/metadata/I/O and malicious guest app residual risks documented.
- [ ] Guest updates that alter measurements have migration/rollback procedures.
- [ ] Logs, egress, storage, and encryption keys protected from leaking outside TEE paths.
- [ ] "Confidential container" not treated as a substitute for application security.

### 30.8. CI/CD, Admission, and Supply Chain

- [ ] Helm/Kustomize rendered templates have proper `runtimeClassName` and `securityContext`.
- [ ] CI includes negative tests for untrusted Pods missing the class or using unapproved classes.
- [ ] Pod-level admission enforces class/privileges/SAs/mounts within proper scope.
- [ ] Namespace/object labels prevent requesters from self-opting out of mandatory policies.
- [ ] RuntimeClass, CRI configs, and node pool labels managed by platform owners.
- [ ] Controller-generated Pods, sidecar injection, and update/subresource paths reviewed.
- [ ] Image signatures/SBOM/CVE scans cover both app and applicable guest/runtime components.
- [ ] Runtime/class/guest version upgrades undergo staging compatibility testing.
- [ ] Existing Pods and drift/fallback inventoried, not just source YAML.
- [ ] Exceptions include exact workload/SA/namespace, owner, approver, and expiry.

### 30.9. Verification, Availability, and Incident Response

- [ ] `PASS_CONFIG` evidence covers source/rendered manifests and policy review.
- [ ] `PASS_ADMISSION` evidence covers final Pod specs and allow/deny tests.
- [ ] `PASS_OPERATIONAL` evidence covers actual handler/guest/node verification.
- [ ] Cross-tenant access negative tests use synthetic data and scoped identities.
- [ ] Performance tests include p50/p95/p99 cold starts, memory overhead, and syscall/FS/network workloads.
- [ ] Node drains, runtime/guest crashes, job teardowns, and rollbacks rehearsed.
- [ ] Monitoring detects missing-class Pods, handler mismatches, guest CVEs, unusual API access, and policy drift.
- [ ] Incident runbooks exist for suspected escapes, credential leaks, ACL violations, and TEE key release errors.
- [ ] Forensic evidence excludes bearer tokens, keys, raw customer files, or private image auth.
- [ ] No fallback to weaker runtimes while a hard isolation requirement lacks risk-owner approval.

### 30.10. Release Decision Matrix

| Decision | Criteria |
|---|---|
| **BLOCK** | Arbitrary tenant code on shared kernel violating hard requirement; unverified handler; privileged/host socket; overly broad cloud credentials; cross-tenant RWX access |
| **NEEDS_REVIEW** | Unclear guest/VMM version, node placement, device isolation, KMS/attestation, or compatibility |
| **CONDITIONAL_APPROVAL** | Time-bound exception with owner/approver, compensating controls, and monitoring |
| **PASS_CONFIG** | Threat model, manifests, policies, identity, mounts, and runtime class have valid intent |
| **PASS_ADMISSION** | API controls allow/deny properly; final mutated Pod/namespace policies are correct |
| **PASS_OPERATIONAL** | Runtime guest/handler/node evidence, app compatibility, data/network negative tests, SLOs, and patching/rollback pass |

A `Running` Pod without guest/handler evidence may still be **NEEDS_REVIEW** if the security requirement mandates an independent guest kernel. A workload on a dedicated VM whose IAM/PVC permits cross-tenant access is **BLOCK** for data security.

## 31. Frequently Asked Questions

**1. Do default containers run their own kernel?**

No, in the common Linux container model. Containers share the host Linux kernel, with views/resources separated via namespaces/cgroups and permissions controlled by other layers.

**2. Does a Kubernetes Namespace create a kernel boundary?**

No. A Kubernetes Namespace is an API/resource/authorization scope; it does not isolate Linux kernels across Pods on the same node.

**3. Why do non-root containers still carry escape risk?**

Non-root reduces process privileges, yet the app still calls the host kernel and can use granted tokens/networks/volumes. Kernel/runtime flaws under the right conditions can cross boundaries.

**4. Are all shared-kernel containers insecure?**

No. Many trusted workloads meet their threat models through hardening plus identity/storage/network controls. Evaluate specific attackers, assets, co-tenancy, and residual risk.

**5. When should we start considering enhanced isolation?**

When running arbitrary code, untrusted multi-tenancy, high-impact data/keys, broad host/device privileges, or contractual/threat-model mandates for kernel/host/cloud-operator independence.

**6. Do cgroups prevent container escapes?**

They primarily manage resource budgets to reduce DoS/noisy neighbors; they do not provide a separate guest kernel or block all kernel bugs.

**7. Does seccomp replace gVisor/Kata?**

No. Seccomp reduces allowed syscalls; gVisor mediates many syscalls via a userspace kernel, and Kata uses guest VMs. These layers can complement one another.

**8. Is `RuntimeDefault` seccomp identical across every node/runtime?**

Not guaranteed. Runtime profiles/implementations vary by runtime and version. Verify platform behavior and application compatibility.

**9. Does dropping ALL capabilities make the kernel vulnerability-free?**

No. It reduces privileges available to the process, without fixing kernel flaws or granted credential/data access.

**10. Does `readOnlyRootFilesystem` stop secret leakage?**

No. Read-only blocks writes to the rootfs; secret volumes, env vars, API credentials, and network egress still require controls.

**11. Is Rootless Docker the same as `USER 10001`?**

No. `USER`/`--user` changes the app UID, whereas a rootless Engine aims to run both the daemon and containers without host-root; user namespace mapping is a separate mechanism. All still have limits.

**12. Do user namespaces provide a separate guest kernel?**

No. Userns maps UIDs/GIDs/capabilities within the host Linux kernel; it does not create a new Linux kernel instance.

**13. Does `hostUsers: false` work on every Kubernetes cluster?**

No. It requires cluster/kubelet/runtime/kernel/storage support depending on Kubernetes version; check schema, feature availability, and ID-mapped volume compatibility.

**14. What is gVisor's primary protection mechanism?**

It implements/emulates many Linux kernel interfaces in a userspace sandbox, reducing direct exposure to the host kernel; sandbox/runtime/host I/O attack surfaces still exist.

**15. Is gVisor equivalent to a Kata guest VM?**

No. gVisor's userspace-kernel design differs from VM-based Kata, where the application gets a guest kernel and hypervisor boundary. Choose per requirements and implementation/version.

**16. Do Kata Containers always use Firecracker?**

No. Kata is a VM-based container runtime framework that can use various hypervisors; Firecracker is one VMM/microVM implementation. Inspect the actual config.

**17. Do microVMs prevent every type of container escape?**

No. They change the compute boundary, yet hypervisors, guest-host channels, device emulation, and management planes can still contain vulnerabilities or misconfigurations.

**18. Does VM-per-Pod mean VM-per-container?**

No. Multiple containers in the same Pod can share the guest VM/network/volumes; do not co-locate two untrusted tenants just because the Pod uses a VM.

**19. Does a dedicated node pool mean a dedicated physical host?**

No. Cloud nodes can be VMs on shared hardware, and node pools in the same cluster still share the control plane/IAM/services.

**20. Do taints/tolerations guarantee tenant Pods cannot reach protected nodes?**

Not by themselves. Tenants can add tolerations/affinity if RBAC/admission does not restrict them. Trusted labels, policies, and actual placement validation are required.

**21. Does a dedicated cluster prevent every cross-tenant attack?**

No. Shared org IAM, registries, KMS, networking/peering, admins, and CI pipelines remain common trust boundaries unless separated.

**22. How does confidential computing differ from standard microVMs?**

It can add data-in-use/attestation protection against certain host/hypervisor threats on supported TEE platforms. It does not replace secure coding, RBAC, networking, or key lifecycles.

**23. What does remote attestation confirm?**

It can supply evidence about platform/workload measurements and environment validity per policy; it requires verifier trust, freshness/nonces, reference measurements, and key binding. It does not prove an app has no bugs.

**24. If an app inside a TEE suffers RCE, can data still be stolen?**

Possibly. An attacker can use the app's legitimate privileges to decrypt/read/send data if the app and egress permit. TEEs do not fix app authorization bugs.

**25. Do we need TEEs for every workload holding customer data?**

No. Evaluate the threat actor (host operator/hypervisor), data sensitivity, attestation requirements, cost, and existing controls.

**26. Must NetworkPolicy block the cloud metadata server?**

Depends on threat model and integrations. If the workload does not need metadata/IAM, restrict that path; verify CNI/network implementation and provider-specific paths.

**27. What if we use Kata, yet the ServiceAccount has cluster-admin?**

Still very dangerous. A compromised app can use the high-privilege token to call the Kubernetes API without breaking out of the VM. Trim RBAC/auto-mount and restrict egress.

**28. Does a read-only volume mount provide absolute protection for tenant data?**

No. It blocks writes through that mount; other writers or misconfigured ACLs/backends can still read/write, and the app can read unauthorized data if mounted.

**29. Can two microVMs sharing an RWX PVC be considered tenant-isolated?**

Better compute isolation alone is insufficient. Storage ACLs/mounts must be authorized, datasets/caches separated, and negative read/write tests run.

**30. Is `runtimeClassName: kata` enough to prove a Pod uses a microVM?**

No. You need `RuntimeClass.handler`, node CRI config, actual runtime/guest evidence, node placement, and admission no-fallback tests.

**31. What happens if the RuntimeClass handler does not exist on a node?**

The Pod may fail at scheduling/kubelet/runtime depending on cluster settings. Never fall back automatically to another runtime when isolation policy is mandatory.

**32. Is `RuntimeClass.overhead` always the exact real-world overhead?**

No. It is resource-budgeting metadata; measure p95/p99 startup, CPU/memory, and VM density on real workloads.

**33. Why can a sandbox break an app even though the OCI image didn't change?**

Syscall/filesystem/network/device semantics, guest kernel, seccomp/LSM, and host integration may differ from the default runtime. Compatibility tests are needed.

**34. Should we drop the sandbox runtime to quickly fix a FUSE/GPU error?**

Not by default. If a hard threat requirement demands strong isolation, find an equivalent compatible solution or a time-bound risk approval.

**35. Does a signed image prove the sandbox is secure?**

No. Signatures/provenance protect software supply chains per verification config, while guest/host runtime boundaries and IAM are separate controls.

**36. Do guest kernels/VMMs also need CVE patching?**

Yes. VM-based runtimes add guest kernels/rootfs/VMMs/agents to the patch inventory alongside the host kernel/CRI and application image.

**37. Is runtime monitoring still needed once microVMs are used?**

Yes. Audit credential/data operations, runtime anomalies, guest patch/drift, incidents, and resource exhaustion within privacy controls.

**38. Should public kernel exploits be used to test escapes in production?**

No. Use vendor advisories, runtime/version inventories, static reviews, sandbox negative access tests, and authorized security assessments; never test exploits in production.

**39. Does a `Running` Pod prove the boundary is enforced?**

No. Running is merely a Pod phase; verify the actual runtime handler/guest/node placement, identity/storage/egress, and policy coverage.

**40. What makes a good isolation decision?**

A clear threat model, controls matched to attack paths, acceptable compatibility/cost, no-bypass policies, runtime evidence, negative tests, patch/incident/rollback plans, and owner-approved residual risk.

## 32. References and Further Reading

Official documentation can change by **Kubernetes version, CRI runtime, host kernel, sandbox runtime, VMM/hypervisor, CNI/CSI, hardware TEE, and cloud provider**. Before implementing or drafting compliance statements, verify against implementation docs and release notes for your target platform. Examples in this lesson use placeholders to prevent accidental application to real clusters.

### 32.1. Kubernetes Runtime, Node Placement, and Pod Security

- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/): `RuntimeClass.handler`, scheduling, and overhead semantics.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, Linux capabilities, seccomp, AppArmor/SELinux, privilege escalation.
- [Kubernetes — Linux User Namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): `hostUsers`, requirements, and volume/runtime support.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): privileged/baseline/restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit for namespaces.
- [Kubernetes — Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): node selectors/affinity and scheduling.
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): scheduler matching, not a host isolation boundary.
- [Kubernetes — Node Isolation/Restriction](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#noderestriction): node labels and NodeRestriction considerations.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory budgets.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): network segmentation and CNI enforcement.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): Pod API identity and token mounts.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): least-privilege Kubernetes API access.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC access modes and shared data.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): built-in enforcement and webhook integration.

### 32.2. Linux Kernel Isolation Primitives

- [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): Linux namespace types and semantics.
- [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mapping and capabilities.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): Linux capability system.
- [Linux man-pages — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): syscall filtering primitives.
- [Linux man-pages — cgroups(7)](https://man7.org/linux/man-pages/man7/cgroups.7.html): resource control groups.
- [Linux kernel documentation](https://docs.kernel.org/): LSM, security subsystems, and virtualization details.
- [AppArmor](https://apparmor.net/): security profile model.
- [SELinux Project Wiki](https://selinuxproject.org/page/Main_Page): mandatory access control concepts.

### 32.3. Sandboxed Runtimes, MicroVMs, and Confidential Computing

- [gVisor official documentation](https://gvisor.dev/docs/): userspace-kernel sandbox architecture, runtime installation, and limitations.
- [gVisor GitHub](https://github.com/google/gvisor): source, releases, security updates, and implementation.
- [Kata Containers](https://katacontainers.io/): VM-based sandboxed container runtime architecture.
- [Kata Containers GitHub](https://github.com/kata-containers/kata-containers): source, supported hypervisors, releases, guest kernel/runtime compatibility.
- [Firecracker microVM GitHub](https://github.com/firecracker-microvm/firecracker): microVM/VMM design, devices, release/security information.
- [Confidential Containers](https://confidentialcontainers.org/): confidential containers architecture and attestation concepts.
- [Confidential Computing Consortium](https://confidentialcomputing.io/): confidential computing/TEE terminology.
- [Kubernetes CSI documentation](https://kubernetes-csi.github.io/docs/): storage drivers, capabilities, and data paths.
- [Docker rootless mode](https://docs.docker.com/engine/security/rootless/): rootless daemon and container runtime.
- [Docker user namespace remapping](https://docs.docker.com/engine/security/userns-remap/): Docker UID/GID mapping.

**Note:** These sources describe project/platform capabilities; they do not certify that a specific cluster provides the corresponding guest kernel isolation, TEE, or device boundary without configuration and verification evidence.

### 32.4. Threat Modeling, Supply Chain, and Hardening

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container image, runtime, host, and orchestrator risks.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): least privileges, isolation, and host interface risks.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Pod hardening, RBAC, network policies, workloads.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): baseline security review for clusters/nodes.
- [MITRE ATT&CK Containers Matrix](https://attack.mitre.org/matrices/enterprise/containers/): container/cloud attack techniques and detection mapping.
- [SLSA](https://slsa.dev/): software supply-chain integrity/provenance framework.
- [Sigstore](https://docs.sigstore.dev/): artifact signature/verification ecosystem.
- [Open Policy Agent](https://www.openpolicyagent.org/docs/latest/): policy-as-code concepts.
- [Kyverno](https://kyverno.io/docs/): Kubernetes policy validation/mutation.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/): Kubernetes admission constraints.

### 32.5. Key Vocabulary

| Term | Meaning |
|---|---|
| **Shared-kernel container** | Linux container sharing a single host kernel with peer workloads |
| **Linux namespace** | Mechanism partitioning certain process resource views |
| **Kubernetes Namespace** | Resource/RBAC/API scope; does not create a guest kernel |
| **Cgroups** | Resource limits/accounting for processes |
| **Capabilities** | Fine-grained process privileges split from traditional root |
| **Seccomp** | System call filter governed by policy |
| **LSM** | Linux Security Module such as AppArmor/SELinux |
| **User namespace** | Maps UIDs/GIDs and capabilities per namespace |
| **Rootless runtime** | Daemon/runtime running without host-root by supported design |
| **Sandboxed runtime** | Runtime adding an intermediary/VM layer to reduce attack surface |
| **Userspace kernel** | Implementation of many kernel interfaces in userspace, e.g., gVisor Sentry |
| **Guest kernel** | Kernel running inside a VM, separated from the host kernel |
| **MicroVM** | Minimal VM aimed at reducing overhead/boot/device complexity |
| **Hypervisor/VMM** | Component providing/coordinating virtualization and VM execution |
| **RuntimeClass** | Kubernetes resource selecting the CRI runtime handler for a Pod |
| **CRI handler** | Runtime handler name configured on the node/CRI |
| **Dedicated node** | Node reserved for a workload class/trust domain per placement and governance |
| **Dedicated cluster** | Separate API/control plane cluster per scope/infrastructure |
| **TEE** | Trusted Execution Environment with platform-dependent protection/attestation capabilities |
| **Remote attestation** | Process verifying execution environment evidence against a trust policy |
| **Blast radius** | Scope of assets/tenants impacted when a boundary fails |
| **Residual risk** | Remaining risk after controls, requiring owner acceptance |
| **No silent fallback** | Never automatically switching to a weaker runtime when the sandbox handler is unavailable |
| **Negative test** | Testing a scenario blocked by policy and verifying proper denial |
| **PASS_CONFIG** | Configuration/manifests/source policies valid in intent |
| **PASS_ADMISSION** | API admission enforces scope/allow-deny as expected |
| **PASS_OPERATIONAL** | Runtime evidence, performance, identity/storage/network controls pass |

### 32.6. Sample Final Decision for a Workload

```yaml
# ARCHITECTURE REVIEW RECORD — documentation, not a Kubernetes resource.
review_id: ADV-ISOLATION-LESSON-001
workload: customer-code-execution
trust_boundary: cross-customer
attacker_initial_access: arbitrary-native-code
asset_impact:
  confidentiality: high
  integrity: high
  availability: medium
hard_requirements:
  - no-shared-host-kernel-with-other-customer-workloads
  - no-direct-cloud-metadata-access
  - no-unnecessary-kubernetes-api-credential
  - per-tenant-isolated-storage
selected_boundary: vm-based-sandbox
requested_runtime_class: sandboxed-lab
evidence_still_required:
  - actual-cri-handler-and-guest-kernel
  - correct-node-pool-and-no-fallback
  - negative-network-and-volume-access-tests
  - guest-vmm-and-host-cve-inventory
  - workload-compatibility-benchmarks
  - teardown-and-rollback-drill
residual_risks:
  - guest-hypervisor-or-device-vulnerabilities
  - authorized-application-data-exfiltration
  - cloud-control-plane-identity-configuration
decision: NEEDS_REVIEW
risk_owner: platform-security
```

This is *a template for practicing reasoning*: it lacks evidence from a real deployment, so its proper status is `NEEDS_REVIEW`, not `PASS`.

## Summary

**Default container isolation is a valuable boundary, yet not an independent-kernel boundary.** Namespaces, cgroups, capabilities, seccomp, AppArmor/SELinux, and non-root reduce privileges, resources, and attack surfaces; they do not erase the fact that multiple containers can share the host kernel. When an attacker controls arbitrary native code, mutually untrusted customers share a node, or the impact of kernel/host compromise is too high, enhanced isolation must be evaluated.

Choices must align with the **threat model**: rootless/user namespaces reduce certain host-root risks while still sharing a kernel; gVisor reduces direct exposure to many host-kernel syscalls through a userspace sandbox; Kata/microVMs add a guest kernel/hypervisor boundary; dedicated nodes/VMs/clusters separate co-tenancy and portions of the control plane; confidential computing/attestation address specific host/hypervisor confidentiality threats. **No solution automatically fixes RBAC, secrets, network egress, shared volumes, image provenance, or vulnerable applications.**

A solid DevSecOps workflow consists of **identifying assets and attackers → modeling attack paths → hardening + restricting identity/data/network → choosing the right compute boundary → checking RuntimeClass/CRI/guest evidence → testing compatibility and negative access → rolling out with no-silent-fallback → patching/monitoring/incident response**. Success is not merely a `Running` Pod or a RuntimeClass named "sandbox," but **risk mitigated by a verified, operable boundary with explicit ownership of residual risks**.
