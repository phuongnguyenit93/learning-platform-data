# Cluster Security: Protecting Infrastructure Clusters and Proving Controls Are Effective

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain what **cluster security** is; identify assets, trust boundaries, and defense layers of an infrastructure cluster, especially a **Kubernetes cluster**.
- Analyze risks across the **control plane**, **worker nodes**, **containers/workloads**, **networking**, **identity**, **secrets**, and the **software supply chain**.
- Design verifiable baselines for authentication, authorization, RBAC, admission control, Pod hardening, network segmentation, encryption, logging, and cluster operations.
- Implement controlled Kubernetes examples, understanding the limits of Pod Security Admission, NetworkPolicy, and default settings.
- Distinguish design reviews, manifests/IaC, API configurations, and **effective runtime state** to establish an evidence-based **platform assurance** conclusion.
- Build workflows for assessment, drift detection, risk treatment, exception management, and post-remediation verification.

This lesson belongs to the **Platform assurance** chapter of the `SECURITY_SECURITY_ASSURANCE` service. The goal is to evaluate **with evidence** that the system satisfies security requirements, from risk analysis and security controls through testing, auditing, and finding remediation. It focuses on Kubernetes as a representative workload orchestration cluster; the principles of assets, permissions, segmentation, change control, and evidence also apply to server clusters, distributed data processing systems, and other service platforms.

## 2. Cluster Security Concept and Scope of Responsibility

A **cluster** is a group of machines or components managed as one system to provide compute, storage, network, or service capabilities. In Kubernetes, a cluster typically comprises:

- **Control plane**: the API server, desired-state management mechanisms, scheduler, and controllers; critical configuration state is stored in `etcd` or platform-managed storage.
- **Worker nodes**: machines running kubelet, the container runtime, networking components, and workloads.
- **Workloads**: Pods, containers, Jobs, Deployments, StatefulSets, and application objects.
- **Shared services**: DNS, ingress, CNI, CSI, registries, monitoring, logging, admission webhooks, and third-party controllers.
- **External integrations**: IAM/IdP, KMS, secret managers, CI/CD, cloud APIs, external networks, and backup stores.

Cluster security reduces the likelihood of an unauthorized party **controlling the platform**, **escalating privileges**, **reading data**, **moving laterally** between workloads, or **disabling security controls**.

**Cluster assurance** asks a deeper question: *what evidence demonstrates that controls are properly applied across the entire cluster, at what time, to which targets, and what observation gaps remain?*

For instance, a Pod manifest specifying `runAsNonRoot: true` only proves what is declared in a file. Concluding that the workload complies requires verifying the Pod actually runs, admission policies are active, all related containers comply, and no legacy Pods or unscanned out-of-scope workloads remain.

### 2.1. How Cluster Security Differs from Container Security

| Scope | Typical Questions | Evidence to Collect |
|---|---|---|
| **Container image** | Does the image come from a trusted source without known dangerous components? | Digest, provenance/signature, scan results |
| **Workload runtime** | Do processes hold least privilege and avoid privileged mode? | Effective PodSpec, admission, runtime telemetry |
| **Node** | Is the host hardened, patched, with kubelet and container runtime protected? | Node baseline, versions, agent/OS evidence |
| **Control plane** | Who can alter the cluster, read Secrets, or grant new permissions? | RBAC, IAM, audit logs, API/admission config |
| **Network** | Which Pods can connect to which Pods or services? | NetworkPolicy, CNI, cloud firewalls, flow tests |
| **Cluster assurance** | Is evidence complete, fresh, target-accurate, and reproducible? | Control mapping, PASS/FAIL/UNKNOWN outcomes, findings, and remediation verification |

A cluster with clean images yet an over-privileged ServiceAccount can still be taken over. A cluster with solid RBAC that permits privileged containers on critical nodes still carries high risk.

## 3. Architecture and Trust Boundaries

```mermaid
flowchart TB
    Dev["Developers / CI-CD"] --> Reg["Registry / Artifacts"]
    Admin["Administrators / IdP"] --> API["Kubernetes API server"]
    Git["Baseline / GitOps / IaC"] --> API
    API --> State["etcd / Cluster state"]
    API --> Adm["Authentication / Authorization / Admission"]
    API --> Nodes["Worker nodes"]
    Reg --> Nodes
    subgraph Nodes["Worker nodes"]
        K["Kubelet + container runtime"]
        A["Namespace A / Payments"]
        B["Namespace B / Analytics"]
        K --> A
        K --> B
    end
    A --> Net["CNI / Network policies"]
    B --> Net
    Net --> Data["Database / Storage / External APIs"]
    API --> Logs["Audit and security evidence"]
    Nodes --> Logs
```

*Conceptual diagram*: arrows indicate management or dependency relationships; they do not imply all connections pass directly through the API server or that all components reside on one machine.

Key **trust boundaries** to evaluate:

