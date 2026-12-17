# Security Responsibilities in Managed Kubernetes

Using managed Kubernetes such as Amazon EKS, Google Kubernetes Engine (GKE), or Azure Kubernetes Service (AKS) spares engineering teams from operating the entire control plane themselves. However, **“managed” does not mean “the provider is responsible for all security in the cluster.”** A Pod running with excessive privileges, a registry holding untrusted images, a Secret leaked in logs, or an improperly shared PersistentVolume can still cause a severe incident even while the control plane is healthy.

In the **DEVSECOPS_CONTAINER_SECURITY** module, learners protect containers across **build → distribution → workload execution**: image design, vulnerability scanning, SBOMs, registry protection, Linux privilege limits, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson in the **Kubernetes Boundaries** chapter clarifies the **shared security responsibility model** among the cloud provider, the platform team operating the cluster, and application teams—aiming to eliminate gaps where each party assumes “the other side handled it.”

> **Principle:** a managed service offloads **part of infrastructure operations**, not ownership of data, identities, images, application permissions, workload configuration, and business risk. Exact boundaries depend on the **provider, cluster mode, service configuration, and applicable responsibility agreement**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the control plane, data plane, nodes, Pods, cloud IAM, Kubernetes RBAC, and each party's responsibilities.
2. Build a layered responsibility matrix covering cloud infrastructure, API server/etcd, worker nodes, images, workloads, networking, secrets, storage, logging, backups, and incident response.
3. Compare how responsibility boundaries shift between **managed control plane + node pools** and **more deeply managed node modes**, without assuming all products share identical contracts.
4. Identify controls the organization must proactively deploy: least-privilege IAM/RBAC, Pod Security Admission, NetworkPolicy, image verification, secret management, encryption, auditing, and upgrades.
5. Perform **read-only** labs to inventory protections, a **server-side dry-run** lab proving admission rejects unsafe Pods, and a namespaced ServiceAccount permission lab.
6. Create responsibility handoff checklists, verification evidence sets, exception workflows, and incident response runbooks requiring provider coordination.

## 1. Understanding “Managed Kubernetes” and “Shared Responsibility”

Kubernetes separates:

- **Control plane:** API server, scheduler, controller manager, and etcd state store (implementation details decided by the service).
- **Data plane:** worker nodes, kubelet, container runtime, CNI/CSI, and Pods running workloads.
- **Cloud layer:** account/project/subscription, VPC/VNet, IAM, compute, block/object storage, KMS, load balancers, logging, and backups.
- **Application layer:** images, code, dependencies, secrets, service identities, customer data, and business logic.

```mermaid
flowchart TD
    P["Cloud provider"] --> CP["Managed Kubernetes control plane"]
    P --> INF["Physical / underlying cloud infrastructure"]
    INF --> NP["Node pools or provider-managed node mode"]
    O["Organization platform team"] --> CFG["Cluster config, IAM/RBAC, CNI/CSI, admission"]
    O --> NP
    A["Application team"] --> W["Pod spec, image, secrets, data, service permissions"]
    W --> NP
    CFG --> CP
    S["Security / governance team"] --> POLICY["Policies, verification, monitoring, response"]
    POLICY --> CFG
    POLICY --> W
```

This diagram illustrates **coordination zones**, not immutable responsibility lines. In modes such as GKE Autopilot, EKS Fargate, or deeply managed node services, the provider handles more node/runtime tasks. In clusters with customer-configured **VM node pools**, the organization still decides many node OS, version, networking, and lifecycle settings.

### Three Practical Parties Within an Organization

1. **Provider:** responsible under the service contract for the cloud/control-plane components they manage; feature support varies by product.
2. **Platform/SRE/cluster operator team:** owns tenant configuration, network connectivity, access, assigned upgrades, node pools, shared policies, auditing, and recovery plans.
3. **Development teams and data owners:** own code/images, Pod configs, workload permissions, secrets, communication flows, data, app backups, and vulnerability remediation.

Security, legal, or audit teams can **approve requests and monitor**; that does not mean they operate individual Pods directly. Every responsibility needs **one executing owner and coordinating parties**, rather than labeling it vaguely “shared” with no owner.

## 2. Layered Responsibility Matrix

| Layer / Asset | Provider Typically Handles | Organization Must Handle or Verify |
| --- | --- | --- |
| Data center, hardware, hypervisor | Physical security and underlying cloud infra per contract | Choose region, classify data, verify compliance requirements and service limits |
| Managed API server/etcd | Operating, availability, and maintaining the managed control plane | Configure endpoints, authn, RBAC, auditing, version/upgrade windows, and encryption per provided features |
| Control-plane patches | Patching system/provider components within service scope | Track advisories, choose customer-owned upgrade versions/cadence, test compatibility |
| Worker node OS/runtime | May assist at varying levels depending on node mode | On standard node pools: configure, update, restrict metadata, node identity, hardening, and node replacement per contract |
| Kubernetes identity & access | Provides IAM/OIDC and integration hooks | User MFA/rights, cloud IAM → Kubernetes access mapping, Roles/ClusterRoleBindings, ServiceAccounts |
| Container images & dependencies | Provides registry/scanner depending on product | Choose base images, scan, SBOM, sign, verify digests, promotion policy, and CVE remediation |
| Workload runtime | Provides scheduling/runtime infrastructure | `securityContext`, non-root, capabilities, seccomp, volume mounts, Pod Security, and least privilege |
| Network | VPC/VNet, load balancers, firewalls/CNI per feature set | Segmentation, private API endpoints, Service exposure, ingress/egress allowlists, and live verification |
| Secrets & encryption | KMS/Secret Manager and encryption features when enabled/configured | Secret lifecycle, access rights, rotation, avoiding logs/env, key policies, PVC encryption, and data copies |
| Storage & backups | Storage durability and snapshot/backup mechanisms per service | PV/PVC rights, reclaim policies, retention, restore tests, residual data, and deletion requests |
| Logging & monitoring | Log/metrics ingestion platform and select control-plane signals | Enable sources, retention, alerts, Pod/identity correlation, and response runbooks |
| Incident response | Investigate/remediate provider infrastructure within contract scope | Detect app/account threats, isolate, rotate secrets, coordinate support, and notify |

