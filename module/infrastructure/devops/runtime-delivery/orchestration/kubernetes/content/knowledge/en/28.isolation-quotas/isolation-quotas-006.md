# Combining RBAC, NetworkPolicy, and Storage Controls for Multiple Teams

## 1. The Problem: Two Teams Sharing a Cluster Without Sharing Every Privilege

An organization has two development teams:

- **Team A – orders:** operates order-processing APIs, needs to read Pods/Deployments and reach specific approved shared services.
- **Team B – billing:** operates payment APIs, holds sensitive data and dedicated PVCs. Team A must not read Team B's Kubernetes Secrets, modify Team B's workloads, or freely connect to Team B's private HTTP backends.

Both teams share **one Kubernetes cluster** to control costs. Simply creating two differently named namespaces **is not enough**. Team A's ServiceAccount might be bound to an overly broad ClusterRoleBinding; a Pod in A can connect to a Pod in B if the CNI permits it; and a PVC in B can still suffer from an inappropriate StorageClass, uncontrolled costs, or lingering data after workload deletion.

Operating safely requires coordinating at least three axes:

1. **RBAC and identity:** which team may invoke which Kubernetes API verbs on which objects, in which namespaces?
2. **NetworkPolicy:** which team's Pods may open connections to which target Pods/services, on which ports and traffic directions?
3. **Storage controls:** how many PVCs and how much capacity may a team request, which StorageClasses may they use, who can access the data, and how long does that data persist?

These must be backed by **Namespace ownership**, ResourceQuota/LimitRange, Pod Security Admission, Secrets management, encryption, auditing, and change workflows. This is the topic **“Combining RBAC, NetworkPolicy, and Storage Controls for Multiple Teams”** in the **Isolation and Quotas** chapter of **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. The module covers Kubernetes from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; and practices deploying, updating, monitoring, and troubleshooting workloads following **desired state** and **safe operations**.

### Learning Objectives

After this lesson, you will be able to:

- Build a multi-team tenancy model around Namespaces, ServiceAccounts, groups, and platform-team responsibilities.
- Write narrow Roles/RoleBindings so Team A cannot affect B's resources; understand exceptions involving ClusterRoleBindings, group bindings, and Pod-creation permissions.
- Design **ingress and egress** NetworkPolicies from an approved connection list, verify CNI enforcement, and distinguish policy labels from authenticated identity.
- Apply ResourceQuotas across CPU/memory/Pods/PVCs/storage requests; use LimitRanges and StorageClasses where appropriate.
- Explain why **PVC storage request quota does not cap actual filesystem bytes written** and why PV/PVC/StorageClass have distinct lifecycles.
- Spot cross-namespace access risks, workload ServiceAccount selection, Secret mounts, PV/VolumeSnapshot permissions, and broad-privilege escalation paths.
- Practice a two-namespace lab: API **200/403**, HTTP **allow/deny**, and PVC **dry-run allowed/denied** without provisioning real volumes.
- Design safe rollouts, audits, capacity planning, and cleanup on shared clusters.

## 2. Boundary Map: A Namespace Is Not an Absolute Security Wall

### 2.1. Coordination Model

```mermaid
flowchart TB
    O["Platform team: policy, CNI, CSI, identity, audit"] --> A["Namespace team-a"]
    O --> B["Namespace team-b"]
    SA["SA team-a/api-observer"] --> RB["RoleBinding team-a"]
    RB --> RA["get/list/watch Pods team-a"]
    SA -.->|"no permission granted"| SB["Secrets / Pods / PVCs team-b API"]
    PA["Pod team-a"] -->|"attempts TCP access"| PB["Private web team-b"]
    NP["NetworkPolicy team-b"] -->|"allows only selected sources"| PB
    QA["ResourceQuota team-a"] --> PVC_A["PVC requests/storage quota A"]
    QB["ResourceQuota team-b"] --> PVC_B["PVC requests/storage quota B"]
    PVC_A --> CSI["StorageClass/CSI/PV: shared infrastructure"]
    PVC_B --> CSI
```

This diagram summarizes **three independent decision layers**. API permissions from RBAC do not govern HTTP connections; NetworkPolicy does not check permission to read a Secret object; quotas do not ensure files inside a PVC are encrypted or protected against leaked credentials.

### 2.2. “Who Protects What?” Table

| Mechanism | Scope/Target | Helps Prevent | Does Not Automatically Prevent |
| --- | --- | --- | --- |
| **Namespace** | Namespaced resource scope | Organizes ownership, RBAC, quotas, policies | Kernel/node flaws, cluster-scoped permissions, default traffic |
| **RBAC** | Kubernetes API by subject/verb/resource/scope | A running `list secrets` in B, A patching B's deployments when unauthorized | Pod A → Pod B HTTP traffic, filesystem reads of mounted Secrets |
| **NetworkPolicy** | Pod ingress/egress connections enforced by CNI | L3/L4 flows outside the allowlist | TLS/mTLS, application auth, Kubernetes API RBAC |
| **ResourceQuota** | Total requested resources/counts in a namespace | Creating excessive Pods/PVCs, over-requesting `requests.storage` | Actual filesystem bytes used, data leakage |
| **LimitRange** | Per-object/container/PVC bounds and defaults | Pods/PVCs lacking proper requests or exceeding min/max | Total namespace cost, data read permissions |
| **StorageClass/CSI/PV/PVC** | Volume provisioning and mounting | Defines driver, binding, resize, storage policies | Restricting which class a tenant picks without additional admission |
| **Pod Security Admission** | Pod spec at admission | Unwanted privileged/host-access configurations | RBAC, NetworkPolicy, PVC encryption |
| **Encryption, backup, KMS** | Data lifecycle | Data exposure from lost disks/snapshots or backups | Abuse by an API user with legitimate permissions |

A namespace is a helpful administrative boundary yet **not isolation equivalent to a dedicated cluster** for every threat model. Teams still share the control plane, cluster-scoped resources, nodes, CNI/CSI, DNS, and capacity. For mutually untrusted customers/tenants at high risk, you may need dedicated node pools, supported sandboxing/user namespaces, or **dedicated clusters**.

### 2.3. Boundaries Between API, Data Plane, and Data at Rest

Suppose Service A lacks RBAC `get pods` in B yet reaches `http://private-web.team-b.svc`:

- **RBAC can still be working properly**: it governs the Kubernetes API, not direct HTTP traffic.
- **NetworkPolicy may not be configured or enforced**: Kubernetes Pod networking normally allows communication across the dataplane unless blocked by policy.
- **Application B still needs auth**: a TCP allow rule does not authenticate users or apps at the HTTP layer.

Conversely: NetworkPolicy blocks A → B, yet Developer A holds `list secrets` in B via a ClusterRoleBinding. That can still leak credentials over the **Kubernetes API** if API routes/egress are open. **None of the three layers can replace the others.**

## 3. Designing Ownership and Threat Models for Multiple Teams

### 3.1. Separating Users, Workloads, and Platform Administrators

Distinguish three principal types:

1. **Users/groups via SSO/OIDC:** e.g., groups `team-a-developers`, `team-b-developers`. Kubernetes has no standard `User` API object analogous to ServiceAccount; usernames and groups come from the authenticator.
2. **Workload identities:** ServiceAccounts `team-a-lab/api-observer`, `team-b-lab/web`. A workload needs API permissions only if it actually calls the API; Pods not calling the API should set `automountServiceAccountToken: false`.
3. **Platform controllers/operators:** may hold cluster-scoped rights for CNI/CSI, namespace provisioning, quota policies, and backups. Review those rights separately and never grant them by default to developer namespaces.

When granting permissions to a group, verify the **exact group name received by `kube-apiserver`**; names in GitOps or kubeconfigs are merely descriptive unless they match the live identity.

### 3.2. Suggested Role Hierarchy

| Principal | Desired Permissions | Should Not Be Granted by Default |
| --- | --- | --- |
| Developer A | Read Pods/Deployments and deploy in namespace A per change process | B's `secrets`, B's `pods/exec`, ClusterRoleBindings |
| Workload A observer | `get/list/watch pods` inside A | List Secrets, create/edit workloads, edit RBAC, cluster-wide rights |
| Developer B | Manage B's workloads within approved bounds | Editing NetworkPolicy/Namespace labels without governance rights |
| Workload B web | No Kubernetes API access needed | ServiceAccount token mount and RBAC read secrets |
| Platform admin | Administer namespaces, CNI/CSI, quotas, org RBAC | Uncontrolled shared accounts/tokens, unaudited actions |
| Security auditor | Read needed metadata/audits within scope | Direct access to all Secret payloads just to inventory |

**Watch out for `create/patch pods` and `update deployments`:** a user can spawn a process using an existing ServiceAccount, mount existing Secrets in the same namespace, or run arbitrary code inside the workload. Therefore, simply withholding `get secrets` does not protect secrets from someone with full workload-creation rights in that namespace. If teams do not trust each other, **do not share a namespace** and try to isolate them solely with RoleBindings.

### 3.3. Permission to Alter Labels Is Policy-Impacting Permission

NetworkPolicy selects Pods and namespaces via labels. A team allowed to create/edit Pods could add `access: approved` to qualify as an allowed peer unless blocked by admission governance. Likewise, permission to update Namespace labels can alter Pod Security Admission or `namespaceSelector` matching.

Therefore:

- Restrict who can create/modify Pods, Deployments, Namespaces, and policy-trusted labels.
- Use admission policies to govern reserved labels, `serviceAccountName`, and StorageClass where appropriate.
- Use TLS/mTLS and application authorization when stronger **peer identity** verification than Pod labels is required.
- Protect RoleBinding creation and `bind`/`escalate` verbs to prevent self-escalation.