1. **Users and automation → API server:** who authenticates, what effective permissions exist, and how are sessions and audits governed?
2. **Control plane → workers:** are node/kubelet identities, certificates, and control channels protected?
3. **Containers → nodes:** process isolation, Linux namespaces/cgroups, capabilities, volumes/`hostPath`, and container runtime access.
4. **Pods → Pods / external services:** network segmentation, workload authentication, and egress flows.
5. **Workloads → cloud APIs / secrets:** workload identity, cloud IAM permissions, and token/metadata accessibility.
6. **CI/CD and controllers → cluster:** deployment permissions, trusted images, webhook authentication, and change management.
7. **Cluster → observability systems:** are audits/metrics/logs complete, properly scoped, and protected against workload tampering/deletion?

### 3.1. Shared Responsibility in Self-Managed vs. Managed Clusters

| Layer | Self-Managed Cluster | Managed Kubernetes |
|---|---|---|
| API server/`etcd` | Ops team directly configures, protects, and patches them | Provider manages many components; customer must still check IAM, API access, auditing, and exposed options |
| Nodes | Manage OS, runtime, kubelet, patches, networking | Varies by node mode: managed nodes, self-managed nodes, or serverless carry different scopes |
| Workloads | Customer builds images, configures Pods, secrets, ServiceAccounts, and segmentation | Mostly still the customer's responsibility |
| IAM, RBAC, and admission | Configured and verified by the organization | Customer must still configure permissions and policies suited to the product |
| Evidence | Collected across control plane, nodes, workloads, and logs | Combines customer-collected data with provider-supplied logs, states, and reports |

Never assume “managed cluster” means “secure by default.” Specifically, a provider's security report does not prove the tenant's namespaces, workloads, IAM, or NetworkPolicies are correct.

## 4. Threat Modeling for Clusters

Cluster assessment must start from **assets**, **attack paths**, and **impact**. Critical assets include API credentials, workload identities, personal data, Secrets, encryption keys, audit logs, application deployment rights, and control-plane admin privileges.

| Attack Scenario | Common Misconfiguration / Weakness | Potential Impact | Controls to Inspect |
|---|---|---|---|
| Compromised deploy account | Overly broad RoleBinding granting `cluster-admin` | Modify workloads, read Secrets, grant more permissions | IdP/IAM, RBAC, token lifetime, auditing |
| Workload RCE then escalation | Privileged container, sensitive `hostPath`, broad capabilities | Node compromise, cluster resource abuse | Pod Security, runtime isolation, admission |
| Cross-namespace lateral movement | Missing network segmentation and workload auth | Access to other databases/services | CNI, NetworkPolicy, mTLS, app authorization |
| Reading Secrets via Kubernetes API | Broad `list/get/watch secrets` grants | Credential and data exposure | RBAC, Secret access, auditing, encryption at rest |
| Malicious image introduced | Uncontrolled registry/image/tag | Unauthorized code execution, data theft | Supply chain, digests, provenance, admission |
| Vulnerable outdated node | Unpatched OS/runtime/kubelet | Node compromise and workload impact | Patching/upgrades, hardening, node inventory |
| Auditing disabled or incomplete | Logging off/unshipped, inadequate retention | Unable to investigate changes or incidents | Audit config, log pipeline, retention, permissions |
| Over-privileged controller | Operator/webhook with broad ClusterRole | Multi-namespace control, policy tampering | Controller inventory, RBAC, images, webhook security |

**Severity** depends on whether workloads handle sensitive data, face the Internet, can alter the control plane, and have compensating controls. Risk cannot be ranked solely by counting failed rules.

## 5. Protecting the Control Plane

The control plane makes cluster management decisions. A principal able to create privileged workloads, edit RBAC, or alter admission policies can impact many workloads simultaneously.

### 5.1. Kubernetes API Server

Requirements to review:

- **Restrict API exposure** per architecture: private endpoints, approved admin CIDRs, firewalls, and identity-aware access layers; if public, apply appropriate protections.
- **Identity authentication** via supported mechanisms such as OIDC/enterprise IdP and short-lived credentials; limit static credentials and avoid sharing kubeconfigs.
- **Authorization** using RBAC or equivalent, denying unnecessary rights.
- **TLS** and proper certificate lifecycle: certificate verification, rotation, expiration checks, and key access limits.
- **Audit logging** with an appropriate policy tracking changes to RBAC, Secrets, admission, workloads, and admin actions; minimize recording sensitive data unnecessarily.
- **Admission controls** to inspect or reject risky objects before persistence.
- **Control-plane availability** and backup/recovery, since losing control impairs defense and remediation.

HTTPS on an API endpoint alone does not secure the cluster if users hold over-privileged kubeconfigs or long-lived access tokens.

### 5.2. Protecting `etcd` and Cluster State

In self-managed architectures, `etcd` holds critical cluster state. Key principles:

- Do not expose `etcd` admin/peer endpoints beyond necessary scope.
- Authenticate and encrypt `etcd` channels appropriately for the architecture.
- Restrict identities allowed to read/write `etcd` data and backup files.
- Protect sensitive data **at rest** via mechanisms supported by Kubernetes/the provider; for Kubernetes Secrets, inspect actual encryption-at-rest configuration rather than assuming it is enabled.
- Manage encryption keys, backups, restore testing, retention, and snapshot access.

