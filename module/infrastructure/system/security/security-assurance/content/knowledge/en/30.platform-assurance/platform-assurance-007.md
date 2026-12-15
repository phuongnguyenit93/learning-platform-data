# Orchestration Policy in Platform Assurance

## 1. What Is Orchestration Policy and Why Does It Need Assurance?

In a workload orchestration platform, systems such as Kubernetes automatically schedule, instantiate, replace, scale, and connect workloads. This automation enables operations at scale, yet also means a minor change to a policy, namespace, role, or template can impact many services. A container running as root, an overly privileged service account, or a namespace lacking network restrictions can become a lateral-spread path across the cluster.

**Orchestration policy** is the set of rules defining *who may deploy what, where, under which conditions, what they may connect to and access, and how the system handles violating changes*. Policy can be enforced at multiple points: CI/CD, API admission, authorization mechanisms, network data plane, scheduler, node runtime, and monitoring tooling.

For the **SECURITY_SECURITY_ASSURANCE** module under **Platform assurance**, the objective goes beyond “the policy engine is enabled.” Learners must know how to design and **evaluate with evidence** that the platform satisfies security objectives—from risk analysis, requirement and security-control definition, implementation, and testing through auditing, finding remediation, and continuous monitoring.

For example, the requirement *“Production application workloads must not run privileged containers”* demands more than a YAML snippet containing `privileged: false`. You must prove:

1. The control applies to the right namespaces, clusters, API resources, and deployment paths.
2. An enforcement/denial mechanism rejects workloads requesting `privileged: true`.
3. Running workloads have no unauthorized exceptions or privilege elevation via other paths.
4. Policies, engine configuration, and test results have evidence tied to timestamp, version, and asset.

**Orchestration policy assurance** is the process of proving those conditions and detecting when state changes. The mere existence of a policy object must never be interpreted as proof that all workloads comply.

### Learning Outcomes

After this lesson, learners will be able to:

- Identify critical policy layers of an orchestration platform and each layer's responsibilities.
- Design baselines and verification criteria for admission, workload security, RBAC, network isolation, scheduling, and rollouts.
- Distinguish **declared policy**, **effective policy**, and **actual behavior** when workloads deploy.
- Collect reproducible evidence, handle `PASS`/`FAIL`/`INCONCLUSIVE`, and track configuration drift.
- Evaluate exceptions, `audit`/`warn`-mode policies, and risks of fail-open vs. fail-closed behavior.

## 2. Scope: It Is Not Only Kubernetes Admission Policy

An orchestration platform typically spans the **control plane**, **data plane**, node infrastructure, identity systems, and deployment pipelines. Kubernetes serves as the running example throughout this lesson; similar principles apply to other orchestration platforms once mapped accurately to each product's policy capabilities.

| Component | Responsibility | Example Policies to Evaluate |
|---|---|---|
| **CI/CD and GitOps** | Prepare manifests and apply desired state to the cluster | Policy-as-code, image/digest checks, reviews/approvals |
| **API authorization** | Decide which identities can operate on which API resources | RBAC, service accounts, impersonation, admin rights |
| **Admission** | Validate/mutate objects before Kubernetes persists/applies them | Pod Security Admission, ValidatingAdmissionPolicy, admission webhooks |
| **Scheduling** | Select valid nodes and allocate placement | Node selectors/affinity, taints/tolerations, topology, priorities |
| **Workload runtime** | Run containers with constrained privileges and resources | Security context, seccomp, capabilities, runtime policy |
| **Network data plane** | Allow/block traffic among Pods, namespaces, and external networks | NetworkPolicy/CNI policy, ingress, egress, mesh policy |
| **Secrets/identity** | Provide identities and secrets to workloads | ServiceAccounts, secret volumes, workload identity, secret rotation |
| **Observability and auditing** | Record policy decisions, changes, drift, and anomalies | Kubernetes audit logs, policy reports, alerts, findings |

**Responsibility boundaries must be explicit.** With managed Kubernetes, a cloud provider may manage part of the control plane, while the customer remains responsible for configuring RBAC, namespaces, workloads, network policies, admission, and customer-controlled resources. With self-managed clusters, you must also inspect `kube-apiserver`, `etcd`, controllers, nodes/kubelet, CNI, runtime, and backup mechanisms. Never infer from a cloud provider's compliance report that all customer-side tenant policies are implemented.

Orchestration policies also do not replace security controls outside the cluster. Cloud/VPC firewalls, cloud IAM, registry protections, encryption keys, host hardening, and monitoring can still determine whether a control is effective in practice.