### 3.4. Short Threat-Model Checklist

Before onboarding a new team, answer:

```text
Team/namespace owner:
Data classification:
Pods & ServiceAccounts:
Required Kubernetes API verbs:
Required inbound callers and ports:
Required outbound destinations:
Storage classes and PVC sizes:
Secret source / rotation / backup:
Quota limits and growth forecast:
Isolation threats (peer tenants / compromised Pod / insiders):
Exception owner and expiration:
Audit + rollback responsibilities:
```

Do not pick quotas, storage classes, or network allowlists from a “generic template” without knowing valid traffic flows, RPO/RTO, backup volume, and how data is stored.

## 4. Per-Team RBAC: Granting Exact Verbs and Namespaces

### 4.1. Role and RoleBinding in Namespace A

Example where ServiceAccount A may observe only A's Pods:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-observer
  namespace: team-a-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: team-a-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-binding
  namespace: team-a-lab
subjects:
  - kind: ServiceAccount
    name: api-observer
    namespace: team-a-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
```

This role **does not grant `list pods` in B, `get/list secrets`, or `get/list persistentvolumeclaims`**. The ServiceAccount defaults `automountServiceAccountToken: false`; **the lab's probe Pod intentionally overrides this to `true`** to test the API. Other Pods in A needing no API access do not mount tokens automatically.

When a valid token is authenticated by `kube-apiserver`, this workload identity normally receives username `system:serviceaccount:team-a-lab:api-observer`. `subjects` in a RoleBinding match ServiceAccounts by **kind, name, and namespace**, not by Pod name or developer team name. Group memberships like `system:serviceaccounts:team-a-lab` can also inherit permissions from other bindings, so inspect group bindings as well if API access appears broader than expected.

### 4.2. Distinguishing Role/ClusterRole and Binding Scope

| Object | Object Scope | Role |
| --- | --- | --- |
| `Role` | Namespaced | Defines rules for resources inside one namespace |
| `RoleBinding` | Namespaced | Grants a Role or ClusterRole to subjects **within the binding's namespace** for namespaced resources |
| `ClusterRole` | Cluster-scoped | Defines reusable rules or permissions for cluster-scoped resources |
| `ClusterRoleBinding` | Cluster-scoped | Grants ClusterRole rules across the applicable cluster scope |

A **RoleBinding in B** can reference a ClusterRole with a ServiceAccount from A as its subject to grant an audited exception allowing workload A to read Pods in B. That is an **intentional, auditable change**. Without such a grant, rights in A do not spill into B.

Avoid ClusterRoleBindings pointing a Secret-reading or wildcard role at `system:authenticated` or `system:serviceaccounts`; doing so can expose broad privileges to many workloads/tenants at once.

### 4.3. `pods` Differs from `pods/log`, `pods/exec`, and `secrets`

| Need | Typical RBAC Resource/Verb | Sensitivity |
| --- | --- | --- |
| List Pods | Core `pods` – `list` | Metadata/topology |
| View one Pod | Core `pods` – `get` | Pod spec/status |
| View logs | Core `pods/log` – `get` | Logs may contain credentials |
| Exec into container | Core `pods/exec` – usually `create` | Code execution inside workload |
| Read Secret | Core `secrets` – `get/list` | Can leak credentials |
| View PVC | Core `persistentvolumeclaims` – `get/list` | Storage metadata/snapshot links |
| Edit Deployment | `apps/deployments` – `patch/update` | Alters code/volumes/serviceAccount |
| Create RoleBinding | RBAC `rolebindings` plus privilege escalation checks | Can elevate privileges if poorly controlled |

An HTTP GET on the Pods collection maps to `list` in RBAC, not `get`; subresources carry separate permissions. **Never use wildcards `resources: ["*"]` or `verbs: ["*"]` to fix a specific 403 error.**

### 4.4. RBAC Is Allow-Only and Additive

A subject can accumulate permissions from RoleBinding A, ClusterRoleBinding C, and group memberships simultaneously. **Standard RBAC has no deny rules that override allows**; adding a narrow Role never revokes an existing broad grant.

To determine effective permissions, audit **all RoleBindings and ClusterRoleBindings** matching the subject or its groups, or test using the workload's real credentials. `kubectl auth can-i` by default checks **your current kubeconfig identity**, not a Pod's ServiceAccount. Use `--as` only when authorized to impersonate; never grant yourself impersonation just to debug.

### 4.5. API Authorization Does Not Restrict the Data Plane

If ServiceAccount A is denied `list pods` in B while Pod A can still reach Pod B over HTTP, there is **no contradiction**: API RBAC and NetworkPolicy guard two separate paths.

Similarly, Pod B can mount a Secret and read its file even when ServiceAccount B lacks `get secrets` via the API. Reading a mounted file is a Linux filesystem check, not a Kubernetes RBAC query on every `open()`. Coordinate Secret mounts, admission controls, and workload creation rights.

## 5. Cross-Team NetworkPolicy: Ingress, Egress, and Selectors

### 5.1. Default Pod Networking Is Not a Tenant Firewall

In the standard Kubernetes model, Pods can send packets to other Pods/Services whenever the network path permits. **NetworkPolicy** specifies allowed flows for selected Pods. When NetworkPolicies are declared:

- Creating an object in the Kubernetes API **does not prove the CNI enforces it**.
- Ingress and egress policies are evaluated **independently**.
- Allow rules from multiple NetworkPolicies are **unioned**; there are no firewall-style deny rules with priority order.
- Peer selectors match **Pods/namespaces by labels**, not HTTP users or ServiceAccount RBAC.
- Packet handling for `hostNetwork`, node traffic, Service NAT, and eBPF/`ipBlock` varies by CNI.

### 5.2. Default-Deny Ingress in Namespace B

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: team-b-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

`podSelector: {}` selects **all Pods in namespace B**. When enforced by the CNI, these Pods become **ingress-isolated**: incoming traffic requires a matching allow rule. **This policy does not isolate egress**, so Pods in B can still initiate outbound connections unless an egress policy or other network control restricts them.

### 5.3. Opening Only the Approved Internal Pod Flow

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-approved-b-to-web
  namespace: team-b-lab
spec:
  podSelector:
    matchLabels:
      app: private-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: b-approved
      ports:
        - protocol: TCP
          port: 8080
```

Here:

- Destination is Pod `app: private-web` **in B** on TCP 8080.
- Source must be a Pod with `access: b-approved` **in the same namespace B** as the policy, because the peer specifies only `podSelector`.
- Pods in Team A do not match this allow rule, even if they carry the identical label `access: b-approved`.
- Service B may expose `port: 80` forwarding to `targetPort: 8080`; the NetworkPolicy rule here targets the **destination Pod's port**.
- If another NetworkPolicy already allows A → B, rules are additive and A can still connect. Always audit **every policy selecting Pod B**.

### 5.4. `namespaceSelector` and `podSelector`: AND/OR Is Easy to Get Wrong

Example allowing Pod `app: reporting` in a namespace labeled `tenant: analytics`:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            tenant: analytics
        podSelector:
          matchLabels:
            app: reporting
    ports:
      - protocol: TCP
        port: 8080
```

This is **a single peer** combining `namespaceSelector` **AND** `podSelector`. Writing them as **two separate list items** under `from` joins them with **OR**, allowing:

- every Pod in the analytics namespace; **or**
- any Pod labeled `reporting` in the policy's own namespace.

That indentation/list mistake can accidentally open cross-team access. Check YAML carefully and run traffic tests instead of guessing from label names.

### 5.5. Egress Must Be Designed Separately

A default-deny egress policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-egress
  namespace: team-a-lab
spec:
  podSelector: {}
  policyTypes:
    - Egress
```

**This is a cautionary example; do not apply it in the lab below.** When enabled, it can block DNS, the Kubernetes API, databases, object storage, telemetry, NTP, or needed outbound HTTP. Controlling Team A's egress properly requires inventorying dependencies, allowing exact DNS topology (CoreDNS or NodeLocal DNSCache), API endpoints/ports, and required services before enforcing.

Do not treat `0.0.0.0/0` as a data-exfiltration egress allowlist. Standard Kubernetes NetworkPolicy does not offer hostname/FQDN rules or JWT validation; domain/L7/mTLS requirements need suitable CNIs, gateways, proxies, or application controls.

### 5.6. NetworkPolicy Does Not Replace TLS or Label Governance

Pod B allowing TCP/8080 must still authenticate users/peers at the **application layer** where required. Labels are **mutable metadata for anyone permitted to create/edit Pods**; pair with RBAC, admission label policies, and mTLS/workload identity for strong authentication in multi-tenant threat models.

A CNI policy may also handle certain host/node paths differently than expected. **Test from a real Pod**, not just `kubectl port-forward` from an admin workstation (`port-forward` tunnels through the API server/kubelet and does not represent Pod-to-Pod traffic).

## 6. Multi-Team Storage: PVCs, PVs, StorageClasses, and Data Access Control

### 6.1. Three Resources With Distinct Lifecycles

```mermaid
flowchart LR
    P["Pod namespace B"] -->|"claimName in same namespace"| C["PVC namespace B"]
    C -->|"binding/provisioning"| V["PV cluster-scoped"]
    SC["StorageClass cluster-scoped"] -->|"provisioner/parameters"| V
    V --> CSI["CSI driver / backend disk"]
    C --> Q["ResourceQuota of namespace B"]
    V --> RET["Reclaim policy: Delete / Retain"]
```