Read the “Provider” column as **expectations to verify**, not a uniform guarantee across EKS/GKE/AKS or every tier. For example, control-plane encryption at rest may be on by default, configurable, or require customer-managed KMS depending on service and version. Never claim every cluster encrypts all data solely because it is managed.

### Decisions the Provider Cannot Make for You

- Whether a developer gets `cluster-admin` and who approves that privilege.
- Which Pods can use `privileged`, `hostPath`, `hostNetwork`, or which ServiceAccount.
- Which apps can reach APIs/databases and what customer data leaves to the Internet.
- Which image/commit is approved for release, which CVEs receive exceptions, and which secrets must rotate.
- Which snapshots/backups must be retained or purged for business, legal, or incident needs.

## 3. How Deployment Modes Shift Boundaries

Never say “the provider manages the nodes” without specifying the **mode**:

| Deployment Style | Provider Operational Scope (High Level) | What the Organization Must Still Do |
| --- | --- | --- |
| Managed control plane + VM node pool | Provider runs control plane; node OS/runtime may get image or update tooling | Choose node pools/upgrades/identity/network, run assigned node tasks, harden workloads |
| Managed node group / auto-repair & auto-upgrade pool | Provider automates portions of node lifecycle per config | Enable/tune upgrade policies, protect node identity, monitor disruptions and patch cadence |
| Autopilot / serverless / container-oriented compute | Provider manages most compute/node layers and enforces Pod constraints | Manage images, IAM/RBAC, data, network policies, allowed runtime rights, and app response |
| Self-managed Kubernetes on VMs | Organization operates most of control plane and nodes | Also manage etcd, API server, control-plane patching, and cluster backups |

Illustrative examples: **Amazon EKS** manages the control plane; EKS managed node groups automate much of provisioning/lifecycle, yet customers still design node configs, permissions, and upgrade policies. **GKE Standard** gives customers deeper control over node pools; **GKE Autopilot** shifts more node duties to Google while restricting workload configurations. **AKS** manages the control plane and provides node pool management/upgrade tooling, while customers still configure access, networking, versions, and workloads per mode. Compute modes such as Fargate/Auto Mode carry distinct conditions—check current product docs at deployment time.

**Do not infer:** “autopilot” ≠ no need to inspect images; “managed node group” ≠ all Pods use seccomp and non-root; “control plane has an SLA” ≠ applications need no availability, backup, or disaster recovery design.

### Mode Selection Checklist

- Which features require host-level agents, kernel modules, eBPF, specific storage, or specific CNI?
- Who has SSH/SSM access to nodes and who patches the node OS? Is there an automated upgrade schedule and rollback plan?
- Does the provider restrict `hostNetwork`, `privileged`, `hostPath`, or DaemonSets?
- How do workload identity and cloud IAM work? Can Pods reach instance metadata?
- Where are control-plane logs, audit events, flow logs, node logs, and runtime telemetry collected?
- What are the service's terms for backups, DR, key ownership, snapshot retention, and shared responsibility?

## 4. Identity & Access: Cloud IAM Is Not Kubernetes RBAC

Typical permission layers:

```mermaid
flowchart LR
    U["Staff / CI identity"] --> IAM["Cloud IAM / Identity Provider"]
    IAM --> AUTHN["Kubernetes API authentication"]
    AUTHN --> RBAC["Kubernetes RBAC authorization"]
    RBAC --> API["API objects: Pods, Secrets, RBAC ..."]
    P["ServiceAccount in Pod"] --> TOKEN["Projected token / workload identity"]
    TOKEN --> API
    TOKEN --> CLOUD["Cloud APIs via IAM federation"]
```

- **Cloud IAM** governs permissions on cloud resources (and certain cluster connection/authentication paths).
- **Kubernetes authentication** identifies the caller sending an API request.
- **Kubernetes RBAC** decides actions on Kubernetes objects (`get/list/create/update/delete`, namespaced or cluster-scoped).
- **ServiceAccount** is the workload's identity inside Kubernetes. When linked with workload identity federation, it can also call cloud APIs under separate permissions; **both** RBAC and cloud permissions must be audited.

Someone granted cloud “owner/admin” does not automatically share identical cluster RBAC across every service or config, and vice versa. An account holding Kubernetes `cluster-admin` is not automatically a cloud subscription owner, yet can spawn Pods and attach credentials/workload identities to expand impact if poorly locked down.

### Kubernetes Permissions Requiring Close Review

| Permission or Setting | Risk | Direction to Reduce Privilege |
| --- | --- | --- |
| `cluster-admin` / creating `ClusterRoleBinding` | Cluster-wide scope, easily breaks tenant separation | Emergency/ops teams only, audited, time-bound, MFA via IdP |
| `get/list/watch secrets` | Can expose tokens, passwords, app keys | Scope per app/namespace; prefer external secret manager access |
| `create pods`, `update deployments` | Can run images/mounts/ServiceAccounts holding rights | Admission policies, SA limits, image allowlists, namespace isolation |
| `impersonate` users/groups/ServiceAccounts | Can inspect or act as other identities if overly broad | Strictly limited, audited, and reviewed |
| Create/edit `RoleBinding`/`ClusterRoleBinding` | Can escalate rights if admission and RBAC checks are weak | Enforce RBAC governance and approvals |
| Overly broad cloud IAM on nodes/Pods | Workloads call cloud services outside their scope | Separate workload identities, short-lived tokens, trim node IAM roles |