**Note:** Base64 in a Secret manifest is representation encoding, not encryption. KMS or encryption at rest does not by itself restrict principals authorized to read Secrets via the API. Combine them with **RBAC** and access-path controls.

### 5.3. Controllers and Admission Webhooks

Schedulers/controllers, custom operators, and admission webhooks often can modify many objects. Actions needed:

- Inspect controller RBAC and identities, especially ClusterRoles spanning namespaces.
- Manage operator/webhook image sources, patches, and dependencies.
- Monitor changes to `ValidatingWebhookConfiguration`, `MutatingWebhookConfiguration`, CRDs, and admission policies.
- Protect webhook TLS/service endpoints and define failure behavior aligned with risk and availability goals.
- Test admission rules before broad rollout to avoid breaking valid workloads.

For managed clusters, certain control-plane settings are provider-controlled; evidence must distinguish what customer APIs observe from what rests on provider commitments.

## 6. Identity, Authentication, and RBAC

### 6.1. Least-Privilege Rules

In Kubernetes, **Role** and **RoleBinding** typically scope permissions to a namespace; **ClusterRole** can grant cluster-wide permissions or serve as a template bound within a namespace. **ClusterRoleBinding** grants permissions across the entire cluster.

Pay special attention to:

- Permissions such as `create pods`, `patch deployments`, `create rolebindings`, `escalate`, `bind`, `impersonate`, and `pods/exec` can carry severe impact depending on targets and admission policies.
- `get/list/watch secrets` directly raises credential-exposure risk.
- Do not inspect Role names alone; compute **effective permissions** across all bindings and inherited grants.
- Periodically review user accounts no longer needing access and unused ServiceAccounts.
- Separate read/audit permissions from runtime-modification or privilege-granting permissions.

### 6.2. Example Read-Only Pod Role in One Namespace

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-observer
  namespace: payments
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-binding
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: pod-observer
    namespace: payments
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

This example grants Pod read access only; it cannot read Secrets, modify workloads, or administer the cluster. However, **being assigned a Role does not mean every Pod needs an API token**. Only Pods that genuinely call the Kubernetes API need appropriate authentication; other workloads should disable automatic ServiceAccount token mounting.

Permissions for an identity can be queried if the assessor **holds impersonation rights**:

```bash
kubectl auth can-i list pods \
  --namespace payments \
  --as system:serviceaccount:payments:pod-observer

kubectl auth can-i get secrets \
  --namespace payments \
  --as system:serviceaccount:payments:pod-observer
```

Expected output for the illustrative manifest, assuming no other grants apply to the same principal: `yes` for the first, `no` for the second. `--as` (impersonation) is typically restricted to authorized principals; the tool may return `Forbidden` if the assessor lacks permission. A `no` result must also be interpreted strictly for the tested identity and scope, not extrapolated cluster-wide.

### 6.3. ServiceAccount Tokens and Workload Identity

- Avoid sharing the `default` ServiceAccount across unrelated applications.
- Set `automountServiceAccountToken: false` when the application does not need the Kubernetes API.
- If API access is needed, use dedicated identities, time-bounded tokens, and environment-appropriate audiences/scopes.
- For cloud resources, prefer platform-supported **workload identity** over long-lived access keys embedded in Pods.
- Constrain cloud identity permissions: Pod permissions can also stem from IAM outside Kubernetes; checking Kubernetes RBAC alone is insufficient.

Misbinding a ServiceAccount or cloud IAM mapping can let a Pod without any high ClusterRole read sensitive cloud data.

## 7. Protecting Worker Nodes and the Container Runtime

Nodes are a crucial boundary because multiple Pods may share a kernel and host resources. If an attacker compromises a node, they can affect workloads scheduled on it.

### 7.1. Node Hardening

- Use managed OS images with security baselines; remove unneeded services and accounts.
- Patch OS, kernel, kubelet, container runtime, and plugins using tested compatible versions.
- Restrict SSH/RDP, admin ports, metadata services, and access from untrusted networks.
- Protect the container runtime socket, kubelet configs/credentials, and node configuration files.
- Configure logging, time synchronization, node health monitoring, and out-of-band change detection.
- Enable disk/volume encryption where appropriate; protect backups and bootstrap credentials.
- Isolate workloads of very different trust levels via dedicated node pools or stronger infrastructure boundaries if risk demands.

### 7.2. Kubelet and Runtime

Kubelet receives directives to manage Pods on a node. Verify:

- Kubelet API disallows anonymous access or overly broad admin permissions outside design.
- AuthN/AuthZ and certificate rotation are configured properly for the version/platform.
- Any runtime or node read/write endpoints are restricted by network and identity.
- RuntimeClasses, sandboxing, kernel hardening, seccomp, and isolation mechanisms apply to workloads whose trust level requires them.

On managed platforms, direct access to kubelet config may be unavailable; use node pool configurations, provider APIs, responsibility documentation, and collectable test results. Any check that cannot be executed must be reported **UNKNOWN/NOT_ASSESSED** for the unverified portion, never marked PASS.

## 8. Workload Hardening and Pod Security

An exploited container can leverage kernel privileges, file write rights, or mounted tokens to expand its blast radius. Workload baselines should specify testable requirements.