| Resource | Scope | Purpose |
| --- | --- | --- |
| **PersistentVolumeClaim (PVC)** | Namespaced | Requests capacity, access mode, StorageClass, and volume mode; Pods reference claims in the same namespace |
| **PersistentVolume (PV)** | Cluster-scoped | Represents an allocated/bound storage volume backed by storage infrastructure; carries reclaim policy |
| **StorageClass** | Cluster-scoped | Defines provisioner/parameters, `reclaimPolicy`, `volumeBindingMode`, `allowVolumeExpansion` |
| **CSIDriver/CSINode** | Cluster-scoped | Storage driver integration and volume/node capabilities |
| **VolumeSnapshot/VolumeSnapshotClass** | Depends on snapshot CRDs and scope | Snapshots can hold data copies needing protection/retention |

**A Pod in namespace A cannot directly reference a PVC in B via `claimName` as a cross-namespace field in a standard Pod spec.** Yet **PVs are cluster-scoped** and storage backends can be misconfigured or shared; separating namespaces/PVCs does not automatically isolate data at the storage driver, access-control, or snapshot layer.

### 6.2. StorageClass Is Not a Built-In Per-PVC RBAC Permission

Example:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: records
  namespace: team-b-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: approved-csi-class
  resources:
    requests:
      storage: 64Mi
```

This manifest is **illustrative**; `approved-csi-class` is a placeholder name. In real clusters, select only StorageClasses approved by the platform team. RBAC granting `create persistentvolumeclaims` **does not by default filter `spec.storageClassName` values**. Restricting Team B to an approved subset of classes typically requires ValidatingAdmissionPolicy/CEL, webhooks/policy engines, or platform provisioning controls.

**Never use unapproved StorageClasses** carrying unbudgeted performance, cost, or reclaim behavior. A StorageClass may set `volumeBindingMode: WaitForFirstConsumer`, keeping a PVC Pending until a consumer Pod schedules to resolve topology; that is not an admission error.

### 6.3. Access Modes Do Not Replace Filesystem Permissions or Encryption

Access modes such as `ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany`, and `ReadWriteOncePod` (when CSI-supported) constrain **volume mount/attach** semantics per driver/Kubernetes rules. Do not treat `ReadWriteOnce` as “only one process” or “only one user may read the data.”

For example, RWO normally lets multiple Pods on the **same node** share a volume under applicable conditions; RWX allows multiple nodes. `ReadWriteOncePod` enforces stricter Pod ownership where CSI supports it. You still need Linux UID/GID, `fsGroup`, ACLs, SELinux/AppArmor, encryption, and application logic to protect data.

### 6.4. PVCs and Secrets Are Different Data Assets Requiring Different Protections

| Data | Risk | Control |
| --- | --- | --- |
| Kubernetes Secret in etcd | Credentials read via API/logs/backups | RBAC, API encryption at rest, KMS/rotation, minimal mounts |
| PVC/database files | Data persists past Pod restarts/deletions | CSI/backend encryption, storage IAM, filesystem permissions, snapshots, retention |
| VolumeSnapshots/backups | Data copies outside original PVC | Snapshot RBAC, object-store IAM/KMS, retention, audit |
| `emptyDir`, caches, heap/core dumps | Temporary data may hold secrets/PII | Limits, permissions, non-root, cleanup, and log discipline |
| Application logs/metrics | Credentials/tokens printed accidentally | Redaction, access control, retention, and egress controls |

**Enabling encryption at rest for Secrets in etcd does not automatically encrypt all PVs/storage backends.** Conversely, disk encryption does not replace RBAC protecting Secret API reads.

## 7. ResourceQuota and LimitRange: Never Confuse “Requested Capacity” With “Actual Usage”

### 7.1. ResourceQuota Enforces Aggregate Namespace Caps

`ResourceQuota` is a namespaced object used by admission/controllers to cap counts or total requested resources. Example for a lab namespace:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-b-lab
spec:
  hard:
    pods: "4"
    requests.cpu: "250m"
    limits.cpu: "600m"
    requests.memory: 256Mi
    limits.memory: 512Mi
    persistentvolumeclaims: "1"
    requests.storage: 128Mi
```

Meaning:

- `pods: "4"`: caps Pods counted against quota under applicable rules/phases.
- `requests.cpu`/`requests.memory`: aggregate requests across Pods/containers within quota scope.
- `limits.cpu`/`limits.memory`: aggregate declared limits within scope.
- `persistentvolumeclaims: "1"`: max PVC objects allowed under quota.
- `requests.storage: 128Mi`: total capacity **requested by PVCs**, not actual bytes written to disk.

When a namespace enforces `requests.cpu`/`limits.memory` quotas, resource creation can be denied at admission if containers omit required requests/limits, depending on configuration and LimitRange defaults. **ResourceQuota does not provision node capacity**; the scheduler still must find a node with room after API admission.

### 7.2. PVC Quota Does Not Replace Filesystem Quotas

A PVC requesting `64Mi` may be backed by a storage volume with driver-dependent sizing and filesystem overhead. Quota `requests.storage: 128Mi` tracks **declared requested capacity**, rather than polling filesystem usage to block every additional byte written.

If an application fills the filesystem, it hits `ENOSPC`; if thin provisioning or snapshots go unmanaged, real costs diverge from requested PVC quota. Monitor PVC usage, backend storage quotas, billing, alerts, and retention separately.

### 7.3. LimitRange Sets Per-Object Bounds and Defaults

`LimitRange` can set default CPU/memory requests/limits per container or min/max bounds for PVCs in a namespace. Example **conceptual template** bounding PVC creation:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: pvc-size-policy
  namespace: team-b-lab
spec:
  limits:
    - type: PersistentVolumeClaim
      min:
        storage: 16Mi
      max:
        storage: 128Mi
```

This adds a complementary check: a 256Mi PVC can be rejected by LimitRange even when ResourceQuota still has headroom, whereas ResourceQuota can reject a 64Mi PVC **if the namespace total exceeds quota**. In the lab later, to **isolate quota errors cleanly**, we **do not apply this PVC LimitRange**; use it once you have planned min/max bounds and accounted for other PVCs.

### 7.4. ResourceQuota Is Not Fairness or Scheduling Isolation

CPU/memory quotas cap aggregate **declared requests/limits**, yet do not guarantee:

- Team A keeps dedicated node CPU if Team B overloads nodes.
- An admitted workload will always find sufficient scheduler capacity.
- PVC latency/IOPS remain unaffected by noisy neighbors on shared backends.
- Pods stay within network bandwidth or ephemeral-storage bounds; those require separate limits and monitoring.

Combine requests/limits, scheduling placement, PriorityClasses, quotas, node pools, storage QoS/IOPS caps, and capacity monitoring as needed. **Never raise quotas while ignoring real capacity.**

### 7.5. Storage Quotas per StorageClass

Kubernetes supports StorageClass-specific quotas using keys such as:

```text
<storageclass-name>.storageclass.storage.k8s.io/requests.storage
<storageclass-name>.storageclass.storage.k8s.io/persistentvolumeclaims
```

Substitute **existing** StorageClass names matching your Kubernetes version's syntax. These are **key templates**, not an apply-ready manifest. They cap space/PVC count per class, yet do not block a tenant from picking an “untracked” class unless governed. To allowlist classes, pair with explicit admission policies reviewed by the platform team.

### 7.6. Often Overlooked Limits

- PVC resizing can raise `requests.storage` and hit quota; expansion support depends on StorageClass/driver/filesystem.
- Quota usage updates with Pod/PVC lifecycles; `status.used` and admission can show observation lag, so read Events when diagnosing.
- `pods` quota is distinct from `deployments` or `jobs` quotas; add object-count quotas if needed.
- Storage snapshots/backups and backend disk clones have independent lifecycles and costs outside a PVC's request quota.
- `Pending` PVCs still count toward object/request quotas; Pending does not mean “zero quota consumed.”

## 8. Coordinating Three Layers Across a Single Request Journey

### 8.1. A Tenant Creates a Workload Using a PVC

```mermaid
flowchart TD
    T["Team B submits CREATE PVC/Pod"] --> AUTH["API: AuthN + RBAC"]
    AUTH -->|"Lacks create PVC/Pod"| RB["403 Forbidden"]
    AUTH -->|"Authorized"| AD["Admission: quota, LimitRange, PSA, class policy"]
    AD -->|"Exceeds quota or policy"| DENY["403/Invalid: object not persisted"]
    AD -->|"Allowed"| STORE["Persist object, controllers act"]
    STORE --> CSI["PVC binding / CSI provisioning"]
    CSI --> POD["Pod scheduled and mounted"]
    POD --> NET["Pod-to-Pod / Service traffic"]
    NET --> CNI["NetworkPolicy CNI ingress+egress"]
    POD --> FILE["Filesystem UID/GID/ACL + storage encryption"]