**Never leave token automounting on blindly.** If an app does not call the Kubernetes API, set `automountServiceAccountToken: false` on the ServiceAccount or Pod. If it does, use short-lived projected tokens with proper audiences and tight RBAC, never copy tokens into images/logs, and verify provider-specific cloud workload identity validation.

### Least-Privilege ServiceAccount, Role, and RoleBinding Example

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: boundary-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-metadata-reader
  namespace: boundary-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-to-pod-metadata
  namespace: boundary-lab
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: boundary-lab
roleRef:
  kind: Role
  name: pod-metadata-reader
  apiGroup: rbac.authorization.k8s.io
```

The Role grants only `get/list` on Pods in `boundary-lab`—**no** Secret reads or Deployment edits. `automountServiceAccountToken: false` shrinks token exposure, which also means a Pod using this SA **does not automatically receive a token to call the API**. When API calls are genuinely needed, provide tokens intentionally with controlled permissions/audiences rather than removing the flag merely to silence an `Unauthorized` error.

## 5. API Server/Control Plane: Configuration Responsibility Still Belongs to the Organization

The provider runs the API server and etcd, yet secure configuration of the **access path** remains largely the customer's responsibility.

### Controls to Verify

1. **Endpoint exposure:** private control-plane endpoint or source IP allowlists per product; if public, enforce network controls, strong identity, MFA, and logging.
2. **Authentication:** integrate IdP/cloud IAM, disable/manage long-lived credentials, and design audited break-glass accounts.
3. **Authorization:** namespace/team-scoped RBAC; avoid casually granting `cluster-admin` to groups.
4. **Admission:** Pod Security Admission (PSA), policy engines, and registry/image signature verification as required.
5. **Audit:** enable/collect **control-plane audit logs** where offered and configured; know log sinks, retention, and access controls.
6. **Data encryption:** distinguish etcd/Secret encryption from PVC/object storage encryption; if using customer-managed KMS, govern key ownership and access.
7. **Version & lifecycle:** cluster upgrades, API deprecations, certificate rotation, and downtime protection; never stay on end-of-life versions.

### API Audit Logs Differ from Kubernetes Events and Container Logs

- **API audit logs:** who called the Kubernetes API, verb/resource/response, and timestamp (per provider policy/config).
- **Events:** lifecycle/health notices in the cluster; do not replace security auditing.
- **Pod stdout/stderr logs:** emitted by the application; cannot show who modified a RoleBinding or cluster privileges.
- **Cloud activity logs:** who changed IAM/VPC/cluster control settings via cloud APIs; do not replace all Kubernetes API audit verbs.

To investigate an unauthorized `ClusterRoleBinding` or privileged Pod creation, correlate **cloud IAM events + Kubernetes API audits + admission decisions + runtime evidence**. Never rely on `kubectl get events` alone to claim adequate auditing.

## 6. Nodes and Runtime: How Far Does Provider Management Go?

With VM node pools, the organization normally still decides or must verify:

- OS image/node release channels and node update/replacement plans.
- Node IAM roles/managed identities, instance metadata access, and cloud API permissions.
- Kubelet/container runtime configs and protection of sockets/runtime endpoints.
- Network policies, node firewalls, routing, CNI, and `hostNetwork` exceptions.
- CSI drivers, node-level storage, log collection, and runtime agents.
- Node taints/tolerations, affinity, and dedicated node pools for high-risk workloads.

Some functions are automated by the provider, yet that automation must still be **verified for live status and configuration**. On Autopilot/serverless clusters, app teams may **have no node access** and cannot install arbitrary host-level agents. In that case, build visibility using managed service signals, admission, network telemetry, or platform-supported solutions.

**Never treat a “managed” node group as a strong tenant isolation boundary.** Pods on the same node share a kernel. When stronger trust boundaries are required, consider dedicated node pools, sandboxed runtimes, or separate clusters per policy; a namespace is a naming scope, not a hypervisor.

### CVE Remediation Paths

| Where Does the CVE Appear? | Typical Primary Owner | What to Verify |
| --- | --- | --- |
| Managed API server/etcd | Provider, per service responsibility | Advisory, tenant impact, config preconditions, ETA, and customer actions |
| Kernel/container runtime on VM nodes | Provider/platform team depending on mode | New node image, node replacement, drain/PDB, rollback, and exploitation signs |
| CNI/CSI addons | Platform team or provider depending on install method | Addon version, patch ownership, policy/storage compatibility |
| Base image / libraries inside Pod | App team / image owner | Scan, update dependencies, rebuild/rescan/resign image, and roll out |
| App logic/API | Application team | Code fix, tests, threat model, privilege adjustments, and abuse controls |

## 7. Pod Security and the Limits of Namespace Boundaries

Kubernetes namespaces group resources, quotas, and RBAC/NetworkPolicy scope, yet **do not isolate the kernel, network, or cloud identity by themselves**. A Pod with `privileged: true`, sensitive `hostPath`, host namespaces, or broad ServiceAccount rights can affect the node and other workloads once created.

### Pod Security Standards and Admission

Kubernetes Pod Security Standards (PSS) define `Privileged`, `Baseline`, and `Restricted`. Pod Security Admission (PSA) provides `enforce`, `warn`, and `audit` modes per namespace (barring cluster-level exemptions). `warn` and `audit` **do not block**, while `enforce` rejects Pods violating the active standard.

Example policy labels for a **lab** namespace:

```bash
kubectl label namespace boundary-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite
```

`hostNetwork: true`, `hostPID: true`, and `hostIPC: true` are forbidden under Baseline and Restricted; Restricted further constrains capabilities, privilege escalation, seccomp, and users per standard version. PSA checks a **defined set of Pod criteria**—it does not verify image digests/signatures, NetworkPolicy, Secret contents, cloud IAM, or CVEs. Full coverage requires additional admission policies and runtime checks.

### Low-Privilege Pod Sample

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safe-probe
  namespace: boundary-lab
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

In production, pin images to vetted digests rather than tags alone. This file only illustrates privilege reduction; still adapt writable filesystem mounts, AppArmor/SELinux, readiness probes, requests/limits, networking, and supply-chain policies.

### Choosing Matching Controls

| Control Area | Tools / Elements | What to Verify |
| --- | --- | --- |
| Pod privilege & namespace | PSS + PSA `enforce`, policy engine | Violating Pods are genuinely rejected |
| RBAC | Roles/ClusterRoles/Bindings | Identities can perform only approved actions |
| Image trust | Registry allowlists + signature/digest/provenance admission | Wrong-signer or unapproved-digest images are blocked |
| Traffic | NetworkPolicy (enforced by CNI), gateway/host firewalls | Allowed paths succeed, denied paths fail |
| Runtime isolation | Non-root, seccomp, capabilities, sandbox runtime | Appropriate behavior and kernel restrictions |
| Tenant separation | Namespaces, quotas, dedicated nodes/clusters if needed | No cross-namespace privilege or data leakage |

## 8. Whose Responsibility Are Workload Identity, Secrets, and Data?

The provider may offer **cloud Secret Manager**, managed KMS, and workload identity federation, yet the organization decides who can read secrets and where data resides.

### A Sound Secret Delivery Flow

```mermaid
flowchart LR
    P["Pod + dedicated ServiceAccount"] --> W["Workload identity federation"]
    W --> IAM["Scoped Cloud IAM role"]
    IAM --> SM["Secret Manager / KMS"]
    SM --> P
    P --> APP["App uses secret in memory"]
    APP -. "No logging / no baking into image" .-> GUARD["Runtime policy"]