| Control | Typically Expected Value | Why It Is Needed |
|---|---|---|
| Non-root | `runAsNonRoot: true` with image-compatible UID | Reduces process privilege |
| No privilege escalation | `allowPrivilegeEscalation: false` | Limits a class of escalation paths |
| Non-privileged | `privileged` disabled | Avoids very broad device/kernel rights |
| Linux capabilities | `drop: ["ALL"]`, add back only if genuinely required | Shrinks privilege surface |
| Seccomp | `RuntimeDefault` or approved profile | Restricts certain system calls |
| Filesystem | `readOnlyRootFilesystem: true` if app compatible | Limits tampering inside image filesystem |
| Host access | No arbitrary `hostNetwork`, `hostPID`, `hostIPC`, `hostPath` | Reduces host exposure |
| Kubernetes API token | `automountServiceAccountToken: false` if API unused | Reduces token theft risk |
| Image | Trusted source, pinned digest, scan/provenance | Reduces unintended artifact swaps |

### 8.1. Example Hardened Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/payments-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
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
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
```

This is a **learning template**; the image digest is a dummy value illustrating digest pinning and must be replaced with an actual built/verified artifact. The image must support running as UID 10001 and write only to permitted locations such as `/tmp`. Add appropriate security contexts or volumes if the application has other legitimate requirements after risk review.

**Do not conclude “the Pod is secure” from these fields alone.** You must also inspect service identity, network connectivity, secrets, image provenance, admission policies, and actually running Pods.

### 8.2. Admission Guardrails

Kubernetes provides **Pod Security Admission (PSA)** to apply the **privileged**, **baseline**, and **restricted** levels via namespace labels. This modern mechanism replaces PodSecurityPolicy, which was removed in Kubernetes 1.25.

Example starting with **warn** and **audit** to surface violations before blocking deployments:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments
  labels:
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

After testing compatibility and fixing violating Pods, an organization can set `pod-security.kubernetes.io/enforce: restricted` on appropriate namespaces. The modes have distinct meanings:

- **warn:** returns user-facing warnings when creating/updating related objects.
- **audit:** records evaluation annotations in the audit log as configured.
- **enforce:** rejects Pod create/update operations that violate the applied policy.

PSA rule versions can be pinned via corresponding labels (`enforce-version`, `warn-version`, `audit-version`) if stability during upgrades is needed. Do not turn on `enforce` cluster-wide before testing DaemonSets, infrastructure workloads, and exceptions requiring special rights.

PSA does not cover policies such as image digest pinning, allowed registries, cloud IAM permissions, or NetworkPolicy. Combine it with other admission/policy-as-code mechanisms when those requirements belong to the baseline.

## 9. Cluster Networking and Inter-Workload Isolation

### 9.1. North–South and East–West

- **North–south:** traffic entering the cluster from outside and leaving the cluster to external services, typically via load balancers, ingress/gateways, firewalls, and egress proxies.
- **East–west:** connections among Pods, namespaces, nodes, services, and peer clusters.

For multi-tenant or sensitive-data applications, constrain ingress/egress per a dependency map. A Pod should not freely connect to every Pod in the cluster merely because they share an operating environment.

### 9.2. Default-Deny NetworkPolicy

The example below selects all Pods in the `payments` namespace and enforces isolation for both ingress and egress:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: payments
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

This policy can break application connectivity if matching allow rules are absent. Deploy in a test environment and add required DNS, telemetry, app/database, health check, and external dependency flows before broad rollout.

Example allowing `payments-api` Pods to receive TCP/8080 only from Pods labeled `app: gateway` **in the same namespace**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-gateway-to-api
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: gateway
      ports:
        - protocol: TCP
          port: 8080
```

When multiple NetworkPolicies select the same Pod, permitted traffic is the **union** of allow rules, not the intersection of restrictions. Therefore, evaluate **all effective policies** on a Pod rather than judging from a single file.

Pay special attention to:

- NetworkPolicy takes effect only when the **CNI/network plugin** supports enforcement.
- Traffic involving `hostNetwork`, nodes, service meshes, or certain plugin features may require additional policies.
- Standard NetworkPolicy controls L3/L4 and **does not authenticate users or business authorization**.
- DNS/egress rules must match actual DNS topology (e.g., CoreDNS or NodeLocal DNS); do not copy selectors blindly.
- Multi-tenant clusters may need isolation across networking, node pools, RBAC, admission, quotas, KMS, and separate cloud accounts; a namespace **is not an absolute security boundary**.

### 9.3. Testing Blocked Cases Too

When testing, measure:

| Test Case | Flow | Expected Outcome |
|---|---|---|
| NP-01 | Approved gateway → API:8080 | Allowed |
| NP-02 | Unapproved Pod → API:8080 | Denied |
| NP-03 | API → permitted database | Allowed when appropriate egress rule exists |
| NP-04 | API → unapproved outbound destination | Denied |
| NP-05 | API → valid DNS resolver | Allowed when DNS egress is configured |
| NP-06 | Low-trust workload → sensitive workload | Denied |

Test results reflect only the **source, destination, protocol, timestamp, and cluster state at measurement time**. Combine with config snapshots, reachability analysis, flow logs, and workload privilege checks for a credible assurance conclusion.