```

Note that this diagram simplifies logic and does not guarantee exact ordering of all validation plugins. Key distinctions:

- **RBAC:** is the caller allowed to `create PVC`?
- **Quota/LimitRange/admission:** does a 256Mi PVC exceed the 128Mi quota? Is the StorageClass allowed?
- **CSI/StorageClass:** can a volume actually be provisioned and mounted?
- **Filesystem:** does process UID 10001 have write permission?
- **NetworkPolicy:** once running, can the Pod reach its required DB/services?
- **Application:** are credentials, TLS, and database authorization valid?

“PVC created successfully” does not mean “PVC Bound,” let alone “Pod can write” or “data is secure.”

### 8.2. Which Mechanism Is the Final Gate?

| Action A Attempts Against B | Gate and Limitation |
| --- | --- |
| `kubectl get secret` in B | RBAC/authorizer for Secret API; does not protect already-mounted files |
| `kubectl patch deployment` in B | RBAC and admission; workload-update permission is highly sensitive |
| HTTP GET to B's web Pod | NetworkPolicy/CNI, followed by application authn/authz |
| Create privileged Pod in B | RBAC create Pod, then PSA/validating admission |
| Create 256Mi PVC in B under 128Mi quota | RBAC create PVC and quota admission; no disk provisioned yet |
| Pod B reads PVC file | Correct claim mount, UID/GID/ACL, and storage backend |
| Back up B's PVC to object storage | Backup controller permissions, bucket IAM/KMS, retention, and egress |

### 8.3. Choosing ServiceAccounts and Mounting Secrets Is a Bypass Path

If Developer A cannot `list secrets` in B yet **can create Pods in B**, they may gain paths to use ServiceAccounts or mount Secrets inside B unless constrained by other policies. Therefore, “RBAC blocks `get Secret`” is insufficient isolation against anyone permitted to spawn workloads in the same namespace.

Separate ownership by namespace, audit Pod/Deployment creation permissions, constrain ServiceAccount assignments/mounts via admission where needed, and never place Tenant B's Secrets in a namespace shared with an untrusted Tenant A.

## 9. Rollout Strategy and Change Governance on Shared Clusters

### 9.1. Onboarding a Tenant Namespace

Suggested workflow:

1. Identify tenant owner, trust level, data classification, and dependencies.
2. Create Namespace with governance/PSA labels; restrict who can update labels.
3. Grant narrow Roles/RoleBindings to users and ServiceAccounts; audit cluster-wide bindings.
4. Apply ResourceQuota and LimitRange aligned with real capacity; define a StorageClass allowlist.
5. Review access modes, encryption, backups/retention, snapshots, and PVC reclaim policies.
6. Map traffic before enabling deny-by-default; verify CNI NetworkPolicy enforcement.
7. Apply ingress/egress allowlists; test DNS, API, database, and telemetry.
8. Run **positive + negative tests** from real identities and source Pods.
9. Monitor API denials, quota exceeded events, CNI drops, PVC Pending/usage, and SLOs.
10. Store policies/YAML in GitOps/Helm with per-namespace rollback.

### 9.2. Disruption-Minimizing Change Order

| Phase | Action | Risks to Check |
| --- | --- | --- |
| Inventory | List workloads, RoleBindings, flows, PVCs | Missing hidden dependencies or cluster-wide bindings |
| RBAC | Trim unused rights; separate SAs | Controllers/apps calling APIs with undocumented verbs |
| Storage | Quotas + class policies, backups, capacity | New PVCs Pending, resizes rejected, capacity shortage |
| Network | Default-deny then graph-based allows, canary | DNS/API/DB/telemetry blocked, CNI not enforcing |
| Admission | PSA/LimitRange/class validation | Existing Pod templates fail on recreation |
| Observe | Metrics, audits, positive-negative traffic | Policy object exists without real enforcement |
| Review | GitOps drift and exception expiry | GitOps reverts changes or exemptions linger too long |

Never enable cluster-wide egress deny abruptly. For high-uptime systems, prepare canary namespaces, commit-based rollbacks, and on-call support. **Never “fix” a CNI issue with a ClusterRoleBinding, or “fix” missing RBAC by opening a NetworkPolicy.**

## 10. Integrated Lab: Two Namespaces, Three Guardrails, and Controlled Tests

### 10.1. Lab Objectives

We create two namespaces **`team-a-lab`** and **`team-b-lab`**, each configured with Pod Security Admission Restricted and its own ResourceQuota.

| Component | Namespace A | Namespace B |
| --- | --- | --- |
| Workloads | `a-api-probe`: Python HTTPS API client, HTTP traffic source | `private-web`: public demo web server; `b-client`: internal client |
| ServiceAccount | `api-observer`, allowed only to list Pods in A | Pods require no Kubernetes API token |
| RBAC | Role/RoleBinding `get/list/watch pods` **in A** | No special permissions granted to A |
| NetworkPolicy | No extra ingress/egress policy in lab | Default-deny ingress + allow `b-client` to web TCP 8080 |
| Storage quota | Max 1 PVC / 128Mi total request | Max 1 PVC / 128Mi total request |
| Real PVCs | None created | None created; server-side dry-run 64Mi and 256Mi only |

**Three sets of evidence to collect:**

1. **RBAC:** A's token calling `list pods` in A gets **HTTP 200**; `list pods` in B, `list secrets` in A, and `list PVC` in B get **HTTP 403** unless other bindings exist.
2. **NetworkPolicy:** before applying, both A and B succeed calling B's HTTP service; after policy, **B is allowed** and **A is blocked** if the CNI enforces policies.
3. **Storage quota:** in B, server-side dry-run of a 64Mi PVC succeeds; a 256Mi PVC exceeding `requests.storage: 128Mi` is rejected. **No real PVCs or volumes are provisioned** by these dry-runs.

**Key distinction:** these three results verify **three distinct mechanisms**. HTTP 403 from `kube-apiserver` does not prove CNI blocks TCP; an app HTTP timeout does not prove RBAC denied access; a PVC quota denial does not mean the user lost `create PVC` permission.

### 10.2. Safety Boundaries and Environment Prerequisites

Use only **kind/minikube or an approved learning cluster**, never production or someone else's shared namespaces:

- Inspect and verify your **kubeconfig context** first; never rely on an implicit current-context for risky actions.
- Both namespace names above **must not already exist or belong to others**. If they exist, stop and choose different names, updating manifests, endpoints, quotas, and commands consistently.
- You need RBAC to create Namespaces, Pods, Services, ServiceAccounts, Roles/RoleBindings, ResourceQuotas, and NetworkPolicies in your allotted scope. **Never** self-grant ClusterRoleBindings or `cluster-admin`.
- PSA Restricted enabled if verifying hardening, and `python:3.12-alpine`/`busybox:1.36` images permitted to pull.
- The CNI must enforce ingress NetworkPolicies for network-deny results to be meaningful. If using a `kind` cluster whose CNI does not enforce NetworkPolicy, choose an environment **properly prepared by the platform team** rather than modifying CNIs on a shared cluster.
- Kubernetes DNS, ClusterIP Services, and the HTTPS API endpoint must work without pre-existing blocking policies.
- Ensure no extra bindings/authorizers unexpectedly grant broad access to SA `api-observer`, which would alter 403 results.
- Use no real credentials; the ConfigMap holds only a single public text line. Create no Secrets, real PVCs/PVs, StorageClasses, or cloud disks.

Pods set **`activeDeadlineSeconds: 1200`** to bound runtime. After ~20 minutes Pods may terminate; complete traffic tests while they remain Running. Namespaces/Roles/Quotas/Policies **are not deleted automatically** when Pods hit deadline.

### 10.3. Preflight

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace team-a-lab
kubectl --context LAB_CONTEXT get namespace team-b-lab
kubectl --context LAB_CONTEXT auth can-i create namespaces
```

Replace `LAB_CONTEXT` with your real context name; `NotFound` before namespace creation is expected. If you lack permissions or the namespace name belongs to another team, **do not overwrite**.

There is no need to run `kubectl get secrets -o yaml` or dump kubeconfig `--raw`. This lesson needs no inspection of real credentials.

### 10.4. Full Base Manifest