```

In practice, apps fetch secrets via APIs or mount them through CSI/secret integrations; identity and token details differ across EKS, GKE, and AKS. **Never** share one cloud role across all Pods, attach a cloud owner role to nodes where workloads can abuse it, or use non-expiring static ServiceAccount tokens.

Standard Kubernetes Secrets store `base64` values in manifests/APIs: **base64 is encoding, not encryption**. Secrets can be encrypted in etcd when configured/supported, yet authorized Pods can still read mounted/API values and applications can still leak secrets in logs or files.

| Asset | Provider May Assist With | Organization Must Handle |
| --- | --- | --- |
| KMS keys | Key management APIs, block/object/etcd encryption per service | Key usage policies, rotation, ownership, backups, revocation |
| Kubernetes Secrets | Storage in API/etcd with service-tier encryption | RBAC, namespace isolation, avoiding plaintext manifests, rotation |
| PVC/PV | Storage backend, CSI, encryption options | Reclaim/snapshot/backup settings, ACLs, data classification, retention |
| Backups | Managed snapshot/backup tooling | Restore testing, access control, cross-region copies, legal hold, deletion |
| Logs | Platform logging ingestion | Redaction, retention, access control, secret-leak monitoring |

**Secure storage does not come automatically from a managed cluster.** Deleting a Pod can leave its PVC behind; deleting a PVC leaves PVs subject to `Retain` or `Delete` reclaim policies; cloud snapshots/backups follow separate lifecycles. Data owners must enforce inventory, retention, and sanitization/crypto-erasure on the backend rather than assuming disappearing Kubernetes objects purge data.

## 9. Network Isolation and Cloud Networking: Two Layers Must Align

An application behind a Kubernetes `Service` or `Ingress` can still leak publicly via `LoadBalancer`/`NodePort`, misconfigured cloud firewalls, or host networking. Conversely, even when cloud security groups block public ports, Pods inside the cluster can still move laterally to backends without NetworkPolicies.

| Connection Path | Relevant Controls | Owners Who Must Verify |
| --- | --- | --- |
| Internet users → LB/Gateway | Cloud firewall, TLS, WAF/Ingress/Gateway auth | Platform + app/security |
| Gateway Pod → backend Pod | Service routing, CNI NetworkPolicy ingress/egress | Platform CNI + service owner |
| Pod → internal database | NetworkPolicy, DB auth, cloud subnets/firewalls | App owner + network/data |
| Pod → Internet | Egress gateway, proxy, DNS policy, NAT, cloud firewall | Platform/network + service owner |
| Pod → metadata/node API | Node IAM, metadata protection, host firewall/CNI controls | Platform + cloud security |
| API client → Kubernetes API server | Private endpoint/authorized networks, IdP, RBAC | Platform/cloud IAM |

**Standard NetworkPolicy APIs are L3/L4** with additive *allow* semantics. A default-deny policy does not override another overly broad allow rule; declaring a policy does not prove CNI enforcement. Node/`hostNetwork` traffic, NAT, and DNS caching can exhibit plugin-specific behavior. Test both **allowed** and **must-be-blocked** paths in practice, inspecting CNI flow verdicts where available.

### Shared Responsibility When “Egress Policy Doesn't Work”

If Pods can reach the Internet by default:

1. Application teams must know which egress dependencies are needed and declare them.
2. Platform teams verify NetworkPolicy CNI support, default-deny/allowlists, and NAT paths.
3. Cloud security verifies firewalls, egress gateways, and proxy IAM.
4. Security assesses data exfiltration risk and test evidence.

Never blame the provider wholesale: the provider supplies tooling that may not enforce your enterprise's policy out of the box.

## 10. Lab A — Read-Only Security Boundary Inventory

**Purpose:** gather configuration evidence from an authorized cluster, distinguishing what you can verify yourself from what requires platform/cloud teams. Make zero cluster changes, never read Secret values, never dump raw kubeconfigs, and never guess “safe” when the API returns `Forbidden`.

### 10.1 Prerequisites

- `kubectl` and a valid kubeconfig for a **test cluster or authorized audit cluster**.
- Knowledge of cluster/project/subscription name and node management mode from the cloud portal/infra docs; `kubectl` alone **does not reveal enough** to confirm provider mode reliably.
- No `cluster-admin` required. Some commands may be blocked by RBAC; record those as **missing data**.

### 10.2 Check Context, Own Permissions, and Security Labels

```bash
# Confirm the right cluster; never print raw tokens or kubeconfigs.
kubectl config current-context
kubectl auth can-i get pods --namespace default
kubectl auth can-i create clusterrolebindings