## 10. Secrets, Storage, and Data Protection in the Cluster

Kubernetes Secrets may hold sensitive credentials; cluster storage may include PersistentVolumes, snapshots, and backups. Security assurance must evaluate both **data governance policies** and current state.

### 10.1. Principles for Handling Secrets

- Never commit secret values to Git, container images, unprotected ConfigMaps, or logs.
- Use an appropriate secret manager/KMS and revocable provisioning mechanisms; verify secret-read permissions bind to the exact workload identity.
- When using Kubernetes Secrets, verify encryption at rest per provider/cluster settings and **effective RBAC**.
- Configure minimal read scope; avoid auto-mounting API tokens into Pods that do not need them.
- Establish rotation, revocation, and incident-response workflows for suspected secret exposure.
- Avoid capturing secret contents in scan evidence. Use only metadata, permissions, encryption status, or minimal necessary verification evidence.

### 10.2. Storage, Volumes, and Backups

- Control namespaces, StorageClasses, mount permissions, snapshots, and PVC access rights.
- Prevent Pods from mounting sensitive host paths (`hostPath`) unless justified with approved compensating controls.
- Verify storage encryption, backups, restore permissions, and recoverability for critical data.
- Address **data remanence**, deletion mechanisms, retention policies, and snapshot/backup permissions.
- Remember workloads can read data through applications/DBs even when volumes are encrypted; encryption at rest does not replace authorization.

## 11. Supply Chain, Lifecycle, and Recoverability

### 11.1. From Source Code to Running Pod

A pipeline needs checkpoints:

```mermaid
flowchart LR
    A["Source / Pull request"] --> B["Build & dependency checks"]
    B --> C["Image scan + provenance"]
    C --> D["Approved registry & immutable digest"]
    D --> E["Admission policy"]
    E --> F["Cluster / Runtime verification"]
    F --> G["Inventory + drift monitoring"]
    G --> H["Findings / remediation"]
```

Relevant evidence may include commit, build ID, SBOM where appropriate, digest, vulnerability scan results, signature/provenance, and actual running image digest. Scanning images at build time does not prove runtime has updated or that no new vulnerabilities emerged.

### 11.2. Cluster Upgrades and Vulnerability Management

Inventory versions of the control plane, nodes, CNI, CSI, ingress controllers, operators, and add-ons. When patches arrive:

1. Assess CVEs, exposure, and component impact.
2. Check version compatibility and rollback options.
3. Upgrade in platform-appropriate sequence, minimizing availability loss.
4. Verify post-deployment: node readiness, workload health, network policies, admission, and auditing.
5. Update inventory, evidence, and remaining findings.

For managed control planes, much information comes via provider APIs or reports; state observability limitations explicitly.

### 11.3. Backup and Recovery

Tests must cover restoring cluster state via supported methods, workload secrets, network configs, RBAC, and policies. A successful backup creation job does not equate to successful recovery; run **restore drills** in controlled environments and record recovery time and integrity results.

## 12. From Risk → Security Controls → Assurance Evidence

To avoid disjointed checklist audits, tie each rule to a **security objective**, risk rationale, applicability scope, and verification check.

| Control ID | Objective | Baseline / Criteria | Expected Evidence |
|---|---|---|---|
| CL-AUTH-01 | Restrict cluster-modification rights | No unapproved principal holds `cluster-admin` | Effective RBAC/IAM, binding inventory, approvals, and audit |
| CL-API-02 | Protect control-plane endpoints | API accessed per network/identity policy | Endpoint settings, ingress controls, authorized access tests |
| CL-NODE-03 | Reduce node risk | Nodes meet OS/runtime baseline and patch windows | Node images/versions, agent scans, upgrade records |
| CL-POD-04 | Restrict workload privileges | No privileged mode; no escalation; seccomp per standard | Effective PodSpec, admission results, runtime inventory |
| CL-NET-05 | Prevent lateral movement | Only approved flows pass via CNI/policies | Cluster-wide NetworkPolicies, plugin config, flow tests |
| CL-DATA-06 | Protect Secrets | Minimal read rights, encryption at rest if required | RBAC, provider config, key metadata, audit |
| CL-LOG-07 | Track sensitive changes | Audit logs present and delivered to storage on time | Pipeline health, event tests, retention config |
| CL-SUP-08 | Run only approved artifacts | Images match digest/provenance policy | Registry metadata, admission logs, runtime `imageID`s |

Every rule needs an **owner**, **severity**, **N/A criteria**, **baseline version**, and risk-based **frequency**.

### 12.1. What Does a Piece of Evidence Prove?

Distinguish four layers:

1. **Design evidence**: approved baselines, threat models, access rules.
2. **Declared evidence**: Git/IaC, manifests, policy-as-code.
3. **Deployed evidence**: cluster API showing objects and components exist.
4. **Effective/runtime evidence**: running Pods/nodes, effective permissions, observed network reachability, and audits.

Evidence from earlier layers is necessary but never replaces later layers. For instance, reverting to a valid Deployment manifest does not prove legacy Pods with dangerous privileges have been replaced.