Save as `isolation-teams-base.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-a-lab
  labels:
    tenant: a-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Namespace
metadata:
  name: team-b-lab
  labels:
    tenant: b-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-a-lab
spec:
  hard:
    pods: "4"
    requests.cpu: "250m"
    limits.cpu: "600m"
    requests.memory: 256Mi
    limits.memory: 512Mi
    persistentvolumeclaims: "1"
    requests.storage: 128Mi
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-b-lab
spec:
  hard:
    pods: "4"
    requests.cpu: "250m"
    limits.cpu: "600m"
    requests.memory: 256Mi
    limits.memory: 512Mi
    persistentvolumeclaims: "1"
    requests.storage: 128Mi
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-observer
  namespace: team-a-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: team-a-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-binding
  namespace: team-a-lab
subjects:
  - kind: ServiceAccount
    name: api-observer
    namespace: team-a-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: public-web-page
  namespace: team-b-lab
data:
  index.html: |
    team-b-public-lab
---
apiVersion: v1
kind: Pod
metadata:
  name: private-web
  namespace: team-b-lab
  labels:
    app: private-web
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: python:3.12-alpine
      command:
        - python
        - -B
        - -u
        - -m
        - http.server
        - "8080"
        - --bind
        - 0.0.0.0
        - --directory
        - /site
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      volumeMounts:
        - name: site
          mountPath: /site
          readOnly: true
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: site
      configMap:
        name: public-web-page
---
apiVersion: v1
kind: Service
metadata:
  name: private-web
  namespace: team-b-lab
spec:
  type: ClusterIP
  selector:
    app: private-web
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: b-client
  namespace: team-b-lab
  labels:
    app: b-client
    access: b-approved
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10002
    runAsGroup: 10002
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 1200"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: a-api-probe
  namespace: team-a-lab
  labels:
    app: api-probe
    access: a-observer
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  serviceAccountName: api-observer
  automountServiceAccountToken: true
  securityContext:
    runAsNonRoot: true
    runAsUser: 10003
    runAsGroup: 10003
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: python:3.12-alpine
      command: ["python", "-B", "-u", "-c"]
      args:
        - |
          import ssl
          import time
          from pathlib import Path
          from urllib import error, request

          root = Path("/var/run/secrets/kubernetes.io/serviceaccount")
          ctx = ssl.create_default_context(cafile=str(root / "ca.crt"))
          api = "https://kubernetes.default.svc"
          targets = (
              ("pods-A", "/api/v1/namespaces/team-a-lab/pods"),
              ("pods-B", "/api/v1/namespaces/team-b-lab/pods"),
              ("secrets-A", "/api/v1/namespaces/team-a-lab/secrets"),
              ("pvc-B", "/api/v1/namespaces/team-b-lab/persistentvolumeclaims"),
          )
          while True:
              token = (root / "token").read_text(encoding="utf-8").strip()
              for label, path in targets:
                  req = request.Request(
                      api + path,
                      headers={"Authorization": "Bearer " + token},
                      method="GET",
                  )
                  try:
                      with request.urlopen(req, context=ctx, timeout=5) as resp:
                          print(label + ": HTTP " + str(resp.status), flush=True)
                  except error.HTTPError as exc:
                      print(label + ": HTTP " + str(exc.code), flush=True)
                  except Exception as exc:
                      print(label + ": transport/TLS " +
                            type(exc).__name__, flush=True)
              print("---", flush=True)
              time.sleep(20)
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

### 10.5. Security Design Rationale of the Manifest

**Namespaces and quotas**

- Each Namespace sets Pod Security Admission `enforce: restricted`. This takes effect only when the cluster enables PSA; it does not enforce RBAC or network policies.
- Both quotas share `pods: 4`, aggregate requests/limits, and PVC storage. Every Pod declares requests/limits so ResourceQuota accounts accurately.
- Both teams **have independent namespace budgets**, yet still share cluster/node/storage capacity. Quotas do not reserve dedicated CPU or nodes per team.

**Identity and Kubernetes API**

- `api-observer` has a Role/RoleBinding only in A. `automountServiceAccountToken: false` on the ServiceAccount is a safe default; Pod A explicitly sets `true` because it must call the API.
- `a-api-probe` uses a **projected token**, re-reads the token from disk in memory on each cycle to support token rotation, and calls HTTPS API endpoints with **CA verification**. It logs only HTTP statuses, **never printing tokens or response bodies**, even if permissions were unexpectedly granted.
- B's web and client Pods do not call the Kubernetes API and mount no tokens.

**Pod hardening and storage**

- All three Pods run with numeric non-root UID/GID, `seccompProfile: RuntimeDefault`, `allowPrivilegeEscalation: false`, all capabilities dropped, and `readOnlyRootFilesystem: true`.
- The web Pod mounts only a **public ConfigMap** at `/site` read-only, with no Secrets or PVCs.
- `python -B` prevents writing `.pyc` files to the read-only root filesystem. Image tags are training examples; production should pin digests and scan images.
- Small resource requests/limits; no `hostNetwork`, `privileged`, `hostPath`, PVC/PV, NodePort, or LoadBalancer.

**Traffic and DNS**

- Service `private-web.team-b-lab.svc` is ClusterIP mapping port 80 to targetPort 8080.
- Source Pods in A and B use **real Pod networking** to test. We intentionally omit NetworkPolicies in the base manifest so we can establish a **baseline before isolation**.
- Existing cluster NetworkPolicies or CNI settings can affect the baseline; if the baseline fails, do not blame policies we haven't applied yet.

## 11. Verifying RBAC and HTTP Baseline Before Enabling NetworkPolicy

### 11.1. Apply Base Manifest and Inspect Quotas

```bash
kubectl --context LAB_CONTEXT apply -f isolation-teams-base.yaml
kubectl --context LAB_CONTEXT -n team-a-lab \
  get pods,serviceaccounts,roles,rolebindings,resourcequotas
kubectl --context LAB_CONTEXT -n team-b-lab \
  get pods,services,configmaps,resourcequotas
kubectl --context LAB_CONTEXT -n team-a-lab \
  describe resourcequota team-budget
kubectl --context LAB_CONTEXT -n team-b-lab \
  describe resourcequota team-budget
```

Wait until all three Pods are Running/Ready:

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  wait --for=condition=Ready pod/a-api-probe --timeout=180s
kubectl --context LAB_CONTEXT -n team-b-lab \
  wait --for=condition=Ready pod/private-web --timeout=180s
kubectl --context LAB_CONTEXT -n team-b-lab \
  wait --for=condition=Ready pod/b-client --timeout=180s
kubectl --context LAB_CONTEXT -n team-b-lab get service private-web -o wide
kubectl --context LAB_CONTEXT -n team-b-lab get endpointslices \
  -l kubernetes.io/service-name=private-web
```

Pod Ready in this lab reflects container Running status since no custom readiness probe is configured; the **HTTP positive tests below** verify the HTTP Service actually responds.

If quota rejects a Pod, check `requests.cpu/memory` and `limits.cpu/memory` across all containers, active Pod counts in the namespace, and `ResourceQuota.status.used/hard`. Never raise quotas blindly without identifying which objects hold usage.

### 11.2. Check RBAC Results From the Live ServiceAccount

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  logs pod/a-api-probe -c probe --tail=30
```

Expected:

```text
pods-A: HTTP 200
pods-B: HTTP 403
secrets-A: HTTP 403
pvc-B: HTTP 403
---
```

Interpretation:

- `pods-A 200`: API authenticates the ServiceAccount and RoleBinding A grants `list pods`.
- `pods-B 403`: RoleBinding A **grants no rights** to list Pods in B.
- `secrets-A 403`: `secrets` differs from `pods` even within the core API group.
- `pvc-B 403`: ResourceQuota and PVCs being namespaced do not give SA A permission to list PVCs in B.

Results can vary if another binding grants permissions to the SA/group or if the cluster uses extra authorizers. If you see an **unexpected HTTP 200** on `secrets`, do not print response bodies; audit role bindings and group memberships to fix the leak. If you see `transport/TLS`, check egress, DNS, the API CA, and the ServiceAccount token before blaming RBAC.

### 11.3. HTTP Baseline From Both A and B

From Pod A, call B's Service using its namespace-qualified name:

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  exec pod/a-api-probe -c probe -- \
  python -B -c 'from urllib.request import urlopen; r=urlopen("http://private-web.team-b-lab.svc",timeout=5); print(r.status,r.read(100).decode())'
```

Expected:

```text
200 team-b-public-lab
```

From Pod B inside the same namespace:

```bash
kubectl --context LAB_CONTEXT -n team-b-lab \
  exec pod/b-client -c client -- \
  wget -T 5 -qO- http://private-web
```

Expected output `team-b-public-lab` and exit code 0. This text is **public lab text**, not real billing data.

If A or B fails to reach the web server **before new policies are applied**, investigate Pod Running/Ready state, Service selector, EndpointSlice, HTTP listener 8080, CoreDNS, and any pre-existing network policies. You cannot prove deny-after-policy against a broken baseline.

## 12. NetworkPolicy Lab: Keep B's Internal Traffic, Block A Connecting to B

### 12.1. Policy File for B

Save as `isolation-team-b-network.yaml` **only after both HTTP baseline tests PASS**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: team-b-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-b-client-to-web
  namespace: team-b-lab
spec:
  podSelector:
    matchLabels:
      app: private-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: b-approved
      ports:
        - protocol: TCP
          port: 8080
```

These two rules express the **exact desired traffic in the lab**:

- `deny-all-ingress` selects all Pods in namespace B, defaulting to no ingress when enforced by the CNI.
- `allow-b-client-to-web` opens ingress to Pods with `app: private-web` only from Pods **in the same namespace B** labeled `access: b-approved`.
- Pod `b-client` matches the allow rule. Pod `a-api-probe` resides in namespace A and **does not match** this peer.
- Web Service maps `port 80` → `targetPort 8080`; the policy opens TCP port 8080 on the destination Pod.
- Neither policy declares `Egress`, so egress is unrestricted; A can still reach the Kubernetes API for RBAC checks.

**Why omit `namespaceSelector: {}` in the peer?** An empty `namespaceSelector` matches **every namespace**, widening scope beyond intent. Using only `podSelector` restricts peers to the policy's own namespace—simpler and tighter for a B-only rule.

### 12.2. Apply and Verify Resource State

```bash
kubectl --context LAB_CONTEXT apply -f isolation-team-b-network.yaml
kubectl --context LAB_CONTEXT -n team-b-lab get networkpolicies
kubectl --context LAB_CONTEXT -n team-b-lab \
  describe networkpolicy deny-all-ingress
kubectl --context LAB_CONTEXT -n team-b-lab \
  describe networkpolicy allow-b-client-to-web
kubectl --context LAB_CONTEXT -n team-b-lab \
  get pods --show-labels
```

Existing NetworkPolicy objects reflect **desired configuration**, not proof of enforcement. Allow the CNI to converge and re-run HTTP tests using **fresh connections**.

### 12.3. Positive Test: B → B Still Succeeds

```bash
kubectl --context LAB_CONTEXT -n team-b-lab \
  exec pod/b-client -c client -- \
  wget -T 5 -qO- http://private-web
```

Expected: exit 0, prints `team-b-public-lab`. If it times out:

1. Verify Pod `b-client` carries `access: b-approved`.
2. Verify web Pod carries `app: private-web`, listens on TCP/8080, and Service `targetPort` matches.
3. Check pre-existing egress policies affecting `b-client` if the cluster enforces other rules.
4. Check DNS/Service/EndpointSlice and app logs; never widen network access globally just to debug.

### 12.4. Negative Test: A → B Is Blocked

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  exec pod/a-api-probe -c probe -- \
  python -B -c 'from urllib.request import urlopen; r=urlopen("http://private-web.team-b-lab.svc",timeout=5); print(r.status,r.read(100).decode())'
```