# Read-only commands; record Forbidden in the report if encountered.
kubectl get namespaces --show-labels
kubectl get nodes -o wide
kubectl get networkpolicies --all-namespaces
```

**Interpretation:**

- `kubectl auth can-i` evaluates the **currently active identity**, not an application ServiceAccount.
- A `yes` for `create clusterrolebindings` flags a sensitive permission to review, **not automatically a violation** if run as an approved admin.
- A namespace carrying `pod-security.kubernetes.io/enforce=restricted` shows intent, yet requires admission testing in case cluster exemptions or other webhooks apply.
- `kubectl get networkpolicies` does not prove CNI enforcement; **dataplane tests** are needed.

Never post output containing internal IPs, node names, sensitive labels, or customer-identifying namespace names publicly. For compliance environments, store evidence in an access-controlled repository.

### 10.3 Inventory ServiceAccounts and Risky Pod Configurations

If granted `list pods`:

```bash
kubectl get serviceaccounts --all-namespaces

# Sensitive Pod-spec fields; read metadata/config only.
kubectl get pods --all-namespaces -o custom-columns=\
NS:.metadata.namespace,NAME:.metadata.name,SA:.spec.serviceAccountName,\
HOST_NET:.spec.hostNetwork,HOST_PID:.spec.hostPID,HOST_IPC:.spec.hostIPC

# Check rolebindings in an authorized namespace:
kubectl get rolebindings -n default
```

Never run `kubectl get secrets -A -o yaml`, `kubectl config view --raw`, or dump tokens into reports. When spotting `hostPID`/`hostNetwork` on system Pods, check against **approved exceptions** for CNI/monitoring agents rather than assuming a vulnerability automatically.

### 10.4 Evaluate Observability

Answer using gathered evidence or operator confirmation:

| Question | Evidence Source | If Unverified |
| --- | --- | --- |
| Is the API server public or private? | Managed cluster settings / cloud console; endpoint config | Record `UNKNOWN`; do not infer from `kubectl` connecting |
| Is API server auditing enabled? | Cloud logging config, sink, and a queryable audit event | Record `UNKNOWN`; Kubernetes Events are no substitute |
| Who patches the node OS? | Cluster mode, node image releases, upgrade schedule, contract | Identify owner to confirm |
| Do kubelet/runtime have security signals? | Node agents or managed runtime telemetry | Note coverage gap if node mode restricts agents |
| Does NetworkPolicy take effect? | Real path allow/deny tests + CNI verdicts | Never mark PASS solely from YAML |
| Under what policy are PVCs/snapshots deleted? | StorageClass/PV metadata, CSI/cloud backup catalog | Do not infer from deleted Pod/PVC |

**Lab A completion criteria:** a table listing “verified,” “unverified,” responsible owners, and next actions. An honest `UNKNOWN` beats an unsupported `PASS`.

## 11. Lab B — Proving Pod Security Admission Blocks Host PID

This lab uses a **fresh namespace in a test cluster** and **`server-side dry-run`**, creating zero live Pods. Never alter production namespace policies. The goal is proving that a customer-configured control is **actually enforced** by the API server even when the provider operates the control plane.

### 11.1 Create a Safe Namespace

```bash
kubectl create namespace boundary-lab
kubectl label namespace boundary-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite
kubectl get namespace boundary-lab --show-labels
```

If the namespace already exists, **stop and verify ownership** rather than overwriting another team's labels. Depending on Kubernetes version, you can add `pod-security.kubernetes.io/enforce-version` to pin a reviewed policy version; do not force a minor version incompatible with your cluster.

### 11.2 Manifest That Must Be Rejected: Host PID

Save `bad-hostpid.yaml` in a **dedicated lab directory**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: bad-hostpid
spec:
  hostPID: true
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

We intentionally satisfy every other Restricted requirement so the tested difference is `hostPID: true`. Run dry-run:

```bash
set -euo pipefail
if kubectl apply --dry-run=server \
     --namespace boundary-lab \
     -f bad-hostpid.yaml > psa-deny-result.txt 2>&1; then
  printf '%s\n' 'FAIL: unsafe Pod was accepted by admission' >&2
  exit 1
elif grep -q 'violates PodSecurity' psa-deny-result.txt && \
     grep -Eq 'host namespaces|hostPID' psa-deny-result.txt; then
  printf '%s\n' 'PASS: admission rejected hostPID as expected'
else
  printf '%s\n' 'INCONCLUSIVE: failure was not clearly a hostPID policy rejection' >&2
  cat psa-deny-result.txt >&2
  exit 1
fi
```

**Expected outcome:** the API server rejects the Pod for violating Pod Security `restricted` on host namespaces. If it fails due to API disconnect, missing RBAC, another webhook, quotas, or invalid YAML/JSON, **do not** report “Pod Security proven.”

### 11.3 Manifest That Must Be Accepted by the Same Admission

Save `safe-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safe-pod
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

```bash
kubectl apply --dry-run=server \
  --namespace boundary-lab -f safe-pod.yaml
```

**Expected outcome:** the API server returns the dry-run resource unless another cluster policy blocks it. No real Pod is created, so image pull, scheduling, filesystem, and runtime sandboxing remain untested. If an organizational image/registry policy rejects this valid Pod, record that reason separately and mark the positive test `INCONCLUSIVE`—never disable production policy just for the exercise.

### 11.4 Record Evidence and Clean Up

- Record the `enforce=restricted` label, both manifests, timestamp, positive/negative results, cluster version, and exact error type.
- Ask operators whether PSA exempts any identities or namespaces; cluster-wide exemptions may not be readable with tenant permissions.
- Never confuse `warn=restricted` with `enforce=restricted`.