## 3. Threats and Security Objectives

Policies must be chosen from measurable threats and security objectives rather than applying the same rule set to every workload.

| Risk Scenario | Objective | Policies and Evidence Needed |
|---|---|---|
| Containers granted root/privileged or unnecessary host namespaces | Reduce container escape and host-interference risk | Pod Security Standards, admission denials, runtime security contexts |
| Service accounts overly broad in creating Pods, reading secrets, or editing roles | Block API-based privilege escalation | RBAC, binding inventory, effective-permission checks via representative identity |
| Workloads move laterally to unrelated services/data | Reduce lateral movement | NetworkPolicy, CNI enforcement, connectivity tests |
| Unverified-origin images deployed | Reduce supply-chain compromise risk | Registry allowlists, digest/signature/attestation policies, deploy verification |
| Confidential Pods scheduled on nodes shared with untrusted workloads | Isolate by sensitivity tier | Placement policies, protected node labels, taints/tolerations, node isolation |
| Deployments lack resource limits, exhausting nodes | Protect availability | LimitRange/ResourceQuota, requests/limits, quota usage, load tests |
| Admission webhook goes down or is bypassed | Maintain enforcement and deployment availability | Webhook config, `failurePolicy`, availability, alerts, negative tests |
| Policies modified outside Git or exceptions linger past expiry | Limit configuration drift | API auditing, GitOps reconciliation, policy diffs, exception register |
| Over-privileged controller or CRD spawns workloads via another path | Prevent indirect controller bypasses | API resource scope, controller permissions, generated PodSpecs, runtime inventory |

For example, for a production payments service, objective **PLAT-ORCH-01** might state: “All application Pods in the `payments` namespace must be evaluated under Pod Security Standards Restricted level, barring time-bounded exceptions approved through the formal workflow.” That is a *control statement*. Whether Restricted fits every system component depends on design and workload compatibility.

## 4. Policy Layers and Defense in Depth

No single policy layer secures the entire platform. A clean configuration in CI may never reach production if an administrator deploys directly via the API; a webhook rejecting new Pods cannot fix non-compliant Pods created beforehand.

```mermaid
flowchart LR
    A["Risk + security requirements"] --> B["Policy baseline<br/>versioned & approved"]
    B --> C["Git/IaC + CI policy checks"]
    C --> D["API authentication<br/>+ RBAC authorization"]
    D --> E["Admission policies<br/>validate / deny / mutate"]
    E --> F["Scheduler + node runtime<br/>+ network enforcement"]
    F --> G["Runtime evidence<br/>+ audit events"]
    G --> H{"Meets control?"}
    H -->|"Yes"| I["PASS, monitor drift"]
    H -->|"No / missing data"| J["Finding / Inconclusive<br/>remediate and retest"]
    J --> B
```

Distinguish three layers of evidence:

- **Declared:** what do repositories, policy templates, Helm charts/Kustomize, namespace configs, and baseline docs define?
- **Effective:** which policy objects are applied to which clusters, with which selectors/namespaces, in `enforce` or `audit` mode, with active webhooks and CNI rule support?
- **Behavioral:** are violating workload requests rejected? Do created Pods actually have compliant security contexts? Are forbidden network flows actually blocked?

**Principle:** the presence of a mechanism in a cluster is insufficient to conclude a control passes. `audit` or `warn` alone typically detects and notifies on violations without necessarily **blocking** non-compliant workloads from being created. Moreover, admission controls executed on object create/update may leave pre-existing objects untouched. Runtime state and deployment history must also be measured.

## 5. Designing a Verifiable Orchestration Policy Baseline

Baselines should be organized by environment and workload tier such as `prod-app`, `prod-system`, `sandbox`, `batch`, or `sensitive-data`. A policy suited to standard application Pods may not fit a CNI, CSI driver, node agent, or host-privileged component; govern exceptions rather than disabling policies cluster-wide.