Expected: **HTTP connection fails**, typically with a timeout or transport error depending on CNI. **Do not expect HTTP 403 from NetworkPolicy**: it operates at L3/L4 and does not send HTTP responses.

If A still gets HTTP 200:

- Verify whether the CNI **supports NetworkPolicy ingress enforcement**; many local/test clusters accept the API object without enforcing it.
- Inspect policy scope/pod labels and check whether any other policy allows the same target.
- Confirm the test actually originated **from Pod A**, not from your workstation or `kubectl port-forward`.
- Check NAT/Service implementation and CNI behavior rather than relying solely on `kubectl get networkpolicy`.

If both A and B fail:

- Check the web server, Service, EndpointSlice, DNS, and egress policies on both sides.
- Check policy apply timestamps and server logs.
- Confirm B's policy targets port **8080**, not Service port 80.

### 12.5. Re-Verify RBAC After Network Isolation

`a-api-probe` keeps polling the Kubernetes API periodically. Check:

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  logs pod/a-api-probe -c probe --tail=30
```

Expected: `pods-A: HTTP 200`, `pods-B/secrets-A/pvc-B: HTTP 403` remain unchanged. B's NetworkPolicy governs ingress to **Pod B**, not SA A's API privileges or A's egress.

If results change to `transport/TLS`, investigate network/API/DNS or external policies rather than assuming “RBAC blocked more.” If an unexpected 200 appears, inspect bindings/authorizers first.

### 12.6. Four Outcomes That Must Never Be Conflated

| Request | Expected Post-Policy Result | Primary Governing Layer |
| --- | --- | --- |
| SA A `list pods` A via HTTPS API | **200** | RBAC A allows |
| SA A `list pods` B via HTTPS API | **403** | RBAC does not grant B |
| Pod B `b-client` → web B | **200** | NetworkPolicy allow in B |
| Pod A → web B | **Connection fails** | CNI NetworkPolicy ingress in B |

This illustrates **defense in depth**: the exact same Pod A is **blocked from B's API resources** and **blocked from network traffic to B's web Pod**. Storage quotas below are a third independent test and cannot be inferred from these four checks.

## 13. Storage Controls in the Lab Using Server-Side PVC Dry-Run

### 13.1. Why Intentionally Avoid Creating Real PVCs?

Creating a real PVC can trigger dynamic provisioning, allocate a PV and cloud disk, or hang in `WaitForFirstConsumer`. Deleting PVCs/PVs carelessly can cause data loss or unexpected charges. In this lab we aim to verify **ResourceQuota admission**, not test real CSI provisioners. Therefore **submit server-side dry-runs only** and provision no real volumes.

`--dry-run=server` sends the CREATE request to `kube-apiserver` and runs supported server-side checks—including quota admission where configured—without **persisting the object**. It does not test binding a PVC to a PV or mounting it into a Pod.

### 13.2. 64Mi PVC Within Quota

Save as `pvc-allowed-dryrun.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: pvc-allowed-dryrun
  namespace: team-b-lab
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  storageClassName: ""
  resources:
    requests:
      storage: 64Mi
```

**Why `storageClassName: ""`?** That intentional empty string typically instructs Kubernetes not to dynamically provision via the default StorageClass. For a dry-run lab we do not want a default StorageClass selected either. Even so, do not assume it would mount if applied for real: without a matching static PV, it could remain Pending indefinitely.

Check permissions using your kubeconfig user, not the Pod API probe:

```bash
kubectl --context LAB_CONTEXT auth can-i create \
  persistentvolumeclaims -n team-b-lab
kubectl --context LAB_CONTEXT create --dry-run=server \
  -f pvc-allowed-dryrun.yaml
```

Expected output similar to:

```text
persistentvolumeclaim/pvc-allowed-dryrun created (server dry run)
```

Exact output varies by `kubectl`/API version. If the user lacks `create persistentvolumeclaims`, an RBAC error occurs **before** quota runs. If an admission policy or LimitRange forbids PVCs without a StorageClass, you will see that policy error; never blame quota solely from an HTTP status code.

### 13.3. 256Mi PVC Exceeding 128Mi Quota

Save as `pvc-too-large-dryrun.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: pvc-too-large-dryrun
  namespace: team-b-lab
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  storageClassName: ""
  resources:
    requests:
      storage: 256Mi
```

Submit **dry-run only**:

```bash
kubectl --context LAB_CONTEXT create --dry-run=server \
  -f pvc-too-large-dryrun.yaml
kubectl --context LAB_CONTEXT -n team-b-lab \
  describe resourcequota team-budget
```

Expected: rejected by **ResourceQuota** because `requests.storage: 256Mi` exceeds `hard.requests.storage: 128Mi` even with zero existing PVCs. Output generally looks like:

```text
exceeded quota: team-budget, requested: requests.storage=256Mi,
limited: requests.storage=128Mi
```

Exact wording may vary. If `exceeded quota` appears while `persistentvolumeclaims: "1"` is also configured, check **which exact resource key quota cited**. Here `256Mi` alone exceeds the `128Mi` hard cap.

### 13.4. Verify No PVCs Were Provisioned by the Lab

```bash
kubectl --context LAB_CONTEXT -n team-b-lab \
  get persistentvolumeclaims
kubectl --context LAB_CONTEXT -n team-b-lab \
  get resourcequota team-budget -o yaml
```

In a fresh namespace without other PVCs, neither `pvc-allowed-dryrun` nor `pvc-too-large-dryrun` should appear. `status.used.requests.storage` also stays unchanged across dry-runs.

**Do not rely on `get pvc` if Namespace B already held others' resources**: the lab prerequisites required dedicated namespaces. And never run `kubectl create -f` without `--dry-run=server` on these two manifests; this exercise needs no real disk provisioning.

### 13.5. Inspecting Storage Quota Without Provisioning Storage

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  describe resourcequota team-budget
kubectl --context LAB_CONTEXT -n team-b-lab \
  describe resourcequota team-budget
kubectl --context LAB_CONTEXT -n team-b-lab \
  get resourcequota team-budget \
  -o jsonpath='{.status.hard.requests\.storage}{"\t"}{.status.used.requests\.storage}{"\n"}'
```

If `jsonpath` prints empty output in some cases, inspect `-o yaml` or `describe` rather than assuming quota is inactive. The quota controller can take a moment to populate `used`; admission still enforces on incoming requests.

### 13.6. Why the Lab Does Not Prove PV Data Security

Quota dry-run results **do not prove**:

- That the CSI driver can actually create or mount a PV onto an eligible node.
- That StorageClass encryption, replication, retention, or backups meet requirements.
- That file UID/GID, SELinux, or volume permissions are properly configured.
- That Pod A cannot reach backend storage using credentials outside Kubernetes.
- That disk copies are wiped after PVC/PV/snapshot deletion.

Testing real storage requires **a dedicated environment and synthetic data**, clear quota/cost budgets, approved StorageClasses, snapshot/reclaim policies, cleanup, and backup plans. That is a separate activity—**do not expand this lab to do it**.

## 14. Cleanup: Reclaiming Lab Resources Without Leaking Access or Data

### 14.1. Verify Ownership and Contents of Both Namespaces

```bash
kubectl --context LAB_CONTEXT get namespaces team-a-lab team-b-lab
kubectl --context LAB_CONTEXT -n team-a-lab \
  get pods,serviceaccounts,roles,rolebindings,resourcequotas
kubectl --context LAB_CONTEXT -n team-b-lab \
  get pods,services,configmaps,networkpolicies,resourcequotas,persistentvolumeclaims
```

Only delete both namespaces if **you created them exclusively for this lab**, they hold no one else's resources, and no data needs preservation. Never delete a production namespace with a similar name.

### 14.2. Delete Workloads First, Then Namespaces

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  delete pod a-api-probe --wait=true
kubectl --context LAB_CONTEXT -n team-b-lab \
  delete pod private-web b-client --wait=true