### 12.2. Assessment Statuses

| Status | Meaning |
|---|---|
| `PASS` | Control satisfied within inspected scope at collection time |
| `FAIL` | Evidence confirms violation of an applicable rule |
| `UNKNOWN / NOT_ASSESSED` | Insufficient reliable data or inspection source inactive |
| `NOT_APPLICABLE` | Rule does not apply, with clear rationale and scope |
| `EXCEPTION_APPROVED` | Deviation exists under time-bounded risk approval |
| `PENDING_ROLLOUT` | Within an approved change window; recheck upon completion |

An approved exception must not be turned into PASS. A failing or under-privileged inspection tool must never be inferred as PASS.

## 13. Practical Cluster Security Assessment Workflow

### 13.1. Step 1 — Inventory and Classification

Identify cluster ID, environment, owner, provider/region, control-plane version, node pools, namespaces, workloads, service accounts, network plugins, operators, and critical data/Secrets sources. Reconcile inventory against cloud APIs, cluster APIs, and deployment systems to spot unmanaged assets.

### 13.2. Step 2 — Select Baseline and Applicability Criteria

Combine threat models, configuration standards, and organizational policies. Reference **CIS Kubernetes Benchmarks** matching version/platform, Kubernetes hardening guides, provider docs, and NIST SP 800-190 (*Application Container Security Guide*). Do not mechanically apply benchmarks to managed components customers cannot configure.

### 13.3. Step 3 — Pre-Deployment Checks

- Lint schemas, validate manifests/IaC, policy-as-code, and hardening controls.
- Scan repositories for exposed secrets; verify image digests/provenance per policy.
- Inspect new RBAC, ClusterRoleBindings, and controllers authorized to modify admission.
- Test policies using both compliant and violating samples; verify application compatibility.
- Record commit, baseline version, rule version, and CI results.

### 13.4. Step 4 — Collect Cluster State

Read-only commands for authorized personnel, suitable for lab environments:

```bash
kubectl get nodes -o wide
kubectl get namespaces --show-labels
kubectl get serviceaccounts -A
kubectl get rolebindings -A
kubectl get clusterrolebindings
kubectl get networkpolicies -A
kubectl get pods -A -o wide
```

These commands show inventory and partial configuration. They alone cannot establish effective RBAC, enforced seccomp, or whether network policies genuinely block traffic.

To inspect a specific Deployment:

```bash
kubectl -n payments get deployment payments-api -o yaml
kubectl -n payments get pods -l app=payments-api -o json
```

Inspect actual running Pods, including legacy Pods during rolling updates and all related containers. Save only extracted fields needed for evaluation; metadata or environment variables may hold sensitive information.

### 13.5. Step 5 — Analyze Effectiveness and Run Controlled Tests

- **RBAC:** verify permissions per user/ServiceAccount and scope; account for all bindings, Roles/ClusterRoles, and cloud IAM permissions.
- **Pod security:** verify admission, running PodSpecs, and runtime signals.
- **Networking:** verify CNI policy support, all overlapping NetworkPolicies, cloud firewalls, and allowed/denied flows.
- **Secrets:** check permissions and storage protection without extracting plaintext.
- **Auditing:** trigger a safe test change on an authorized object and trace its arrival in the pipeline as designed.
- **Nodes:** verify versions/patches, kubelet, and runtime using platform-permitted methods.

Tests must stay within authorized scope, avoid service disruption, and document source/destination/conditions. Avoid commands that mutate the cluster solely to generate “evidence” when read-only inspection or equivalent test environments suffice.

### 13.6. Step 6 — Reconcile, Respond, and Track

After assessment, link findings to owners, assets, rules, severities, recent changes, and remediation deadlines. After fixing, re-check runtime state and record **post-remediation** evidence. If a fix risks disruption, follow an approved change/exception process with time bounds and compensating controls.

## 14. Configuration Drift Detection and Continuous Monitoring

Clusters change constantly: Deployment rollouts, autoscaling, controllers updating objects, operators running ad-hoc `kubectl` edits, or competing automation. Drift detection compares **approved baseline**, **desired state in IaC/GitOps**, and **observed/effective state**.

Meaningful monitoring targets:

- New ClusterRoleBindings granting broad privileges.
- Changes to namespace Pod Security labels, admission webhooks, or rules.
- New Pods running privileged, host networking, or `hostPath` mounts.
- Creation of ServiceAccounts or workload cloud IAM with elevated privileges.
- Deleted NetworkPolicies or widened egress.
- Node images/OS drifting from baseline or lagging patches.
- API auditing disabled, dropped log lines, or secret storage losing required protection.

**Event-driven detection** enables early reaction to API audit/CI-CD events; **periodic reconciliation** catches missed events and re-checks full inventory. Even when a GitOps controller reports “in sync,” evaluate whether desired state still meets policy and check assets managed outside GitOps.

### 14.1. Avoiding False Positives

- Pod IPs, Pod UIDs, `resourceVersion`, autoscaled replicas, and auto-generated runtime fields legitimately vary.
- Admission defaulting may inject fields absent from source YAML.
- During approved rollouts, old and new Pods coexist temporarily.
- Not every namespace needs an identical baseline; infrastructure workloads may hold approved exceptions.