| Control ID | Example Criteria | Targets and Checks |
|---|---|---|
| `ORCH-01 Admission enforcement` | Production namespaces enforce approved Pod Security level in blocking mode | Namespace labels/configs; test creating a violating Pod in a safe test scope |
| `ORCH-02 Workload privilege` | App containers are non-privileged, block escalation, avoid arbitrary host namespaces | Actual templates/PodSpecs; admission tests |
| `ORCH-03 Image trust` | Production workloads deploy only images from allowed sources with verified digests/signatures per policy | Registry/digests, admission results, provenance/attestation |
| `ORCH-04 API least privilege` | App ServiceAccounts hold only needed Kubernetes API permissions | Roles/RoleBindings/ClusterRoleBindings; effective-permission review |
| `ORCH-05 Network isolation` | Ingress/egress flows follow approved source/destination allowlists | NetworkPolicy/CNI, Pod/namespace labels, connectivity tests |
| `ORCH-06 Resource governance` | Each workload sets appropriate requests/limits; quotas apply per namespace | LimitRange, ResourceQuota, PodSpec, usage observations |
| `ORCH-07 Scheduling isolation` | Sensitive workloads run on approved node pools; placement constraints cannot be arbitrarily altered | Node/Pod affinity, node labels, admission, actual node list |
| `ORCH-08 Secret and identity` | Workloads receive no API token unless needed; no secrets in images/manifests; workload identity properly scoped | ServiceAccounts, automount settings, secret usage, IAM/federation config |
| `ORCH-09 Policy continuity` | Policy engine stays healthy; admission failures generate alerts with approved handling | Webhook availability/`failurePolicy`, auditing, monitoring, and tests |
| `ORCH-10 Change and exception` | Policy changes go through review; exceptions carry owner, rationale, scope, and expiry | Git history, approvals, admission exceptions, findings, and retests |

An illustrative control specification record:

```yaml
control_id: ORCH-01
baseline_version: platform-prod-v3
claim: "Production application namespaces enforce approved pod-security restrictions"
scope:
  cluster_class: production
  namespaces:
    - payments
    - orders
expected:
  enforcement_mode: enforce
  minimum_profile: restricted
evidence_methods:
  - "Read namespace pod-security admission labels"
  - "Test admission with an intentionally non-compliant pod in a safe test scope"
  - "Inspect existing workload security contexts"
owner: platform-security
review_cycle: "After policy changes and on a risk-based schedule"
```

This is a **control specification** sample, not compliance evidence. In actual assessments, record cluster ID, UTC timestamp, raw data, collection tool, test results, and scope limits.

## 6. Kubernetes Admission: Identifying Policies That Actually Block

Kubernetes runs multiple processing stages before storing an API object:

1. **Authentication** identifies the calling principal.
2. **Authorization** checks whether that principal has permission for the API action, typically via RBAC.
3. **Admission** can mutate, validate, or reject the request depending on configured mechanisms.
4. Once persisted, controllers and the scheduler turn desired state into actual Pods. Runtime and network data planes enforce corresponding constraints.

Exact ordering and admission mechanisms depend on cluster version and configuration. Tools such as **Pod Security Admission (PSA)**, **ValidatingAdmissionPolicy** (CEL-based, API/version-dependent), and admission webhooks like Gatekeeper, Kyverno, or others differ in capabilities, object selection rules, and enforcement modes. Consult documentation for your exact deployed version rather than assuming tools behave identically.

### 6.1. Pod Security Standards and Pod Security Admission

Pod Security Standards (PSS) define the **Privileged**, **Baseline**, and **Restricted** levels. Pod Security Admission supports **enforce**, **audit**, and **warn** modes; `audit`/`warn` do not block violating requests.

Example application namespace starting with Baseline enforcement while tracking Restricted readiness:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

In this illustrative config, **enforce Baseline** does not equal **enforce Restricted**. If the control requires `Restricted` while the actual value is `baseline`, evaluate that criterion as `FAIL`, even if `audit` and `warn` are set to `restricted`.

When moving to Restricted, inspect PodSpecs, init/ephemeral containers, controller templates, specialized system components, and deployment environments. You can pin PSS rule versions via supported version labels to avoid unexpected behavior changes during Kubernetes upgrades, using real cluster-compatible versions. Never copy illustrative version strings blindly into production.

**Important limits:** PSA focuses on Pod-level fields; it does not replace image signature verification, least-privilege RBAC, network isolation, cloud IAM, or governance of arbitrary custom resources (CRDs). Exemptions configured at relevant levels can bypass enforcement for specific identities/namespaces/runtime classes and must be inventoried. Pods running prior to policy activation are not automatically modified.

### 6.2. Admission Webhooks: Fail-Open vs. Fail-Closed

For validating admission webhooks, `failurePolicy` governs how the API server handles certain webhook invocation errors such as timeouts or unreachable backends; it is not a blanket flag deciding every “deny.” At a high level:

- **Fail-closed** (typically `Fail`): when the webhook cannot process a request, matching requests in webhook scope are rejected. Safer against bypass, yet can block deployments/recovery if the backend fails.
- **Fail-open** (typically `Ignore`): certain webhook invocation failures are ignored, preserving API availability yet potentially letting violating resources slip through without compensating controls.