kubectl --context LAB_CONTEXT delete namespaces \
  team-a-lab team-b-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/team-a-lab --timeout=180s
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/team-b-lab --timeout=180s
```

Because PVCs were dry-run only, **no PVs/disks were allocated by this lab**. Namespace deletion cleans up the remaining ServiceAccount, RoleBinding, Role, quotas, ConfigMap, Service, and NetworkPolicies.

**Do not delete the NetworkPolicies before stopping the web Pod** if doing so would briefly reopen A → B connections. If a Namespace hangs in `Terminating` due to finalizers or controllers, never force-remove finalizers to hurry it along: investigate the owning resource and follow cluster procedures.

### 14.3. If the Namespace Is Shared

If, despite preflight, a namespace turned out to be shared, **do not delete the Namespace**. Delete only the objects created by this lab, verified by name, labels/owner, and change record; leave others' Namespace labels/quotas/policies untouched. If the lab altered shared policies, coordinate with the owner to roll back via approved change control.

Never run wildcard resource deletions or overly broad label selectors in production. The lab requires no deletion of ClusterRoleBindings, StorageClasses, CSIDrivers, PVs, or node-level artifacts.

## 15. Runbook: Distinguishing RBAC, NetworkPolicy, ResourceQuota, and CSI Errors

### 15.1. Start by Asking: “Which Path Failed?”

When Team A reports “cannot access Team B's data,” clarify whether it is:

- **Kubernetes API:** `kubectl get pods`, `list secrets`, or `get persistentvolumeclaims` returning 401/403?
- **Pod networking:** Pod A calling Service B over TCP/HTTP hitting a timeout, connection refused, or app HTTP 401/403?
- **Resource admission:** Pod/PVC rejected at creation by ResourceQuota, LimitRange, or Pod Security Admission?
- **Storage provisioning:** PVC created yet staying Pending/Unbound due to StorageClass/PV/CSI/topology?
- **Filesystem permissions:** PVC Bound/Mounted yet process UID/GID gets `Permission denied` writing files?
- **Data management:** backups, snapshots, encryption, rotation, or retention issues?

These are distinct layers. One operation can traverse several layers in sequence; fixing one failure may reveal the next, yet **you should never loosen every policy at once**.

### 15.2. Symptom Diagnostic Table

| Symptom | Primary Layer to Inspect | Action |
| --- | --- | --- |
| `403 cannot list pods` in namespace B | RBAC/authorizer | Subject, RoleBinding namespace, verb/resource, other ClusterRoleBindings |
| `403 cannot list secrets` in A while Pod A runs fine | RBAC | If the workload needs no Secrets, **this is the intended result** |
| `401 Unauthorized` calling API with token | Authentication | Token audience/expiry/issuer, CA/TLS, projected volume; do not widen RBAC |
| `kubectl auth can-i yes` yet Pod API gets 403 | Different identity | `auth can-i` checks kubeconfig user; Pod uses its ServiceAccount |
| Both A and B get HTTP 200 after applying B's policy | Network/CNI/policy scope | CNI enforcement, labels, other allow policies, test from real Pod |
| `b-client` HTTP times out despite allow rule | NetworkPolicy/DNS/Service | Peer labels, port 8080, CNI propagation, source egress, EndpointSlice |
| `a-api-probe` HTTP times out while API A returns 200 | NetworkPolicy and RBAC separated | Likely intended behavior; verify both tests independently |
| HTTP 403 from web B after TCP succeeds | Application | App authn/authz, not inherently CNI |
| 256Mi PVC hits `exceeded quota` | ResourceQuota admission | `hard.requests.storage` and `used`; never expand quota without capacity |
| 64Mi PVC hits `cannot create PVC` | RBAC | Tester lacks PVC create permission, not a ResourceQuota error |
| PVC rejected for min/max storage | LimitRange/admission | Check per-object PVC bounds, distinct from aggregate quota |
| PVC created yet stays Pending | StorageClass/PV/CSI | Events, provisioner, `volumeBindingMode`, topology, backend quota |
| PVC Bound yet Pod Pending on mount | Scheduler/CSI | Node affinity, access modes, attach/mount events |
| PVC mounted yet app hits `Permission denied` | Linux UID/GID/`fsGroup`/ACL | File owner/group/mode, NFS root-squash, CSI `fsGroupPolicy` |
| PVC within quota yet disk full | Actual filesystem/backend | PVC usage, `ENOSPC`, resize/GC, and backend limits |
| PVC deleted yet PV/snapshot remains | Storage lifecycle | Reclaim policy, snapshots, finalizers, `Retain`, and backend data |
| Secrets encrypted in etcd yet logs leak passwords | Data lifecycle | App redaction, logs/backup access, credential rotation |
| Pod A sets `approved` label and reaches web B | Label governance | RBAC/admission controlling Pod labels and Namespace ownership |
| Quota has room yet Pod Pending on CPU | Scheduling/capacity | Quota does not reserve nodes; inspect requests and scheduler Events |
| NetworkPolicy object exists yet fails to block | CNI enforcement | Verify CNI support, CNI health, and traffic tests |

### 15.3. Read-Only Evidence Commands Without Touching Other Resources

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get namespace LAB_NAMESPACE --show-labels
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get serviceaccounts,roles,rolebindings
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get networkpolicies
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get resourcequotas,limitranges
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get persistentvolumeclaims
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get services,endpointslices
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pvc LAB_PVC
```

Substitute placeholders and read only within your granted scope. Never read Secret payloads or run `kubectl exec` into another team's workloads to troubleshoot quotas or network policies.

If you need to inspect cluster-scoped StorageClasses, CSIDrivers, or PVs, ask someone with platform RBAC to check **only the necessary metadata**. Never grant `cluster-admin` just to read a cluster-scoped object.

### 15.4. Verifying “Desired Policy” vs. “Actual Enforcement”

| Desired State / Manifest | Additional Evidence Needed |
| --- | --- |
| Properly named RoleBinding exists | API test using real credentials; audit other bindings/groups |
| Default-deny NetworkPolicy exists | CNI support + **negative traffic test** from a blocked source |
| Allow NetworkPolicy exists | **Positive traffic test** from an allowed source Pod |
| `ResourceQuota.requests.storage` exists | Dry-run denial, `status.hard/used`, and admission events |
| StorageClass encryption parameter set | Verify actual driver/backend/KMS encryption |
| PVC is Bound | Verify mount, file permissions, usage/capacity, and backups |
| PSA Restricted labels set | Verify plugin/cluster config and server-side Pod test |
| Backup/snapshot policy exists | Restore drill, access controls, retention, and deletion evidence |

Successful `kubectl apply` proves only that the API saved part of **desired state**; it does not prove the CNI/CSI data plane or data protection is actually working.

### 15.5. Safe Recovery Sequence

1. Verify exact cluster/context and namespace owner.
2. Capture the first error, API verb/resource, HTTP status, Pod Events, or CSI messages.
3. Compare the request against RBAC, policy labels, NetworkPolicy selectors, quota `hard/used`, and StorageClass.
4. Run **positive tests** on legitimate flows and **negative tests** on flows that must be blocked.
5. Fix the proper source of truth (RoleBinding/NetworkPolicy/Quota/Pod/PVC template) and review blast radius.
6. Test via canary/dry-run in staging or a lab namespace, re-measuring traffic and usage.
7. Roll out with audit and rollback while monitoring SLOs and created resources.

Never widen token privileges, open `0.0.0.0/0`, downgrade PSA to `privileged`, or delete live PVCs/PVs just to close a ticket.

## 16. Common Mistakes in Multi-Team Isolation

### 16.1. “Two Namespaces Cannot See Each Other's Data”

False. Namespaces are only a logical scope for many API objects. Broad ClusterRoleBindings, Pod-creation rights in the other namespace, unrestricted network connectivity, shared storage backends, or shared secrets can all break tenant isolation expectations. You need layered RBAC, NetworkPolicies, data permissions, and sometimes dedicated clusters.

### 16.2. “Adding a Narrow Role Overrides a Broad ClusterRoleBinding”

False. Standard RBAC is **allow-only and additive**. A new Role never revokes permissions granted by an existing ClusterRoleBinding. To cut excess access, edit or revoke the overly broad binding through change control.

### 16.3. “Without `list secrets`, Secrets Cannot Leak”

False. A workload mounting a Secret can read the file; anyone permitted to create Pods/Deployments in the namespace holding the Secret can gain indirect access. Restrict mounts, workload creation rights, admission controls, and Secret/backup management.

### 16.4. “Default-Deny Ingress NetworkPolicy Also Blocks Egress”

False. You must select `Egress` explicitly. Blocking egress also requires allowing DNS, API, DB, and required dependencies or outages will occur.

### 16.5. “`tenant=approved` Labels Cannot Be Spoofed”

False. Anyone permitted to manage Pod/Namespace labels can modify them. Pair RBAC/admission label controls with workload identity (mTLS/app auth) when strong peer verification is required.

### 16.6. “A Later Policy Has Higher Deny Priority Over an Earlier Policy”

False. Standard Kubernetes NetworkPolicy unions **allow rules** per direction; there is no priority ordering by name or creation time.

### 16.7. “`ResourceQuota.requests.storage` Blocks Writes Beyond Byte Count”

False. It caps **declared PVC storage requests**. Actual data, thin provisioning, snapshots/replicas, usage, and backend bills require separate storage limits and monitoring.

### 16.8. “A `ReadWriteOnce` PVC Means Only One Pod Can Read It”

Inaccurate. RWO primarily governs node/driver attach/mount semantics; multiple Pods on the same node can use the volume under applicable conditions. `ReadWriteOncePod` has stricter semantics and requires CSI support. File ACLs, UID/GID, and encryption remain independent.

### 16.9. “If a StorageClass Named Gold Exists, Tenants May Pick It Freely”

Unwise. Aggregate storage ResourceQuotas do not build a StorageClass allowlist. You need platform governance/admission controlling allowed classes, cost tiers, encryption, topology, and retention.

### 16.10. “A `Pending` PVC Consumes No Quota”

False. A created PVC still sitting Pending can still consume PVC count and requested storage quota in the namespace. Inspect `status.used` and Events instead of assuming quota is free.

### 16.11. “Deleting a Namespace or PVC Guarantees the Data Is Gone”

False. `Retain` reclaim policies, snapshots, backups, and cloud volume deletion depend on provisioners and backends; verify lifecycle and retention. **Never force-remove finalizers** before safely handing off data.

### 16.12. “Enabling Encryption at Rest for Secrets Encrypts PVs Automatically”

False. Kubernetes API resource encryption and storage backend/PVC encryption are separate mechanisms; manage KMS, keys, and snapshots independently.

### 16.13. “An HTTP Timeout Proves RBAC Is Working”

False. Service HTTP timeouts normally reflect DNS, network, or app availability; verify Kubernetes API RBAC independently.

### 16.14. “If a NetworkPolicy Object Exists, the CNI Definitely Enforces It”

False. Verify that your deployed CNI supports enforcement and test from real sources and destinations. Some local clusters accept NetworkPolicy objects without dropping packets.