Checks must compare **security semantics**, not raw text diffs. Each exception must tie to a rule/asset, rationale, risk owner, expiration date, and closure plan.

## 15. Sample Cluster Assurance Evidence Record

An **illustrative** result record, not a real cluster check:

```yaml
assessment_id: CLUSTER-ASMT-2026-011
cluster_id: production-k8s-cluster
environment: production
scope:
  namespace: payments
  workload: payments-api
  container: api
baseline_id: PLATFORM-CLUSTER-2026-01
rule_id: CL-POD-04
requirement: "Workload must not allow privilege escalation"
expected:
  allowPrivilegeEscalation: false
observed:
  allowPrivilegeEscalation: false
status: PASS
observed_at: "2026-11-28T04:00:00Z"
collector: "cluster-assurance-scanner/1.2"
evidence_ref: "evidence://cluster/CLUSTER-ASMT-2026-011"
owner: platform-security
```

In real systems, add authoritative cluster UID/identifiers, Pod UID, rule version, collection method, collector permissions, applicability logic, and change/ticket links. When a conclusion covers multiple replicas, verify **every in-scope Pod**, rather than extrapolating from a single convenient Pod.

### 15.1. Evidence Quality Criteria

| Criterion | Question to Answer |
|---|---|
| **Accurate identity** | Are cluster ID, namespace, workload, and Pod/node IDs explicit? |
| **Sufficient coverage** | Were inventory, old rollouts, non-GitOps Pods, and node pools reconciled? |
| **Timeliness** | When was data collected, what is its lag, and is it still valid for runtime? |
| **Sound method** | Did we verify declared state, deployed state, or effective behavior? |
| **Correct rule** | Are baseline version, rule ID, N/A conditions, and exceptions recorded? |
| **Reproducibility** | Are collector version, commands/queries, policies, parameters, and sources recorded? |
| **Integrity** | Are edit/delete access controls, checksums/signatures if needed, and audit trails in place? |
| **Actionable closure** | Are owner, SLA, before/after evidence, and appropriate independent verification recorded? |

## 16. Metrics for Tracking Platform Assurance

| Metric | Meaning | Misinterpretation Risk |
|---|---|---|
| Cluster inventory coverage | Inventoried clusters with owner and baseline / total in-scope clusters | Unmanaged clusters dropped from denominator |
| Workload assessment coverage | Target workloads successfully assessed / total workloads needing assessment | Counting collector errors as PASS |
| Privileged workload rate | Share of workloads with special privileges, broken down by exceptions/risk | Failing to distinguish approved infrastructure workloads |
| Excessive permission findings | Identities holding privileges exceeding baseline | Inspecting a single Role while missing inherited grants and cloud IAM |
| Network isolation coverage | Share of workloads/namespaces with verified effective isolation | Counting NetworkPolicy existence as sufficient |
| Drift detection latency | Time from impactful drift to detection | Using ticket creation time instead of drift time |
| Time to verified remediation | From detection to confirmed fix and passing recheck | Closing tickets before workloads roll over |
| Evidence freshness | Time from latest measurement to reporting time | Presenting stale numbers as current state |
| Exception aging | Open/overdue exceptions, by control and severity | Treating approved exceptions as PASS |

For example, a system has 120 in-scope workloads, yet the collector succeeds on only 96 and finds 9 FAILs. Accurate reporting: **80% assessment coverage** and **9/96 assessed workloads FAIL**, while explicitly noting 24 unassessed workloads. Never claim “92.5% of the cluster is secure” while collection gaps remain.

## 17. Case Study: ServiceAccount Permissions Leading to Blast-Radius Expansion

**Scenario:** An API in the `payments` namespace is exploited via an application vulnerability. The API Pod holds a Kubernetes API token and its ServiceAccount was inadvertently bound via an overly broad ClusterRoleBinding. Inter-namespace NetworkPolicies are tight, yet that does not stop the application from exercising Kubernetes API permissions if the API endpoint remains reachable from the Pod.

**Hypothetical risk chain:**

```text
Untrusted input reaches application
      ↓
Application flaw enables code execution
      ↓
Access to ServiceAccount token inside Pod
      ↓
Kubernetes API authenticates ServiceAccount
      ↓
Overly broad RBAC allows reading/modifying sensitive resources
      ↓
Impact expands to workloads and data outside the original API scope
```

This is a risk-analysis model, not an exploitation guide. Points to check:

1. Does the application genuinely need to call the Kubernetes API? If not, disable auto-mounting tokens.
2. If needed, does the ServiceAccount hold least privilege and an appropriate token?
3. Which RoleBindings/ClusterRoleBindings grant access, and do any permit privilege escalation or workload modification?
4. Do NetworkPolicies and firewalls protect administrative channels while permitting legitimate business flows?
5. Does API auditing capture ServiceAccount usage and RBAC/workload changes?
6. Is there an audit trail of anomalous changes and ability to determine blast radius?

### 17.1. Remediation and Verification Plan