Strictly when **you created the namespace and no other resources exist in it**:

```bash
kubectl delete namespace boundary-lab
```

If continuing to Lab C, **keep the namespace** and delete it after Lab C. Never delete a shared namespace.

## 12. Lab C — Scoping ServiceAccount Permissions and Verifying Boundaries

Objective: prove **customer** responsibility for Kubernetes RBAC regardless of who operates the control plane. Use the `boundary-lab` namespace from Lab B, one ServiceAccount, and a Pod-read-only Role.

### 12.1 Least-Privilege Configuration

Save `rbac-lab.yaml` using the ServiceAccount/Role/RoleBinding example from Section 4 and apply strictly in the lab namespace:

```bash
kubectl apply --namespace boundary-lab -f rbac-lab.yaml
kubectl get serviceaccount report-reader -n boundary-lab
kubectl get role pod-metadata-reader -n boundary-lab
kubectl get rolebinding report-reader-to-pod-metadata -n boundary-lab
```

`rbac-lab.yaml` must contain **all three objects** shown in Section 4. The Role excludes Secrets, Deployment edits, and ClusterRoleBindings, yet Kubernetes RBAC is **additive**: other RoleBindings/ClusterRoleBindings can still grant extra permissions to the same identity or groups.

### 12.2 Test Theoretical Permissions with `kubectl auth can-i`

If your account is permitted to **impersonate** ServiceAccounts in the test namespace, run:

```bash
SA="system:serviceaccount:boundary-lab:report-reader"

kubectl auth can-i get pods \
  --namespace boundary-lab --as="$SA"
kubectl auth can-i list pods \
  --namespace boundary-lab --as="$SA"
kubectl auth can-i get secrets \
  --namespace boundary-lab --as="$SA"
kubectl auth can-i create clusterrolebindings \
  --as="$SA"
```

**Expected in a clean lab cluster:** the first two return `yes`; the last two return `no`. However:

- `impersonate` is a separate security privilege. If the API returns `Forbidden: cannot impersonate`, that is **insufficient permission to run the lab check**, not proof the SA cannot read Secrets.
- `can-i` results depend on **all active bindings**; a cluster-wide binding could grant more than the lab Role intends. Investigate rather than editing RBAC outside the namespace.
- `automountServiceAccountToken: false` means a Pod using this SA receives no token automatically; `can-i --as` queries the authorizer about the identity, **not whether the Pod holds a token to call the API**.
- Never grant cluster-wide `impersonate` just to complete a lab; ask an authorized operator to run the check or mark `INCONCLUSIVE`.

### 12.3 Clean Up Resources

After saving evidence:

```bash
# Operate strictly on resources created by the lab.
kubectl delete -n boundary-lab -f rbac-lab.yaml
# Only if you created the lab namespace and no other users' resources remain:
kubectl delete namespace boundary-lab
```

**Lesson:** the provider runs the API/RBAC engine, yet the **deploying team is responsible for designing and verifying effective bindings**. One least-privilege manifest is insufficient if other bindings widen access or the workload carries an overly broad cloud credential.

## 13. Supply Chain: The Provider Does Not Vet Images for the App Owner

A managed cluster can pull images from public or private registries, yet that does not prove an image is trustworthy:

| Control | Organization Responsibility | Verification Evidence |
| --- | --- | --- |
| Base image | Select approved source/version | OCI digest, source registry, review timestamp |
| Dependencies/CVEs | Scan, triage, and remediate vulnerabilities | Scanner report tied to image digest, policy version |
| SBOM | Generate/inspect components | SPDX/CycloneDX SBOM tied to subject digest |
| Provenance | Verify builder, source revision, workflow | in-toto/SLSA attestation and signer/trust root |
| Registry | Push/pull ACLs, quarantine → release | Registry ACLs, immutability, promotion audit |
| Image admission | Block out-of-allowlist/wrong-signer/wrong-digest images | Positive and negative admission decisions in staging |
| Runtime | Least privilege, seccomp, networking, secrets | Pod spec + audit/policies + runtime alerts |

Deploying `app:latest` means the tag can move and new Pods may pull an unvetted digest. Use `registry.example.com/release/app@sha256:<approved-digest>`, verified against the registry and concrete evidence.

**Clear division:** cloud registries/managed CI may provide scanners, signing, or storage, yet **image acceptance policies, signing trust roots, and admission gates remain the organization's responsibility**.

## 14. Logging, Runtime Detection, and Post-Deployment Operations

Cloud providers collect foundational signals, yet customers decide **what to enable, where to read, how long to retain, and who responds**:

| Signal | Potential Source | Control Questions |
| --- | --- | --- |
| Kubernetes API audit | Managed control-plane logs | Who created/edited Pods, RoleBindings, Secrets, policies? Shipped to a secure sink? |
| Cloud account activity | Cloud audit/activity logs | Who edited IAM, security groups, endpoints, or cluster settings? |
| Container stdout/stderr | Node collectors / managed logging | Are payloads/secrets logged? Retention and redaction? |
| Network flows | CNI, VPC/VNet, egress proxies | Are anomalous flows alerted with allow/deny verdicts? |
| Runtime signals | Agents/sandboxes/managed runtime security | Anomalous processes, host socket access, syscalls/privileges? |
| Storage/key activity | CSI/cloud audit/KMS logs | Who attached volumes/snapshots, decrypted keys, or changed retention? |

Sending only `kubectl get events` to a SIEM **does not** replace Kubernetes API audit trails. A Pod can look healthy while its ServiceAccount lists Secrets; alerting only on CPU or Pod restarts misses the intrusion.

### Designing Response Without Direct Node Access

In deeply managed node modes, app teams may lack SSH access, custom eBPF agents, or kernel log access. That **does not mean runtime security is unnecessary**. You must:

1. Inventory alternative signal sources (managed logs, CNI flows, admission, cloud detection).
2. Record observability gaps in the risk register.
3. Establish a support-case workflow with the provider including forensic evidence handoff SLAs.
4. Bound blast radius via least privilege, network isolation, protected secrets, and pre-runtime policies.

## 15. Incident Scenario: Compromised Pod Abusing Cloud Permissions

Suppose an HTTP-handling Pod is exploited, holds permission to read Kubernetes Secrets, and shares a cloud role across multiple workloads. The attacker opens anomalous outbound connections and reads object storage outside the app's scope.

### Assigning Response Duties

| Phase / Action | Primary Lead | Collaborators |
| --- | --- | --- |
| Detect anomalous egress, runtime alerts | SOC/platform or app team | Network/cloud logging |
| Verify Pod UID, image digest, node, ServiceAccount, RoleBindings | Platform/security | Application owner |
| Isolate networking, pause rollouts, contain credentials | Platform/incident commander | App owner, cloud IAM |
| Revoke/rotate tokens, fix overly broad IAM and Kubernetes RBAC | Cloud IAM/platform | Data and app owners |
| Investigate anomalous control plane/node/managed service | Provider via support case if within their managed scope | Incident commander supplies timestamps & IDs |
| Patch flaw, rebuild/scan/resign image, deploy safely | Application team | Security review, platform |
| Recover data/verify backups, notify per requirements | Data owner/IR/legal | Provider if storage is involved |
| Postmortem & anti-regression tests | Service owner + platform + security | Provider when infra contributed |

### Step-by-Step Runbook

1. **Record evidence:** Pod UID/namespace/node, image digest, ServiceAccount, cloud role, audit timestamps, flow logs, cluster version, and admission decisions. Never paste raw tokens/secrets into tickets.
2. **Contain cleanly:** use CNI/network policies, egress gateways, IAM credential revocation, and replacement workloads per scope; avoid wiping logs/evidence prematurely.
3. **Locate the boundary:** did the breach stem from the app image, Kubernetes RBAC, cloud IAM, CNI/CSI, or the managed control plane? Multiple gaps often coexist.
4. **Engage provider support accurately:** provide authorized cloud account/cluster IDs, region, UTC timestamps, API request IDs, and evidence; never send passwords or private keys.
5. **Remediate:** fix code, reduce privileges, rotate keys, tighten image/Pod/network policies, check data copies, and verify node health.
6. **Verify recovery:** re-run positive/negative network tests, RBAC `can-i`, PSA admission tests, and image signature/provenance gates.
7. **Post-incident follow-up:** assign owners, deadlines, exceptions, and monitoring plans for every gap; a provider ticket never replaces an internal postmortem.

**Remember:** opening a provider support ticket alone will not remediate a token leaked by customer code. Conversely, rebuilding an app image alone will not fix a flaw in the managed control plane while the provider investigates; coordinate at the right boundary.

## 16. Sample RACI Responsibility Handoff Matrix

RACI uses **R** (Responsible), **A** (Accountable), **C** (Consulted), and **I** (Informed). This table is an **internal template** to tailor to your managed-service contract and organizational structure. Never assign internal “A” to the provider for customer-managed configurations.

| Activity | Provider | Platform/SRE | App/Data Owner | Security/Compliance |
| --- | --- | --- | --- | --- |
| Operate infrastructure/control plane per service | R (managed portion) | A (manages relationship/SLA & verification) | I | C |
| Secure API endpoints and cluster RBAC | C (features) | A/R | C | C |
| Upgrade node pools in standard VM mode | C/R per service | A/R per config | C | I |
| PSA/NetworkPolicy/image admission policies | C (platform) | A/R | C/R (requirements) | C |
| Fix CVEs in application images | I | C | A/R | C |
| Secret lifecycle and workload cloud IAM | C (KMS/IAM service) | R (platform integration) | A/R (permissions & needs) | C |
| Application data backup/restore | R (backend per service) | C/R (infrastructure) | A/R | C |
| Investigate compromised Pod incident | C/R if provider layer affected | R | A/R | R/C |
| Audits and compliance verification | C | R (technical collection) | R (app evidence) | A |

When signing a real RACI, add **team/person names, SLAs, escalation paths, support contract numbers, evidence repositories, and review dates**. Cells with shared `R` must spell out non-overlapping tasks and handoff points—never use “shared” to mask missing ownership.

## 17. Managed Kubernetes Security Checklist

### Control Plane, Identity, and Governance

- [ ] Confirmed provider, cluster/node mode, and applicable shared responsibility documentation.
- [ ] Assigned owners for cloud accounts, clusters, node pools, namespaces, workloads, secrets, backups, and IR.
- [ ] Evaluated public/private API endpoints; controlled admin access sources, IdP/MFA, and break-glass accounts.
- [ ] Independently reviewed cloud IAM and Kubernetes RBAC; restricted `cluster-admin`, `impersonate`, `secrets get/list`, and privileged Pod creation.
- [ ] Dedicated ServiceAccounts per workload; automatic token mounting disabled when unneeded; workload cloud roles tightly scoped.
- [ ] Enabled and verified retrieval of control-plane API audits, cloud activity logs, and admission decisions per service.
- [ ] Cluster/API versions within support; upgrade schedule and addon/app compatibility have clear owners.

### Nodes, Workloads, and Supply Chain

- [ ] Defined who patches node OS/runtime/CNI/CSI; node replacement and drift detection match management mode.
- [ ] PSA `enforce=baseline/restricted` or equivalent policy applied to appropriate namespaces; exceptions are time-bound and audited.
- [ ] Pods run non-root, drop excess capabilities, use appropriate seccomp, and restrict `hostNetwork`/`hostPID`/`hostIPC`, `privileged`, and `hostPath`.
- [ ] Images scanned with SBOMs, carrying provenance/signatures per policy, deployed by digest, and verified at admission.
- [ ] Registries, CI/CD, workload identities, and build tokens lack overly broad cross-cutting permissions.
- [ ] Runtime monitoring coverage mapped clearly; alternative telemetry in place when host agents are unavailable.