### 16.15. “Server-Side Dry-Run of a PVC Proves Data Durability”

False. Dry-run checks request-time admission/validation where supported; it does not provision real volumes or test mounts, encryption, CSI performance, snapshots, or post-delete behavior.

### 16.16. “Quotas Completely Solve Noisy Neighbors”

False. Requested resource quotas do not provide reserved node CPU capacity, disk IOPS guarantees, or network bandwidth fairness. Combine scheduler/resource limits, node pools, storage QoS, monitoring, and sometimes dedicated clusters.

## 17. Self-Check Questions and Summary

1. **Is a Namespace an absolute isolation boundary?** No; it is a logical administrative scope that still shares the cluster, nodes, CNI/CSI, and can be bypassed by broad privileges.
2. **What question does RBAC answer?** Which subject may invoke which Kubernetes API verb/resource/namespace.
3. **What question does NetworkPolicy answer?** Which L3/L4 ingress/egress connections to/from selected Pods are permitted by the CNI.
4. **What question does ResourceQuota answer?** Whether total requested resources/counts in a namespace exceed hard limits.
5. **Does a RoleBinding in A grant `list pods` in B?** No, namespaced rights of the binding apply within A.
6. **Can a RoleBinding in B reference a ClusterRole with a ServiceAccount from A as subject?** Yes; the namespaced permissions take effect in B if the binding is valid.
7. **What scope does a ClusterRoleBinding pointing to a Pod-reading ClusterRole grant?** Cluster-wide scope per its rules, spanning relevant namespaces.
8. **Does RBAC have deny rules that override allow rules?** No, not in standard RBAC.
9. **Do `pods` and `pods/exec` require the same permissions?** No; `exec` is a sensitive subresource with its own verb.
10. **Can Pod A reach B over HTTP even when RBAC denies reading Pods in B?** Yes, because networking and Kubernetes API authorization are separate layers.
11. **Does NetworkPolicy authenticate HTTP users or JWTs?** No.
12. **If the CNI does not support NetworkPolicy, does the YAML resource block traffic?** No.
13. **Which Pods does `podSelector: {}` in B's NetworkPolicy select?** All Pods in B.
14. **Where does `from.podSelector` without `namespaceSelector` match sources?** In the same namespace as the NetworkPolicy.
15. **Are `namespaceSelector` and `podSelector` within the same peer AND or OR?** AND.
16. **Are two separate peers under `from` combined with AND or OR?** OR.
17. **Why must label-editing permissions be controlled?** Labels can govern which peers are network-allowed, and anyone permitted to edit Pods can spoof them.
18. **Does default-deny ingress block Pods from calling the Internet?** No, egress must be controlled separately.
19. **Why shouldn't you apply egress deny without inventorying DNS/API?** It can sever application, telemetry, and service-discovery connectivity.
20. **Which namespace does a PVC belong to?** The namespace where the PVC object is created; Pods normally reference PVCs in the same namespace.
21. **Does a PV have a namespace?** No, PVs are cluster-scoped.
22. **Does a StorageClass have a namespace?** No, it is cluster-scoped.
23. **Does RBAC `create PVC` automatically restrict which `storageClassName` can be chosen?** No; admission/governance is needed to allowlist classes.
24. **Does `requests.storage: 128Mi` measure actual written filesystem bytes?** No, it tracks total requested capacity via PVCs.
25. **How do `persistentvolumeclaims: "1"` and `requests.storage: 128Mi` differ?** One caps PVC count; the other caps aggregate requested size.
26. **How does LimitRange differ from ResourceQuota?** LimitRange sets per-object defaults/min/max; ResourceQuota caps aggregate namespace totals.
27. **Can a Pending PVC still consume quota?** Yes, if the object exists within quota scope.
28. **Does `ReadWriteOnce` protect files via user authentication?** No, it is a volume attach/mount access mode, not app/filesystem auth.
29. **Does enabling Secret encryption at rest automatically encrypt PVC data?** No; appropriate storage/backend encryption is required.
30. **Does deleting a PVC automatically delete all snapshots and backups?** No; check reclaim policies and external retention.
31. **In the lab, what do `pods-A 200` and `pods-B 403` prove?** SA A's RoleBinding grants Pod listing only in A unless other bindings exist.
32. **In the lab, what does A reaching web B before NetworkPolicy and timing out afterward mean?** B's CNI ingress isolation is active, assuming baseline and positive tests pass.
33. **In the lab, what does `b-client` continuing to get HTTP 200 prove?** B's allow rule matched the intended source label, target Pod, and port.
34. **In the lab, what do the 64Mi PVC dry-run passing and 256Mi failing quota prove?** ResourceQuota admission checks requested storage without provisioning real disks.
35. **Does server-side dry-run persist a PVC or create a PV?** No; it does not replace storage backend tests.
36. **Should you run `kubectl auth can-i` as an admin user to conclude what SA A can do?** No, that tests a different identity.
37. **Is there any contradiction when quota remains yet a Pod stays Pending due to node CPU shortage?** No; quota admission and scheduler capacity are separate checks.
38. **Does denying `list secrets` to Pod A prove A cannot read a mounted Secret?** No; mounted files follow filesystem permissions.
39. **What should you do if Namespace B already exists before starting the lab?** Do not overwrite or delete it; choose new lab namespaces and update references consistently.
40. **What is the minimum evidence bundle for multi-team isolation?** API authorization tests, positive-negative network tests, quota admission tests, storage security checks, and scoped audits.

### 17.1. Pre-Onboarding Operational Checklist

| Area | Verification Criteria |
| --- | --- |
| **Tenant ownership** | Clear Namespace, groups, SAs, and accountable owner |
| **RBAC API** | Minimal verbs/resources/subresources, not widened by other ClusterRoleBindings |
| **Workload control** | Create/update rights for Pods, Deployments, RoleBindings, ServiceAccounts restricted |
| **Namespace labels** | PSA, tenant labels, and `namespaceSelector` governance reviewed |
| **Ingress** | Required sources/ports mapped; CNI enforcement verified positive-negative |
| **Egress** | DNS, API, DB, telemetry, object storage, and outbound dependencies mapped |
| **Peer identity** | Pod labels not trusted as immutable identity; mTLS/app auth where needed |
| **Quota** | Requests/limits/pods/PVC counts and storage requests aligned with capacity/cost |
| **LimitRange** | Pod/PVC defaults and min/max do not conflict with quota |
| **StorageClass** | Approved classes, topology, encryption, snapshots, reclaim, resize, and access modes |
| **Filesystem** | UID/GID/`fsGroup`/ACL, `ReadWriteOncePod` where suitable, no wrong-PVC mounts |
| **Data protection** | Secret/etcd encryption, PV encryption, KMS, logs, backups, retention, rotation |
| **Capacity** | Node CPU/memory, CSI storage capacity/IOPS, backend storage quotas, and alerts |
| **Tests** | API 200/403, network allow/deny, quota dry-run, app readiness, and restore drills |
| **Observability** | Audit/Events, quota hard/used, CNI drops, PVC usage, CSI errors, SLOs |
| **Change management** | GitOps/Helm, canaries, owner approval, exception expiry, and rollback |

### 17.2. Post-Deployment Policy Checklist

| Signal | How to Evaluate |
| --- | --- |
| Legitimate Pods continue serving | HTTP positive tests and app SLOs, not just Pod Running |
| Prohibited connections actually fail | Negative network tests from specific sources, exact ports/namespaces |
| API least privilege holds | Test with real credentials; audit other bindings/group grants |
| Quotas are neither bypassed nor causing outages | `status.hard/used`, admission Events, Pod/PVC requests, capacity |
| Storage data does not accumulate unexpectedly | Inventory PVs/PVCs/snapshots/backups/backends and cost reports |
| Zero drift | GitOps source of truth matches live RoleBindings/NetworkPolicies/ResourceQuotas |
| Incident response ready | Credential rotation, isolation/rollback, audit trail, data restore |

### Key Takeaways

- **RBAC limits the Kubernetes API**, **NetworkPolicy limits Pod traffic** when enforced by the CNI, and **ResourceQuota/LimitRange limit objects and resource requests**. All three govern different surfaces.
- **Namespaces are administrative boundaries, not absolute sandboxes**; cluster-wide rights and shared CNI/CSI/nodes must always be accounted for.
- **Namespace-scoped RoleBindings and dedicated ServiceAccounts** are safer than granting wildcards or broad ClusterRoleBindings across teams.
- **NetworkPolicy grants access via the union of allow rules**; multi-team isolation needs ingress/egress design, label governance, and positive/negative traffic tests.
- **StorageClasses/PVs are cluster-scoped while PVCs are namespaced**; RBAC `create PVC` does not restrict classes, and `requests.storage` quota does not measure actual bytes written.
- **PVC reclaim policies, snapshots, backups, encryption, and file permissions** determine whether data is truly protected, retained, or deleted per policy.
- **Server-side dry-run tests quotas without creating real volumes**, yet does not prove the CSI driver, backups, or filesystem permissions are healthy.
- **Desired-state governance:** maintain a source of truth, test against real permissions/namespaces/ports/StorageClasses, and maintain per-tenant auditing and rollbacks.

When multiple teams share a Kubernetes cluster, the goal is not merely having differently named namespaces. The goal is ensuring **who can request what via the API, who can talk to whom over the network, how much capacity they can consume, and where data lives under what lifecycle** are all defined, observed, and verified. Combining RBAC, NetworkPolicy, and storage controls aligned with your threat model—alongside quotas, admission, encryption, and controlled operations—reduces the chance that one team's misconfiguration impacts another team.