Base the choice on risk, resource type, policy criticality, webhook high availability, and recovery procedures. Beyond `failurePolicy`, inspect `namespaceSelector`, `objectSelector`, matched API/operation rules, timeouts, TLS certificates, webhook services, and backend health. A policy with flawless rules whose selector excludes all production namespaces will not enforce as intended.

For policy engines, prove **which rules are loaded, in which mode they run, and whether bypass paths exist**. Allow/deny decisions should emit audit events or reports with restricted access, since logs can expose sensitive namespace names, identities, and workloads.

## 7. Workload Security Policy: From Manifest to Pod Runtime

The example below illustrates hardening settings in a `Deployment`. This is a learning example; adjust images/ports and resources to real apps, and production baselines may require pinning images by verified digest.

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
          image: registry.example.internal/payments-api:1.2.3
          securityContext:
            allowPrivilegeEscalation: false
            privileged: false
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
```

Points to explain when evaluating:

- `runAsNonRoot` and `runAsUser` express non-root intent; verify the image, entrypoint, and filesystem permissions support that account.
- `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, and `seccompProfile` reduce attack surface. They do not turn a container into an absolute security sandbox.
- `readOnlyRootFilesystem: true` may require a controlled temporary volume for writable paths; PSS Restricted itself does not mandate this field for every workload.
- `automountServiceAccountToken: false` avoids auto-mounting Kubernetes API tokens when the app does not call the API. For workloads needing the API or workload identity, design appropriate permissions, token lifetimes, and provisioning.
- Requests/limits stabilize resources yet do not guarantee resilience without replicas, topology spread, and load testing.
- The tag-pinned image here is solely for structural illustration; if a control mandates **immutable digests and provenance verification**, supply the exact digest and gather image-trust policy evidence.

**What must be proven:** a Deployment template in Git is not enough. Controllers may still manage replicas from another revision; mutating webhooks can alter PodSpecs; runtimes and nodes may behave differently than intended. Collect both templates **and actual running Pods**, comparing revisions and admission outcomes.

## 8. RBAC and Workload Identity in Orchestration Policy

RBAC governs Kubernetes API permissions by subject, role, and binding. Rights such as creating Pods, editing role bindings, reading secrets, updating workloads, or impersonating service accounts can chain into privilege-escalation paths. Policy assurance should evaluate **effective permissions of an identity**, both direct roles and indirect capabilities.