### Network, Secrets, Storage, and Resilience

- [ ] Ingress/egress segmentation active; CNI NetworkPolicies genuinely tested with **ALLOW and DENY**.
- [ ] Cloud firewalls/LBs/Service exposure appropriate; no unapproved public NodePorts or host networking.
- [ ] DNS/metadata services, egress gateways, IPv6/NAT, and node↔Pod flows verified per plugin.
- [ ] Secrets in API/etcd, KMS, and PVC/storage encrypted appropriately; key permissions, rotation, and audits complete.
- [ ] Secrets never logged or embedded in images/`ARG`/`ENV` or traces; redaction, retention, and leak checks active.
- [ ] PV reclaim policies, CSI snapshots, backups, and restore tests have owners and evidence.
- [ ] Runbooks ready for account compromise, cloud IAM abuse, node CVEs, and managed-service outages; provider escalation paths tested.

## 18. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| “On EKS/GKE/AKS, the provider patches every CVE.” | The provider patches managed layers; images, apps, and customer-mode nodes/addons remain your responsibility. |
| “The provider manages the API server, so RBAC is safe by default.” | The provider runs the engine; customers must design and review bindings. |
| “A Namespace is a VM-like security boundary.” | Namespaces group/scope logically; they do not isolate the kernel or cloud IAM absolutely. |
| “Setting `warn=restricted` blocks privileged Pods.” | `warn` only warns; `enforce` and admission/exemption testing are needed. |
| “A narrow Role on a ServiceAccount guarantees those are the workload's only rights.” | RBAC is additive, and separate cloud identities, mounted tokens, and other bindings all count. |
| “Kubernetes Secrets use base64, so YAML is safe to store.” | Base64 is not encryption; use encryption/ACLs/rotation and never commit plaintext. |
| “Applying NetworkPolicy YAML means the CNI blocks traffic.” | Verify CNI enforcement and test real traffic. |
| “A Pod using a signed image cannot be exploited.” | Signatures bind origin/digest; they do not make code bug-free or runtime flags safe. |
| “GKE Autopilot/Fargate has no nodes to secure.” | The provider handles more node tasks; customers still own apps, IAM, networking, data, and telemetry. |
| “Deleting a Pod deletes customer data.” | PVCs/PVs, snapshots, backups, logs, and registries have separate lifecycles. |
| “If an app fails, the cloud provider must fix everything.” | Distinguish application, cluster config, CNI/CSI, cloud IAM, and managed infrastructure. |
| “`kubectl get events` is enough for RBAC investigations.” | Kubernetes API audits and cloud IAM audits are needed; Events are no substitute. |

## 19. Self-Check Questions

1. Which parts of the control plane does a managed Kubernetes provider usually own, and what must the customer still secure?
2. Moving from standard VM nodes to a more deeply managed node mode, which responsibilities do **not** disappear?
3. How do Cloud IAM, Kubernetes authentication, Kubernetes RBAC, and ServiceAccounts differ?
4. Why can a user with `create pods` pose major risk even without direct `get secrets` permissions?
5. Why is a namespace insufficient as a tenant boundary if Pods are allowed `privileged` or host socket mounts?
6. How do PSA `enforce`, `warn`, and `audit` differ, and why are both positive and negative tests required?
7. Why does `automountServiceAccountToken: false` reduce risk yet break apps that legitimately call the API?
8. Does a Role allowing only `get/list pods` prove a ServiceAccount cannot read Secrets? What else must be checked?
9. If a NetworkPolicy fails to block traffic, how do responsibilities divide among the cloud provider, platform, and app owner?
10. Why does encrypting Kubernetes Secrets in etcd not mean PVCs or logs are also encrypted?
11. Which logs are needed to investigate an unauthorized newly created `ClusterRoleBinding`?
12. When a container image has a CVE, who owns remediation in a managed model?
13. In the PSA lab, can an RBAC `Forbidden` error be marked PASS for the `hostPID` check? Why?
14. When a Pod's cloud workload identity is compromised, how do you divide internal actions vs. provider support?
15. Which extra fields should be added to a RACI matrix so “shared” responsibilities never go unowned?

## References and Scope of Applicability

- [Kubernetes — Security overview](https://kubernetes.io/docs/concepts/security/overview/): Kubernetes security layers and cluster/workload boundaries.
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Roles, ClusterRoles, and additive authorization.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): workload identities and token handling.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): `Baseline`, `Restricted`, and Pod requirements.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce`, `warn`, `audit`, and namespace setup.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): L3/L4 policy, limits, and enforcement.
- [Kubernetes — Secrets good practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): protecting Secrets.
- [Amazon EKS — Security](https://docs.aws.amazon.com/eks/latest/userguide/security.html): EKS security features and guidance.
- [Google Cloud — GKE shared responsibility](https://cloud.google.com/kubernetes-engine/docs/concepts/shared-responsibility): GKE responsibility boundaries by mode.
- [Microsoft Learn — AKS security concepts](https://learn.microsoft.com/en-us/azure/aks/concepts-security): AKS security concepts and integrations.

Examples illustrate **engineering principles and verification workflows**, not a substitute for SLA contracts, security terms, current service features, or corporate policies. Before designing production, verify your **cluster version, node mode, region, IAM/CNI/CSI, policies, and current official docs**. Lab commands are provided for authorized environments and were not executed against a specific live cluster.

**Takeaway:** Managed Kubernetes reduces infrastructure toil, **without eliminating customer security responsibilities**. Providers run what they commit to; platform teams govern cluster settings, identities, networking, node modes, auditing, and admission; app teams govern images, Pods, ServiceAccounts, data, and secrets. Build an owned RACI matrix, test controls with real evidence, and rehearse coordinated incident runbooks ahead of time—that is how “shared responsibility” becomes verifiable security.