- Revoke or narrow excessive ServiceAccount permissions per approved playbook; if token exposure is suspected, follow credential revocation/rotation workflows.
- Patch the application vulnerability, strengthen input validation, and monitor runtime.
- Separate application identities from cluster-management automation identities.
- Add policy/gates detecting risky ClusterRoleBindings and workloads mounting unnecessary tokens.
- Verify from runtime: new Pods run with the right ServiceAccount, proper token handling, and effective RBAC no longer exceeds baseline.
- Retain before/after logs and evidence; check whether any unauthorized API changes occurred during the exposure window.

Fixing a NetworkPolicy does not close the risk if ServiceAccount permissions remain broad; likewise, fixing RBAC is insufficient if the application vulnerability and exposed credentials persist.

## 18. Applied Exercise

An enterprise operates two Kubernetes clusters: `prod-a` running customer-data applications and `dev-b` for testing. An assessment finds:

| Finding | Observation |
|---|---|
| A | In `prod-a`, a ClusterRoleBinding grants `cluster-admin` to a long-unused CI/CD account |
| B | Payment-processing namespace has a privileged Pod with a `hostPath` mount and no exception |
| C | Namespace has a `default-deny` NetworkPolicy, yet another policy allows connections from all Pods |
| D | Managed cluster reports compliant kubelet version; no agent data on serverless nodes |
| E | Container image is digest-pinned in Git, yet some production Pods still run an old image after rollout |
| F | Audit collector lost connectivity for 36 hours; dashboard still shows cluster status PASS |

**Tasks:**

1. For A–F, identify the **control**, **risk level**, **data sources to inspect**, and **assessment status** (`PASS`/`FAIL`/`UNKNOWN`/exception if appropriate).
2. Write three baseline rules with IDs, applicability scope, expected values, verification methods, and owners.
3. Design a test matrix for Pod Security, RBAC, and network segmentation covering both **allowed** and **must-be-blocked** cases.
4. Create a sample finding record with asset ID, observed, expected, source, timestamp, baseline version, remediation action, and closure evidence.
5. Propose how to reduce CI/CD privileges while keeping deployments working; specify how to separate deploy accounts from platform admin accounts.
6. Propose coverage metrics that avoid masking unscanned Pods and audit-collector outage periods.

**Self-check hints:**

- **A:** overly broad privileges; verify effective RBAC and account owner; if unused, revoke appropriately.
- **B:** potentially critical FAIL; inspect actual Pod and privilege escalation via `hostPath`.
- **C:** NetworkPolicies apply via union of allowed flows; inspect the entire policy set before concluding isolation.
- **D:** provider responsibility scope and observation limits must be documented. Do not assume nodes are secure solely due to lack of direct inspection rights.
- **E:** verify all running Pods, rollout status, `imageID`/digest, and deployment window. May be `PENDING_ROLLOUT` or `FAIL` depending on approved conditions.
- **F:** this is an assessment gap; restore the audit pipeline and re-evaluate missed events. Appropriate status for the unobserved interval is `UNKNOWN`.

The exercise is complete when the learner articulates **policy**, **runtime verification method**, **evidence**, **owner**, **remediation deadline**, and **finding closure criteria** for each critical risk.

## 19. Common Mistakes and How to Avoid Them

1. **Trusting only Git configurations:** Pods, ServiceAccounts, or controllers can be changed out of band; inspect runtime and audits.
2. **Equating namespaces with strong isolation boundaries:** evaluate networking, IAM, nodes, storage, and plugins.
3. **Counting NetworkPolicies alone:** prove plugin enforcement and that effective flows match the baseline.
4. **Banning only `privileged` containers:** check `hostPath`, `hostNetwork`, ServiceAccount tokens, capabilities, seccomp, and image provenance.
5. **Assuming managed clusters automatically PASS:** many risks belong to the tenant, and some controls rely on provider evidence.
6. **Ignoring inherited permissions:** a Role looks minimal while bindings/ClusterRoles or cloud IAM grant broad rights.
7. **Treating Base64 Secrets as encrypted:** enforce proper encryption at rest, RBAC, and external access controls.
8. **Not monitoring the audit pipeline:** absence of logs does not mean absence of violations.
9. **Closing findings on manifest merge:** recheck actual workloads, nodes, and relevant network paths.
10. **Enforcing strict new policies across everything without testing:** can cause outages, especially for DNS, DaemonSets, controllers, and health probes.
11. **Marking PASS on scanner errors:** read-permission loss, timeouts, or missing inventory must become UNKNOWN.
12. **Leaving exceptions out of review cycles:** expired exceptions let risk linger unreported.

## 20. Conclusion

**Cluster security** requires interconnected protection layers from identity/control plane, nodes, Pods, and supply chain through networking, Secrets, logging, and operational procedures. Within a **Platform assurance** program, the task does not end with configuring those layers; one must **evaluate with evidence** that security controls satisfy applicable security objectives.

A trustworthy conclusion always answers: **which cluster/workloads**, **which risks and baseline**, **which checks**, **when actual data was collected**, **what the result status and limitations are**, and **who owns treating deviations**. Only by connecting pre-deployment checks, runtime observation, auditing, and verified remediation can an organization sustain continuous security assurance in development and operations.