Example of a Role granting Pod read-only access within a specific namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-status-reader
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-status-reader-binding
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: diagnostics
    namespace: payments
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-status-reader
```

This Role does not directly grant secret read access. Yet to conclude service account `diagnostics` **genuinely cannot read secrets**, inspect other RoleBindings and ClusterRoleBindings, inherited permissions, the actual running identity, impersonation capabilities, and access paths outside the Kubernetes API.

To check another subject's permissions with `kubectl auth can-i`, the caller needs corresponding **impersonate** permissions and must verify against the exact cluster/namespace. API authorization results do not replace evaluating data access through application endpoints or cloud IAM.

**Separate policy layers:** cloud workload identity (e.g., binding an object-storage role to a service account) is distinct from Kubernetes RBAC. A service account limited to `get pods` can still hold broad cloud access if a cloud role is misbound; verify both layers.

## 9. Network Orchestration Policy: Scope and Real-World Testing

Kubernetes `NetworkPolicy` describes target Pod groups and allowed ingress/egress flows. Enforcement depends on the CNI/network plugin and supported features. Creating a NetworkPolicy object **does not guarantee** packets are blocked if the data plane does not enforce it.

Example default-deny ingress and egress in the `payments` namespace:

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

This policy selects all Pods in the namespace with zero allow rules. If the CNI enforces NetworkPolicy properly, it provides a **deny-by-default** starting point. Additional allow policies can permit valid flows; because base policies are **additive on allow rules**, never judge from a single object that all network traffic is locked down. List the effective NetworkPolicy set, Pod labels, namespace selectors, ports/protocols, and CNI plugin.

**Operational impact:** default-deny egress can block DNS, telemetry, login services, databases, or cloud APIs. A safe rollout identifies required dependencies, adds allow policies for legitimate flows, tests from representative sources, and prepares rollback. Never assume DNS still works after blocking all egress.

Assurance questions include:

- Does the CNI enforce the declared policy? Do cloud firewalls, service meshes, or CNI extensions alter behavior?
- How many Pods and which namespaces do selectors actually match, and are those labels protected?
- At which Pod network layer are flows restricted? Are there node/host-network/ingress-gateway paths needing separate assessment?
- Were both negative paths (unauthorized source blocked) **and** positive paths (valid source succeeds) tested?
- Is the measured NetworkPolicy current, or modified out of band or after the last test?

NetworkPolicy does not replace encryption in transit, application-level authorization, or external network policies.

## 10. Scheduling, Tenancy, and Resource Policies

The orchestrator decides which nodes run which Pods, which services receive priority, and how resources are consumed. For multi-tenant or sensitive-data systems, these are security concerns as well.

| Policy Type | Verification Goal | Actual Evidence |
|---|---|---|
| **Node placement** | Sensitive Pods run only on approved node pools | Node affinity/selectors, node labels, Pod `spec.nodeName` |
| **Taints/tolerations** | Keep unsuitable workloads off dedicated nodes | Taints/tolerations and actual scheduling results |
| **Topology spread** | Reduce risk of single node/zone failure taking down all replicas | Topology constraints, Pod distribution, failover drills |
| **Pod priority/preemption** | Prioritize critical workloads appropriately; prevent priority abuse | `PriorityClass`, PodSpec, events, and impact tests |
| **ResourceQuota/LimitRange** | Prevent one namespace from exhausting shared resources | Quota/limit objects and usage/creation tests |
| **Node admission/labels** | Only trusted admins/controllers edit security-relevant node labels | RBAC/`NodeRestriction` or equivalent, API audit |
| **Namespace isolation** | Each tenant has proper network/RBAC/quota and secret policies | Namespace inventory, effective policies, bidirectional tests |

**Taints do not guarantee security isolation**: taints/tolerations influence scheduling, while workloads able to create Pods or add tolerations must still be constrained via admission/RBAC. If node labels force workloads onto trusted hosts, restrict who can edit labels; untrusted nodes or identities must not self-label as “secure.”

For replica and rollout policies, inspect `Deployment`, `PodDisruptionBudget`, topology, health probes, and test results. `replicas: 3` does not prove three replicas reside in three independent failure domains.

## 11. Policy-as-Code and Controlled Change Management

Policies can be authored as rules, manifests, templates, or CI checks, yet must be operated as **security artifacts with a lifecycle**:

1. **Requirements and owners:** each control has scope, risk tier, measurement criteria, and an approving owner.
2. **Version control:** store policies, engine versions, test suites, and mapping docs in controlled repositories.
3. **Pre-merge verification:** validate syntax/schemas, run unit tests for both compliant and violating cases, and simulate impact on existing workloads.
4. **Staged rollout:** use `audit`/`warn` for observation when needed, then move to `enforce` on schedule; do not leave critical policies permanently in warn-only mode while marking them compliant.
5. **Approval + rollback:** roll out per cluster/env with change ID, schedule, owner, rollback plan, and alerts on abnormal admission denials.
6. **Runtime reconciliation:** compare Git desired state against live objects, detect drift/overrides, and review out-of-band edits.
7. **Retest:** verify both that compliant workloads deploy and non-compliant ones are denied across scope.

With GitOps, a merged commit proves only that desired state was approved; verify controller sync status, applied revision, policy engine state, and runtime behavior. A cluster can temporarily drift out of sync or be edited outside Git.

### Example Policy Test Matrix

| Case | Sample Manifest / Request | Expected When Control Active | What Must Be Recorded |
|---|---|---|---|
| T01 — Positive | Non-root, non-privileged Pod with compliant security context | `ALLOW` | API status, UID/timestamp, policy revision |
| T02 — Privileged | Pod requesting `privileged: true` | `DENY` | Denial reason, identity/namespace, rule ID |
| T03 — Escalation | Pod requesting `allowPrivilegeEscalation: true` | `DENY` if disallowed by policy | Admission response and test conditions |
| T04 — Wrong namespace | Violating Pod in another production namespace | `DENY` per control scope | Proves selectors do not skip namespaces |
| T05 — Exemption | System workload with valid exception | Per approved decision | Exception ID, approver, expiry, scope |
| T06 — Engine outage | Admission backend unavailable | Per `failurePolicy` and approved risk | Events, alerts, and availability impact |
| T07 — Existing workload | Old non-compliant Pod predating policy | Detected by runtime scan | Inventory + finding, not admission alone |

Potentially disruptive tests must run only in test environments or approved windows. For deny tests, server-side dry-run may help if supported by the API/webhook, yet confirm results come from the relevant admission path; never assume every dry-run is complete or side-effect-free across all systems.

## 12. Collecting Evidence on Kubernetes

The following commands are **read-only observation examples** using `kubectl` on an authorized cluster. They do not mutate objects. Record `current-context`, cluster UID, namespace, UTC timestamp, collector identity/role, and tool versions to avoid mixing evidence across environments.

```bash
# Confirm the session's cluster context and endpoint
kubectl config current-context
kubectl cluster-info

# Namespace labels related to Pod Security Admission
kubectl get namespace payments -o yaml

# Namespace Roles/RoleBindings; also inspect ClusterRoleBindings
kubectl get role,rolebinding -n payments -o yaml
kubectl get clusterrolebinding -o yaml

# Declared network policies in the namespace
kubectl get networkpolicy -n payments -o yaml

# Quotas and default resource limits
kubectl get resourcequota,limitrange -n payments -o yaml

# Runtime Pod inventory in the target namespace
kubectl get pods -n payments -o wide

# Admission webhook configurations, if used by the cluster
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations -o yaml
```

Example checking permissions for a service account:

```bash
# Works only if the inspector has appropriate impersonation rights.
kubectl auth can-i get secrets \
  --as=system:serviceaccount:payments:diagnostics -n payments
```

A `no` result here is one piece of evidence: the tested identity lacks secret-read rights along the checked API request path; it does not prove the identity cannot obtain rights via another mechanism, assume a role, receive another binding later, or access secrets via the application.

**Caution when collecting evidence:** `-o yaml` exports can contain sensitive settings, internal labels, paths, environment variables, and secret data if querying sensitive resource types. Collect only fields required for the control, store in access-restricted repositories, and avoid pasting into public logs. Never place tokens, private keys, or plaintext secrets inside evidence bundles.

### Do Not Read Only Declared State

- Namespace labels support assessing PSA configuration; you still must verify allow/reject behavior and exemptions.
- A NetworkPolicy manifest is only declared intent; confirm CNI enforcement and test connectivity.
- Existing RoleBindings show stored bindings; effective checks must factor in other bindings and real identities.
- Pod `securityContext` in templates may differ from running Pods or be mutated; inspect runtime Pods and rollout revisions.
- Admission webhooks may exist while backends are down, selectors miss targets, or mode is audit-only.

If a command fails with permission denied, timeout, or unsupported API, record `INCONCLUSIVE` and determine a proper collection path; never infer the control passes.

## 13. Designing an Evidence Package for Orchestration Assurance

Evidence must allow another reviewer to reconstruct *why* a policy was deemed effective in a given cluster, for a given workload, at a given time.

| Data Group | Suggested Fields | Meaning |
|---|---|---|
| **Identity** | `cluster_id`, provider, region, namespace, workload name/UID | Prevents mixing data across clusters or object recreations |
| **Criteria** | `control_id`, `baseline_version`, policy engine/revision, scope selector | Identifies standard and applicability target |
| **Collector** | `collector_id`, `kubectl_version`, identity, permissions | Traces collection method and access rights |
| **Timing** | `collected_at_utc`, `resourceVersion`/generation if present, event timestamps | Evaluates freshness and change ordering |
| **Observations** | declared config, effective scope, runtime object, test decisions | Separates layers of evidence |
| **Conclusion** | `PASS`/`FAIL`/`INCONCLUSIVE`/`NOT_APPLICABLE`, rationale, limitations | Reproduces evaluation logic |
| **Storage** | raw references, checksums, retention, access control | Preserves integrity and confidentiality |
| **Tracking** | finding/exception ID, owner, remediation, retest reference | Proves deviations were addressed |

Example **simulated** record for an admission control:

```yaml
assessment_id: orch-20261128-007
cluster_id: prod-cluster-a
namespace: payments
workload_class: production-app
control_id: ORCH-01
baseline_version: platform-prod-v3
expected:
  pod_security_enforce: restricted
observed:
  pod_security_enforce: baseline
  pod_security_audit: restricted
  pod_security_warn: restricted
  admission_test:
    requested_privileged_pod: denied
collection:
  collector: platform-assurance-reader
  method: "Namespace read + approved admission test"
  collected_at_utc: "2026-11-28T05:00:00Z"
assessment:
  result: FAIL
  reason: "Enforcement is baseline, below required restricted profile"
  limitations: "Runtime pod inventory checked separately"
evidence_refs:
  namespace_labels: "evidence/ORCH-01/namespace.json"
  admission_result: "evidence/ORCH-01/test-result.json"
tracking:
  finding_id: PLAT-342
  owner: platform-operations
```

Here, a deny test for a `privileged` Pod may succeed because Baseline also blocks privileged containers, yet **that does not prove Restricted is enforced**. `FAIL` follows directly from the criterion under test. This illustrates avoiding over-extrapolating from a single test.

## 14. Conclusion Rules, Coverage, and Evidence Freshness

Assessment statuses should be defined consistently:

| Status | When Used | Handling |
|---|---|---|
| `PASS` | Control applies, data is reliable and fresh, state/behavior meets criteria | Retain raw evidence, continue monitoring |
| `FAIL` | Control applies, check ran and revealed deviation from criteria | Create finding, prioritize, assign owner, deadline, and retest |
| `INCONCLUSIVE` | Missing permissions, scanner error, missing resource, stale evidence, or unverifiable enforcement | Document cause, restore measurement; never default to PASS |
| `NOT_APPLICABLE` | Workload/namespace out of scope per approved rules | Record rationale and rule version |
| **Exception accepted** | Approved exception/risk acceptance with scope, owner, expiry, and compensating controls | Keep actual technical check status; track exception separately |

Measure **coverage** and **compliance rate** against explicit denominators. Suppose a platform has 80 production namespaces requiring `ORCH-01`; valid results are collected for 60 namespaces, of which 54 pass. Then:

- Valid assessment coverage: **60/80 = 75%**.
- Pass rate within valid assessed set: **54/60 = 90%**.
- The 20 unassessed namespaces remain a gap; never report “90% of production passes” without stating scope.

For controls spanning multiple workloads per namespace, state whether the unit is namespace, workload, or control/workload pair. Compliant namespace PSA labels do not guarantee every Pod inside complies, especially with legacy workloads or bypasses/exemptions.

## 15. Drift Detection and Exception Management

Orchestration drift arises when live state diverges from the approved baseline: a namespace label shifts from `restricted` to `baseline`; a webhook selector excludes production; a policy engine stops; a workload deploys by mutable tag; or someone adds a ClusterRoleBinding or edits a NetworkPolicy outside Git.

To investigate, record:

1. **Expected:** approved policy/revision, scope, approver, and effective time.
2. **Observed:** actual state, API resource UID/`resourceVersion`, timestamp, and raw output.
3. **Change trace:** commit, deployment/reconciliation, Kubernetes audit event, and acting principal if known.
4. **Impact:** affected workloads/tenants, weakened policies, and real risk.
5. **Decision:** roll back, fix source config, approve exception, or investigate further.
6. **Retest:** fresh result and evidence links confirming remediation.

Exceptions must include **ID, owner, justification, residual risk, narrowest scope, compensating controls, approver, and expiration date**. Avoid using `namespaceSelector` to exempt an entire team just for one special service; isolate scope and apply targeted controls instead. Alert when exceptions expire or expand.

**Auto-remediation** carries risks: tightening admission, RBAC, or NetworkPolicies too aggressively can break pipelines, block controllers from creating Pods, sever DNS, or disrupt recovery paths. Require test environments, canaries, emergency access, rollback plans, and post-change monitoring.

## 16. Practical Scenario: Policy Exists Yet Fails to Enforce Properly

**Context:** Operations asserts all production application namespaces comply with Pod Security Restricted. The repository holds strict policy manifests; the dashboard shows the policy engine installed. After a deployment, a Pod in `payments` is found running with settings permitted by Baseline yet rejected by Restricted.

**Evidence sources:**

| Source | Observation | Accurate Conclusion |
|---|---|---|
| Repository | Namespace file intends `enforce: restricted` | Represents desired state only |
| Live cluster | Namespace `payments` has `enforce: baseline`, `audit/warn: restricted` | Current enforcement falls below requirement |
| Dry-run of a privileged Pod | Request denied | Proves anti-privileged check; does not prove Restricted |
| Running Pod | Contains Restricted-violating configuration | Runtime does not meet baseline |
| Audit log | Event changing namespace label after GitOps sync | Change trail needing investigation; not yet root cause |

**Assessment:** `ORCH-01` is `FAIL` because current enforcement is only Baseline. If a separate policy engine is running in audit-only mode across Pods, it likewise fails blocking criteria. Reports claiming “policy installed” or “privileged Pod denied” over-extrapolated.

**Controlled remediation:** open a finding linked to cluster/namespace/control; identify who changed the label, GitOps sync status, and incompatible workloads. Fix the managed config source, adapt violating Pods per plan, test compatibility in a test cluster, raise to `enforce: restricted` during an approved window, and keep a rollback plan.

**Verification:** read back namespace labels and exemptions; verify a Restricted-violating sample Pod is rejected while compliant workloads create/update cleanly; inspect running Pods and policy decision logs; save everything with timestamp, policy revision, test ID, and ticket links. Close the finding only when required scope passes without unintended disruption.

Post-remediation test results reflect only the clusters/namespaces and timestamp measured. Continue watching for future drift from controllers, operators, or pipelines.

## 17. Common Assessment Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Treating policy object existence as enforcement | Misses `warn`/`audit`, selectors, and webhook outages | Inspect effective scope/mode and run deny tests |
| Extrapolating an entire profile from one negative test | Misses other rules or exemptions | Design control-specific test matrices |
| Evaluating only manifests in Git | Misses drift, mutations, and legacy rollouts | Reconcile live API, Pod runtime, and Git revision |
| Checking RBAC Roles in only one namespace | Misses ClusterRoleBindings and impersonation rights | Evaluate effective permissions by identity, scope, and indirect paths |
| Treating NetworkPolicy existence as isolated network | CNI may not enforce; additive allow policies may exist | Inspect data plane and run positive/negative connectivity tests |
| Assuming taints/tolerations are absolute security | Workloads with tolerations can still be scheduled | Combine RBAC/admission and protect node labels |
| Omitting scanner errors or evidence age | Inflates apparent compliance rates | Use `INCONCLUSIVE`; disclose coverage and stale evidence |
| Permanent or ownerless exceptions | Bypass paths become the default | Bound scope and expiry; record approvals and periodic reviews |
| Tightening policies everywhere without testing | Can halt deployments and DR | Stage with audit when needed, canary, and keep rollback |
| Pasting YAML containing secrets into public tickets | Exposes sensitive data via assurance work itself | Collect minimal fields and store evidence securely |

## 18. Exercise: Designing a Policy Assurance Suite

Suppose an organization runs two Kubernetes clusters: `staging` and `production`. Production includes namespaces `payments`, `orders`, and `analytics`. The baseline requires:

- Application workloads enforce **Pod Security Restricted**.
- Application ServiceAccounts cannot read Kubernetes Secrets beyond approved needs.
- Ingress and egress are restricted to approved flows with allow/deny testing.
- Images deploy only from controlled registries with approved digests and provenance evidence.
- Policy engines, role/network/namespace changes, and denial events are audited.

In the latest check, `payments` has `enforce: baseline`; `orders` enforces Restricted yet lacks CNI test evidence; `analytics` went unscanned because the collector lacked permissions.

**Learner tasks:**

1. Define cluster/namespace/workload scope and assign control IDs, owners, and baseline version.
2. Specify **declared**, **effective**, and **behavioral** evidence needed for the five requirement groups.
3. Write a positive/negative test matrix for PSA, RBAC, and networking, separating safe staging tests from production observations.
4. Classify `payments` as `FAIL` for Restricted enforcement; evaluate `orders` per control and mark unverified network enforcement as `INCONCLUSIVE` if behavioral proof is required; mark `analytics` as `INCONCLUSIVE` for unmeasured controls.
5. Propose remediation for each namespace, a drift-monitoring plan, and closure evidence.
6. Design a report showing total scope, measured share, unmeasured share, exceptions, and evidence age.

### Self-Check Questions

- Why is `audit: restricted` not equivalent to `enforce: restricted`?
- Does denying a `privileged` Pod prove all of PSS Restricted is enforced?
- What different permission scopes do Kubernetes RBAC and cloud workload identity govern?
- When a NetworkPolicy object exists without connectivity tests, what evidence is missing?
- Why must Pod runtime state be checked after updating a policy?
- What context must accompany a “96% PASS” metric to prevent misinterpretation?

## 19. Completion Criteria for Orchestration Policy Assurance

A trustworthy assessment must answer: **which policy**, applying to **which clusters, namespaces, workloads, and identities**, against **which baseline version**, checked by **which methods and outcomes**, recorded at **what timestamp**, and whether any **bypasses or exceptions** affect the conclusion. Evidence must include checked scope, raw data, decision logs, runtime/network results where needed, finding owners, and post-remediation retest outcomes.

When policies are warn-only, scanners lack permissions, or the data plane has not been tested, the report must explicitly state **evidence limitations**. Continuous assurance requires re-measuring after changes, detecting drift, governing time-bounded exceptions, and tracking findings until fresh evidence proves the control passes. This is how orchestration policy contributes directly to security assurance in platform development and operations.
