# Policy Versioning and Controlled Exceptions

> **Chapter:** Workload Security  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`  
> **Scope:** Managing Kubernetes workload security policies as versioned code, safely rolling out policies into enforcement through testing and phased deployment, controlling minimal exceptions with accountable owners and expiration dates, observing drift, recovering from incidents, and maintaining desired-state principles.

Kubernetes orchestrates Pods, Deployments, Services, storage, networking, scheduling, RBAC, and autoscaling according to desired state. However, a workload can **run successfully yet fail security requirements**: containers running as root, granted excessive Linux capabilities, using uncontrolled images, automatically mounting ServiceAccount tokens, mounting `hostPath`, or altering configs to bypass policy. Systems need **workload security policies** that are defined, tested, and applied consistently.

The hardest part is usually not writing the sentence "forbid privileged containers," but operating policies over time:

- A new policy version can break deployments for a legacy system's Pods.
- An application needs time to update its image or libraries to satisfy `restricted`.
- An exception approved for one workload can accidentally open permissions across an entire namespace.
- An owner leaves the team; an exception with no expiration date becomes a lingering "backdoor" for years.
- A policy edited directly on the cluster no longer matches the version in Git.
- A control in `Audit` mode is mistaken for actively **blocking** violations.
- Kubernetes gets upgraded, yet the Pod Security Standards (PSS) version goes unreviewed, causing policy differences across clusters.

**Overarching principle:** policy is part of the production system. Every change to allowed/disallowed permissions must have a **version, owner, test evidence, rollout scope, monitoring, and rollback plan**. Every exception must have a **purpose, exact target, approver, risk level, time limit, and revocation mechanism**. Without these elements, a "temporary exception" easily becomes a permanent relaxation.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the policy layers related to workloads: Pod Security Standards/Admission, RBAC, NetworkPolicy, admission policies, image provenance, and organizational policies; identify which layer **cannot replace another**.
2. Distinguish **policy source code versions in Git**, **Pod Security Standards versions**, **API/engine/controller versions**, and **policy bundle deployment revisions**.
3. Design GitOps policy-as-code with owners, pull requests, reviews, version tags, tests, changelogs, and rollbacks.
4. Understand `enforce`, `warn`, and `audit` modes in Pod Security Admission (PSA), and distinguish warnings, logging, and admission rejections.
5. Explain the impact of `pod-security.kubernetes.io/*-version` namespace labels when upgrading Kubernetes and PSS.
6. Apply a phased rollout: inventory → baseline → warn/audit → fix violations → pilot enforce → expand → monitor.
7. Design exceptions using the **narrowest possible scope** across workload, control, namespace, duration, and authorized actors.
8. Distinguish **declared** exceptions from exceptions actually **enforced** by admission/controllers; perform periodic reviews and automatic expiration.
9. Use server-side dry-run, Pod Security warnings, manifest validation, and policy test cases to avoid experimenting on live workloads.
10. Follow runbooks for rejected Pods, policy drift, expired exceptions, upgrade behavior shifts, and emergency rollbacks.
11. Practice a lab in an owned namespace: pin a supported PSS version, test compliant and violating Pods via dry-run, and compare `warn/audit/enforce` without running dangerous containers.
12. Apply checklists, exercises, and exception approval models to operate workloads under least-privilege principles.

## 1. What Is Workload Security Policy, and Who Enforces It?

### 1.1. From Security Requirement to Enforcement Mechanism

Suppose the security team states:

> "Application Pods must not run privileged, must use seccomp, and must not use the host filesystem automatically without approval."

This sentence shouldn't live only in a wiki. You must determine where the **control** is applied:

~~~mermaid
flowchart TD
    SPEC["Security requirements / threat model"] --> GIT["Policy-as-code in Git"]
    GIT --> TEST["Validation + policy tests + approval"]
    TEST --> GITOPS["GitOps/Deployment controller"]
    GITOPS --> ADM["Kubernetes admission / policy engine"]
    ADM -->|Allowed| API["API Server persists object"]
    ADM -->|Rejected| DENY["Admission rejected + event/feedback"]
    API --> CONTROLLER["Deployment/ReplicaSet/Job controller"]
    CONTROLLER --> POD["Pod created and running"]
    POD --> OBS["Audit, security telemetry, runtime monitoring"]
    OBS --> SPEC
~~~

**Admission** checks objects when API requests are processed. It **does not replace runtime monitoring**: an already-running Pod can violate security intent after system state changes, and admission policies do not inspect image contents, kernel exploits, or runtime network payloads.

### 1.2. Protection Layers Are Not Equivalent

| Layer | What It Controls | Example | Limitation |
| --- | --- | --- | --- |
| **Pod Security Standards (PSS)** | Set of common Pod `securityContext`/host-access controls | `restricted` requires privilege-reducing fields | Does not check image provenance or app permissions |
| **Pod Security Admission (PSA)** | Enforces PSS per namespace via enforce/warn/audit modes | Rejects privileged Pods in `enforce=restricted` namespaces | Does not support arbitrary per-Pod exceptions via namespace labels alone |
| **ValidatingAdmissionPolicy** | Object validation logic using CEL at admission | Requires labels/fields or manifest conditions | Depends on API/cluster version and policy design |
| **Policy engines** | Extensible rules/exceptions via Gatekeeper, Kyverno, or others | Image registry allowlist, require `runAsNonRoot` | APIs and exception semantics vary by engine/version |
| **RBAC** | Who can call which API verbs on resources | Only release bot can patch Deployments | Does not enforce all valid `securityContext` fields |
| **NetworkPolicy** | L3/L4 Pod connectivity if supported by CNI | Only frontend calls API backend | Does not block privileged Pods |
| **Supply-chain controls** | Image origin/signer/digest/scan status | Only signed/approved images | Signatures do not prove an app is bug-free |
| **Runtime/host hardening** | Observes/restricts container, node, and kernel behavior | Seccomp, AppArmor, runtime alerts | Does not replace admission or RBAC |
| **Audit & observability** | Records who changed what and where violations occur | API audit logs, policy reports, alerts | Logging alone does not block without enforcement |

No single YAML file replaces every protection layer. Specifically:

- `PodSecurity restricted` does not inherently require pinned image digests or valid signatures.
- `NetworkPolicy default-deny` does not prohibit creating Pods with `hostPath`.
- `RBAC get pods` does not reveal whether a user runs as root inside the container.
- A policy engine in `Audit` mode only detects issues—**it creates no direct blocking barrier**.

### 1.3. Four Policy Levels to Distinguish

1. **Organizational standard:** "All Internet-facing apps must run non-root and never mount `hostPath`."
2. **Machine-checkable rule:** "Pods must not have `securityContext.privileged: true`."
3. **Rollout configuration:** "Project A is in `warn/audit`; staging is already `enforce`."
4. **Controlled exception:** "Monitoring agent requires special right X on node pool Y, only until date Z, by owner A."

Governance failures happen when teams **change a rule without rolling it out** or **approve an exception without wiring it into enforcement**.

### 1.4. Distinguishing "Written Policy" from "Enforced Policy"

~~~text
Desired policy:
  "Namespace payments must enforce restricted from approved release"

Actual policy:
  namespace payments label is still baseline or missing

Reported policy:
  CI report says all sample manifests passed

Reality:
  a new Pod can still be admitted under baseline.
~~~

**Passing CI alone does not prove the cluster enforces the policy.** Inspect the actual namespace state, admission controller/engine, violation events, and GitOps reconciliation.

## 2. Versioning: More Than a Single Version Number

### 2.1. Four Distinct Version Types

| Type | Example | Meaning |
| --- | --- | --- |
| **Policy source version** | Git commit `a1b2c3`, release tag `policy-pack-v2.4.0` | Reviewed rule/exception definitions in repository |
| **Policy engine/API version** | `admissionregistration.k8s.io/v1`, Kyverno/Gatekeeper controller release | Ability to accept manifests and evaluate rules |
| **PSS version** | `pod-security.kubernetes.io/enforce-version: v1.30` | Pod Security Standard version evaluated by PSA |
| **Deployment revision/config** | GitOps application revision, Helm chart version | Which objects/labels apply to which clusters |

**Do not conflate `policy-pack-v2.4.0` with `PSS v1.30`.** One is an organizational source release convention; the other is the Pod Security Standard version. Controller and API versions form a separate compatibility constraint.

### 2.2. Versioning from Git

A baseline workflow:

~~~text
Branch feature/tighten-pod-security
  ↓
Pull request updating policy + tests + notes
  ↓
Review by platform/security and impacted app owners
  ↓
CI validates syntax, policy tests, negative tests, expected violations
  ↓
Merge to main, create immutable release commit/tag
  ↓
Roll out test env → canary → production
  ↓
Monitor violations/denied requests, roll back or bump version
~~~

Git history captures **intent to change**; Kubernetes API audit/GitOps status captures **actual deployment state**. Correlate both, since authorized actors might still modify live resources outside GitOps.

### 2.3. Conceptual Repository Structure Example

This is a **conceptual structure example in documentation**; creating these exact files/directories is not required:

~~~text
security-policies/
├── README.md
├── CHANGELOG.md
├── base/
│   ├── pod-security/
│   ├── image-provenance/
│   └── required-labels/
├── overlays/
│   ├── sandbox/
│   ├── staging/
│   └── production/
├── exceptions/
│   ├── active/
│   └── archive/
├── tests/
│   ├── accepted/
│   ├── rejected/
│   └── exception-boundaries/
└── releases/
    └── policy-pack-v2.4.0.yaml
~~~

Each policy needs a stable ID such as `WS-POD-001`, control description, severity, owner, scope, and test cases. Do not rely solely on **file paths or resource names** to identify whether a policy is a new revision; track commit/release metadata and compatibility checks.

### 2.4. A Small Change Can Mean a Major Privilege Change

Consider a policy transitioning from:

~~~text
v1:
  Warn only on Pods missing readOnlyRootFilesystem

v2:
  Deny Pods missing readOnlyRootFilesystem
~~~

This is not merely flipping a boolean. It can stall Deployment rollouts, block Jobs from spawning new Pods, or break operator reconciliation. **Switching from `warn` to `enforce` is a production behavior change** requiring blast-radius assessment like a major application release.

### 2.5. Versions and Compatibility

When upgrading a cluster or policy engine, verify:

- Are the rule syntax/CRDs/APIs still compatible with the new version?
- Have changes occurred in how `securityContext` or container types are inspected?
- Are namespace PSS versions **pinned** or tracking `latest`?
- Do DaemonSet/Job/controller images declare compliant `securityContext` settings?
- Are existing objects re-evaluated/rejected on updates?
- Do engine-specific exceptions remain valid or get ignored after upgrading?
- Are `update`/`patch` paths tested in addition to `create`?

**Never upgrade the policy engine and policy bundle simultaneously across every cluster without compatibility testing**; when failures happen, CRD migration bugs become hard to separate from rule changes.

## 3. Pod Security Standards and Pod Security Admission: Versioning Examples

### 3.1. Three Pod Security Standards (PSS) Levels

Kubernetes defines three standard PSS levels:

| Level | Concept | Typical Fit | Risk Governance Needed |
| --- | --- | --- | --- |
| **Privileged** | Nearly unrestricted at the PSS layer | Specific system components needing host access, only when approved | Broad attack surface; never default for apps |
| **Baseline** | Prevents common Pod privilege escalation paths | Legacy workloads not yet ready for restricted | Does not guarantee least privilege |
| **Restricted** | Hardens Pods to modern security practices | Most apps needing no special host access | May require updating images, UID/GID, seccomp, capabilities |

Choosing a level **does not replace threat modeling**. A `restricted` Pod can still run vulnerable code, leak Secrets in logs, or hold excessive `ServiceAccount` permissions. PSS does not govern the full image supply chain, runtime network, or app logic.

### 3.2. Three Pod Security Admission (PSA) Modes

PSA uses namespace labels:

| Mode | Namespace Label | Primary Behavior |
| --- | --- | --- |
| **Enforce** | `pod-security.kubernetes.io/enforce` | **Rejects** Pods violating the declared PSS level at admission |
| **Warn** | `pod-security.kubernetes.io/warn` | Returns a **warning** to the client; does not block solely for `warn` |
| **Audit** | `pod-security.kubernetes.io/audit` | Annotates **audit events** with violation details; does not block on its own |

Example namespace:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: app-staging
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
~~~

This is an **illustrative example**; do not apply it to namespaces with live apps without review. In this setup:

- Pods violating `baseline` can be blocked by `enforce`.
- Pods passing `baseline` but failing `restricted` can be admitted with warnings.
- Audit can log `restricted` violations when a cluster audit pipeline is active.

**Having a warning does not mean a Pod was blocked.** If the goal is requiring new Pods to satisfy `restricted`, you need `enforce=restricted` or an equivalent admission control.

### 3.3. What Does Pinning a PSS Version Mean?

PSA lets you pin the standard version used for evaluation:

~~~yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.30
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.30
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.30
~~~

`v1.30` is **an illustrative version only**; substitute a PSS version actually supported by your current API server and approved by your team. Do not copy it blindly into older clusters or assume it is the newest version. Pinning improves reproducibility when PSS rules evolve across Kubernetes releases.

Choosing `latest` adopts newer checks when upgrading the cluster, but also introduces **policy drift risk tied to Kubernetes upgrades** if compatibility tests haven't run. Neither `latest` nor pinning is universally better—choose according to your upgrade strategy.

### 3.4. PSS Version vs. Cluster Version

~~~text
Kubernetes API server: v1.32 (example)
PSA enforce level: restricted
PSA enforce-version: v1.30
~~~

This shows a cluster can run a newer Kubernetes version than the PSS version currently enforced. This is not advice to pin `v1.30` forever. After upgrading, security teams plan the PSS version bump, run compatibility tests, and update labels intentionally.

**Never pin a PSS version unsupported by the API server.** Updating labels may fail API validation; verify the live cluster and actual policy behavior.

### 3.5. Why Warn/Audit Before Enforce?

~~~text
Phase 1:
  enforce = baseline
  warn    = restricted
  audit   = restricted

Phase 2:
  fix Pod templates and images violating restricted

Phase 3:
  pilot namespace ready for restricted
  enforce = restricted

Phase 4:
  roll out remaining namespaces
  monitor denials and application SLOs
~~~

Never flip `restricted` onto all namespaces and wait to see what breaks. Existing Pods keep running, while **new Pods, replacement Pods, Jobs, and rollouts** get rejected—often surfacing only during a node failure or autoscaling event.

### 3.6. Existing Pods and Controllers

PSA is **admission control**, not an agent continuously deleting non-compliant existing Pods:

- Running Pods can remain up when a namespace tightens its policy.
- New Pods spawned by Deployments/DaemonSets/Jobs can be blocked.
- Certain update operations have special handling under PSA rules; test specific actions.
- Warnings can surface when checking Pod templates on workload controllers, though not all clients display them identically.

**Seeing old Pods stay `Running` does not prove a new policy is inactive.** Test new Pods via server-side dry-run in a lab namespace.

### 3.7. PSA Does Not Allow Arbitrary Exceptions via Annotations

~~~yaml
metadata:
  annotations:
    security.example.com/skip-psa: "true"
~~~

This annotation **is not valid PSA syntax**. Pod creators cannot opt out of `restricted` using arbitrary annotations ignored by the admission controller.

PSA supports **API server admission config exemptions** scoped by supported attributes like usernames, namespaces, and `runtimeClasses`. These are control-plane configurations, not RoleBindings or developer-authored annotations. Their scope can be very broad and requires security review and clear ownership.

### 3.8. Risks of Namespace-Wide Exceptions

Moving legacy workloads into a dedicated namespace with `enforce=baseline` and `warn/audit=restricted` can be a sensible transition path. Still:

- Every Pod in that namespace gets the looser `baseline` threshold, not just the legacy Pod.
- Any user with `create pods` permission there can exploit the relaxed namespace.
- New workloads can easily drift into the relaxed namespace by mistake.
- Additional governance is needed for RBAC, NetworkPolicy, Quota, `ServiceAccount`s, and Secret isolation.

**A namespace exception is a coarse boundary.** When only one Deployment/container needs one specific control relaxed, use a scoped admission mechanism—or redesign the workload to drop the exception need altogether.

## 4. Authoring Testable, Releasable Policies

### 4.1. State the Security Objective Before YAML Syntax

Example control `WS-POD-001`:

~~~text
Policy ID: WS-POD-001
Control: Block privileged containers
Business risk: Host/node privilege escalation
Protected scope: Application namespaces
Exclusions: Approved system agents under separate architecture & sign-off
Test positive: Pod with privileged false/omitted passing related checks
Test negative: Container with privileged true
Owner: Platform Security
Rollout stage: Audit → pilot enforce → enforce eligible namespaces
Rollback: Revert to previously approved policy release
~~~

From this specification, write the engine-matched implementation: PSS `baseline`/`restricted` if sufficient, or a dedicated validating policy if the rule falls outside PSS.

### 4.2. Policy Tests Must Cover Both Directions

| Test Type | Manifest Example | Expected Outcome |
| --- | --- | --- |
| **Positive** | Non-root Pod, non-privileged, valid seccomp | Admitted |
| **Negative** | Pod with `privileged: true` | Rejected under `enforce` |
| **Boundary** | Two-container Pod with only one violating container | Rejected |
| **Update** | Patch a Deployment template into a violating state | Appropriate check detects/blocks it |
| **Scope** | Pod in a namespace outside rule scope | Policy is not misapplied |
| **Exception positive** | Matching workload/identity, valid unexpired exception | Only the approved control is relaxed |
| **Exception negative** | Different workload, different namespace, expired exception | Not exempted |
| **Engine failure** | Webhook/adapter unreachable | Fail-open/fail-closed behavior per risk decision |

Testing only "violating Pods get denied" is insufficient. **Testing that exceptions do not leak scope** is mandatory in workload security operations.

### 4.3. Attach Evidence to Every Release

~~~text
Policy release: policy-pack-v2.4.0
Git commit: <reviewed-commit>
Included controls:
  WS-POD-001 v3: privileged prohibition
  WS-POD-002 v2: require seccomp
  WS-IMG-004 v1: image registry allowlist
Enforcement:
  staging: enforce
  production canary: enforce
  production general: warn/audit pending clearance
Tests:
  schema: pass
  positive/negative: pass
  exception boundaries: pass
Approval:
  Platform Security + service owners
Rollback:
  reviewed prior policy pack revision
~~~

This is a **record template**, not a Kubernetes API resource. It ties released rules to scope, deployment stage, test evidence, and approvals.

### 4.4. Compatibility Across Policies, Engines, and Workloads

A policy code change can pass staging yet fail production if:

- Admission engines differ in version or lack CRDs/schemas.
- Pinned Pod Security Standards versions differ.
- Pod templates render differently across Helm values/Kustomize overlays.
- Policies use newer APIs unsupported by older clusters.
- Webhook `failurePolicy` or timeouts differ.
- Newer images alter UID/capability/seccomp needs compared to older ones.

Maintain a **compatibility matrix: policy pack ↔ Kubernetes version ↔ policy engine ↔ workload template versions**. Test the exact target combination, not just whatever cluster is handy.

### 4.5. Rolling Back One Rule Does Not Mean Turning Off All Security

Suppose a rule requiring seccomp was enforced too early and blocked a critical Job. Proper response:

1. Verify which rule rejected the Pod and measure real impact.
2. Fix the Job or select the previously approved policy release for the affected scope.
3. If an exception is needed, grant it strictly to that workload/control with an expiration date.
4. Keep all other controls enforced.
5. File an incident/change record and re-test after rollback.

Never "fix" this by flipping all production namespaces to `privileged`. That expands exposure far beyond the original seccomp issue.

## 5. What Is a Controlled Exception?

### 5.1. An Exception Is Not Skipping the Rules

A **policy exception** is a temporary, risk-reviewed approval allowing a **defined target** to deviate from a **specific subset of a control** for a **fixed duration**, backed by compensating controls and a remediation plan.

An exception is **not**:

- An arbitrary annotation any Pod creator can attach themselves.
- A catch-all namespace where non-compliant workloads live indefinitely.
- A wildcard exemption added because owners don't know which workloads will fail yet.
- A promise to "fix it later" lacking owner, ticket, or expiration.
- An `exclude: *` rule to silence alerts.
- A YAML file containing `expiresAt` where **no controller or CI check enforces expiration or revocation**.

### 5.2. Five Dimensions to Narrow Scope

~~~mermaid
flowchart TD
    E["Exception Request"] --> W["Specific Workload\nDeployment/Job/SA/Image"]
    E --> C["Specific Control\nWS-POD-002, not entire policy pack"]
    E --> N["Namespace/Environment\napproved scope only"]
    E --> T["Timebox\nexpiresAt + automatic review"]
    E --> A["Authority\nowner, approver, ticket, risk acceptance"]
    W --> G["Admission engine enforces scope"]
    C --> G
    N --> G
    T --> G
    A --> G
~~~

A strong exception narrows **who, where, what rule, until when, and approved by whom** simultaneously. If any single dimension is wide open, blast radius remains large even when the other four are tight.

### 5.3. Minimum Data Fields to Track

| Field | Example | Purpose |
| --- | --- | --- |
| **exceptionId** | `EX-2026-042` | Unique ID for auditing |
| **policyId/control** | `WS-POD-002 / require-seccomp` | Identifies only the relaxed control |
| **scope** | Namespace `telemetry-system`, Deployment `legacy-agent` | Prevents reuse by unrelated workloads |
| **identity** | ServiceAccount `telemetry-system/agent` | Prevents arbitrary Pods reusing the exception |
| **reason/risk** | Vendor image not updated for new seccomp config | Documents accepted risk rationale |
| **compensatingControls** | Dedicated node pool, NetworkPolicy, reduced RBAC | Reduces residual risk |
| **requester/owner** | Application owner | Accountable for remediation |
| **approver** | Security owner + platform owner | Independent sign-off |
| **createdAt/expiresAt** | ISO 8601 UTC | Clear validity window |
| **remediationPlan** | Upgrade image/vendor version in sprint X | Exit path from the exception |
| **ticket/PR/release** | Change request and Git commit | Traceable history |
| **status** | Proposed/Approved/Active/Expired/Revoked | Separates proposed requests from active grants |

### 5.4. Documented Exception Form, Not a Kubernetes CRD

~~~yaml
# PROCESS DOCUMENTATION — NOT A KUBERNETES API RESOURCE.
exceptionId: EX-2026-042
status: Approved
policy:
  id: WS-POD-002
  control: require-seccomp
scope:
  cluster: cluster-staging
  namespace: telemetry-system
  workloadKind: Deployment
  workloadName: legacy-agent
  serviceAccount: telemetry-system/legacy-agent
  imageDigest: sha256:PLACEHOLDER_APPROVED_DIGEST
reason: "Vendor image requires upgrade to declare compliant seccomp"
risk: "Reduced syscall filtering for one workload"
compensatingControls:
  - "Restricted node pool"
  - "Minimal egress NetworkPolicy"
  - "ServiceAccount lacks cluster-admin"
owner: telemetry-team
approver:
  - platform-security
  - platform-operations
createdAt: "2026-11-01T00:00:00Z"
expiresAt: "2026-12-01T00:00:00Z"
remediationPlan: "Upgrade image and remove exception before expiry"
trackingTicket: "SEC-EXAMPLE-042"
~~~

**This format is for explanation only.** You cannot `kubectl apply` it because it has no Kubernetes `apiVersion`/`kind`. When using Kyverno, Gatekeeper, `ValidatingAdmissionPolicy`, or a custom admission webhook, translate these requirements into the **real schema for your engine version** paired with a controller handling expiration and scoping—never apply an imaginary CRD to a cluster.

### 5.5. Exceptions Must Truly Be Capable of Expiring

Simply writing:

~~~yaml
expiresAt: "2026-12-01T00:00:00Z"
~~~

does **not make Kubernetes automatically revoke** every exception carrying that field. You need one of these tested mechanisms:

- Admission logic checking timestamps/TTLs against trusted data if supported by the engine.
- A controller/reconciler removing or disabling expired exceptions.
- Policy-as-code CI blocking merges/deploys when exceptions expire, paired with cluster reconciliation.
- Automation generating pre-expiry alerts, PRs/approvals to renew or revoke, and post-expiry verification.

**Sending reminder emails alone is not enforcement.** Where auto-removal is absent, document manual controls, on-call owners, run schedules, and revocation evidence—and log the risk of "possible overdue expiry."

### 5.6. Never Treat Free-Form Labels/Annotations as Approval Proof

Consider a poorly designed policy rule:

~~~text
if Pod.metadata.annotations["security.example.com/exception"] == "yes":
    skip all security checks
~~~

Anyone with permission to create Pods can add that annotation and bypass checks. The exception becomes **self-declared privilege**.

For an exception to be trustworthy, the admission engine must verify at least:

- An exception object/record governed by a security workflow **that Pod creators cannot edit**.
- Real object identity: namespace, `serviceAccount`, workload owner/UID, or attributes not trivially spoofed.
- Only the approved Control ID is relaxed; all other controls keep enforcing.
- Valid expiration and `Approved`/`Active` state.
- Approval signatures/revisions if required by workflow.
- RBAC on exception resources separated from app deployment rights.

**Never trust Pod labels freely editable by developers.** Workload names/labels can be forged; exception design must account for who can create/patch workloads, Pod ownership, and mutable fields.

### 5.7. Compensating Controls Do Not Reduce Risk to Zero

A legacy agent may need host networking or a special host volume. You can apply:

- Dedicated node pools/taints with controlled Pod placement.
- Minimal-privilege SAs mounting tokens only when needed.
- Restricted egress `NetworkPolicy` verified for compatibility with that Pod type.
- Image digest/signature/vulnerability review and minimal filesystem rights.
- Runtime alerts, syscall monitoring, resource limits, and audit retention.
- A roadmap to upgrade the image and remove the exception.

However, **`NetworkPolicy` may not protect `hostNetwork` Pods like standard CNI Pods**, depending on the CNI; taints/tolerations are also not a hard security boundary. Compensating controls must be **tested against that actual architecture**, not merely checked off on paper.

## 6. Exception Lifecycle: Propose, Approve, Activate, Monitor, Revoke

### 6.1. Exception State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Rejected: Risk excessive / incomplete scope
    Proposed --> Approved: Sufficient evidence and approvers
    Approved --> Active: Reconciler applies to exact scope
    Active --> ReviewDue: Approaching expiration date
    ReviewDue --> Active: Renewal re-approved
    ReviewDue --> Expired: Not renewed
    Active --> Revoked: Misuse detected / fix completed
    Approved --> Revoked: Change plan canceled
    Expired --> VerifiedClosed: Exception verified removed live
    Revoked --> VerifiedClosed: Exception verified removed live
    Rejected --> [*]
    VerifiedClosed --> [*]
~~~

**Note that `Expired` differs from `VerifiedClosed`.** An expired ticket on paper does not prove the admission engine stopped permitting violations. Processes must include live verification.

### 6.2. Step 1 — Requester Provides Evidence

Before approval, require:

1. Which **manifest/rendered Pod template** violates the control?
2. Which Policy ID and version are currently enforced?
3. What is the business/operational impact without the exception: Deployment stalled, agent broken, which SLO/SLA impacted?
4. Why can't the code/image be fixed immediately?
5. Are lower-risk architectural alternatives possible: non-root, unprivileged ports, dropping `hostPath`, CSI volumes, splitting components?
6. What is the minimal scope: namespace, workload, image digest, `serviceAccount`, control, duration?
7. Who is the remediation owner and what is the deadline?
8. Which compensating controls have been tested?

**Reject justifications like "to make CI green," "no time to test," or "all workloads need it"** when business evidence and risk analysis are absent.

### 6.3. Step 2 — Assess Risk Level

A practical matrix:

| Request | Preliminary Risk | Handling Approach |
| --- | --- | --- |
| Image lacks seccomp yet runs non-root with no host access | Medium, workload-dependent | Short-term exception possible with migration plan |
| Container wants `privileged: true` on shared worker nodes | High | Prefer redesign; otherwise isolated nodes + special approval |
| DaemonSet security agent needs read-only host log access | High/specialized | Evaluate exact `hostPath` scope, read-only mount, runtime isolation |
| Application wants cluster/namespace-wide `get/list secrets` | High | Use Secret projection/scoped identity; restrict by use case |
| Pod asks for `hostNetwork` just to expose regular HTTP ports | Unjustified | Use Service/Ingress/Gateway; reject exception |
| Workload wants to bypass image signature checks due to missing provenance | High | Require signed/verified images or curated registry; accept only with formal risk sign-off |

These are **assessment guidelines**, not a fixed Kubernetes severity scale. Decisions require threat-model and organizational policy context.

### 6.4. Step 3 — Independent Approval

The workload author/deployer should not be the sole approver of their own exception. Pattern:

~~~text
Requester: Service owner
Reviewer 1: Platform security
Reviewer 2: Kubernetes platform operator
Optional: Compliance/data owner for sensitive data
Implementation: GitOps/reconciler with least-privilege service identity
Evidence: PR, change ticket, risk record, automated tests
~~~

**Do not grant developers edit access over all admission exception CRDs** just so they can unblock themselves. RBAC, `CODEOWNERS`, branch protections, and admission policies on exception resources themselves must restrict who can activate them.

### 6.5. Step 4 — Controlled Activation

An `Approved` exception becomes `Active` only when:

- The config is merged from a reviewed PR.
- The policy/exception object exists on the target cluster and **reconciled cleanly**.
- The scope matches the intended workload and control accurately.
- **Positive** tests (target workload allowed) and **negative** tests (other Pods blocked) pass.
- Auditing/metrics are active and the owner knows the activation time.
- Real expiration enforcement is managed by the engine or automation.

If a record is `Approved` yet the controller failed to ingest it (schema error, missing RBAC, reconcile failure), **do not mark the exception Active**.

### 6.6. Step 5 — Review During Validity Window

Active exceptions must be monitored for:

- Daily policy violation counts by namespace and control.
- Which Pods/Deployments, image digests, and `ServiceAccount`s actually use the exception.
- Whether new image/Pod template updates make removing the exception possible.
- Whether new workloads in the same namespace abuse an overly broad scope.
- Related runtime alerts or node security incidents.
- Days remaining until expiration.
- Whether the owner still belongs to that team.

Never expose Secret values or credentials to prove a rule violation; log controlled, redacted metadata.

### 6.7. Step 6 — Renewal Is a Fresh Decision

For an exception with 7 days left:

~~~text
EX-2026-042
Status: ReviewDue
Current expiry: 2026-12-01
Requested renewal: +14 days
Evidence:
  vendor image release delayed
  interim controls verified
Approvers:
  security + platform
Next review:
  before new expiration date
~~~

**Never auto-renew indefinitely without objection.** If app owners fail to submit evidence or risk is no longer acceptable, automation should revoke/lock it on schedule; if revocation could impact critical workloads, execute an operational escalation plan **before expiration** rather than silently extending the exception.

### 6.8. Step 7 — Revoke, Run Negative Verification, Archive

Once the app meets policy:

1. Deploy the updated image/manifest removing the non-compliant config.
2. Verify the manifest passes `enforce` **with no exception**.
3. Remove the exception from source of truth and the cluster via an authorized reconciler.
4. Confirm unrelated workloads remain blocked if violating the control.
5. Confirm even the formerly exempted workload is rejected when feeding its legacy manifest into **server-side dry-run**.
6. Verify no stale exception CRDs, annotations, or namespace labels linger.
7. Archive the risk record, commit, closure timestamp, and evidence.

**Deleting an exception file in Git does not prove cluster removal** if sync failed or the controller is paused.

## 7. Phased Policy Rollout: Avoiding "Turn On Everywhere at Once"

### 7.1. Recommended Rollout Sequence

~~~mermaid
flowchart LR
    INV["Inventory & threat model"] --> DRY["CI tests and server dry-run"]
    DRY --> WARN["Warn/Audit in target environment"]
    WARN --> FIX["Remediate workloads and exceptions"]
    FIX --> PILOT["Enforce one canary namespace"]
    PILOT --> WAVES["Wave rollout by risk tier"]
    WAVES --> VERIFY["SLO + admission metrics + audit"]
    VERIFY -->|Healthy| RELEASE["Close release and plan next version"]
    VERIFY -->|Unhealthy| BACK["Pause wave / narrow-scope rollback"]
    BACK --> FIX
~~~

### 7.2. Pre-Change Inventory

Catalog:

- Namespaces and owners/teams.
- Workloads: Deployments, StatefulSets, DaemonSets, Jobs, CronJobs, operator-managed Pods.
- Images and `securityContext` for Pods, `initContainers`, and `ephemeralContainers` where relevant.
- `ServiceAccount`s, RBAC, and existing admission exemptions.
- Active policy engines and versions.
- PSA `enforce`/`warn`/`audit` labels and pinned versions.
- Pods using `hostNetwork`/`hostPID`/`hostIPC`/`hostPath`/`privileged` or special capabilities.
- Workloads legitimately requiring node/system access and why.
- Cluster version, node runtime/CNI/CSI, and Pod Security defaults.

Reading **Secret values is unnecessary** to inventory Pod `securityContext`; limit reads to metadata/Pod specs within authorized scope.

### 7.3. Grouping by Risk and Deployment Behavior

| Group | Example | Suggested Wave |
| --- | --- | --- |
| **Standard stateless apps** | Non-root APIs, no host access, default seccomp | Early `restricted` pilot |
| **Batch jobs** | Infrequent CronJobs not continuously recreated | Test full scheduled runs after policy change |
| **Stateful workloads** | Databases with PVC/RBAC/CSI, maintenance windows | Test separately with strict rollback |
| **DaemonSets/platform agents** | Logging, monitoring, CNI/CSI | Separate policy scope, specialized security review |
| **Legacy images** | Running root, writing rootfs, extra capabilities | Remediation plan before `enforce` |
| **Third-party operators** | Dynamically spawn Pods/diverse CRDs | Test controller-generated manifests, not just Operator Deployment |

Passing policy on a Deployment template is insufficient if an operator or Job runtime spawns child Pods with a different `securityContext`. Inspect the **actual Pod creation path**.

### 7.4. Canary as a Real Boundary Test

A canary policy test should include:

- A dedicated test namespace with a clear owner and representative workloads.
- A pinned policy release version.
- Positive and negative test cases.
- Application health/SLOs alongside admission denial metrics.
- An observation window covering **rolling updates, autoscaling, restarts, and Job schedules**—not just one minute post-apply.
- Rollback capability that leaves the rest of the cluster unaffected.

Old Pods staying `Running` does not prove rollout success; test creating valid new Pods and dry-running invalid new Pods in lab scope.

### 7.5. Meaningful Change Freezes

During a multi-application policy rollout, avoid concurrently doing:

- Kubernetes control-plane upgrades.
- Major CNI/CSI upgrades.
- Switching all images to new tags.
- Changing image registries or signing keys.
- Deploying a new policy engine version.
- Adding numerous unreviewed emergency exceptions.

You do not need to halt every change forever; the goal is **reducing variables** so failures clearly trace to either the policy revision or infra/app changes.

### 7.6. Measure Both Security and Reliability

A healthy policy release satisfies:

| Axis | Evidence |
| --- | --- |
| **Security** | Non-compliant Pods rejected under `enforce`; violation rate trends down |
| **Correctness** | Valid Pods admitted without major false positives |
| **Operational** | Deployments/Jobs/DaemonSets reconcile cleanly |
| **Availability** | Ready/Available replicas and latency/error SLOs stay within budget |
| **Change control** | GitOps revision matches cluster with full approvals |
| **Exception hygiene** | Active exceptions remain valid, scoped, and owned |
| **Rollback** | Prior release can be restored without dropping unrelated controls |

A policy that successfully blocks unsafe Pods while **silently breaking Pod replacement cluster-wide** is an availability incident—never declare victory merely because the deny rule fired.

## 8. GitOps, Drift, and Protecting Policy Source of Truth

### 8.1. Desired vs. Actual Policy

In Kubernetes, desired-state reconciliation applies to security config too:

~~~text
Git source:
  namespace app-prod enforce=restricted, version=v1.30

Rendered manifests:
  namespace app-prod enforce=restricted, version=v1.30

Live cluster:
  namespace app-prod enforce=baseline, version=latest

→ Drift: live cluster protection is weaker than reviewed config.
~~~

GitOps/controllers can detect or reconcile drift depending on setup. Operators still need to:

- Monitor GitOps app sync/health status.
- Audit direct out-of-band API modifications.
- Diff live YAML against rendered manifests.
- Know who holds permissions to patch Namespace labels, `ValidatingAdmissionPolicy`, or engine CRDs.
- Separate app deployment permissions from admission policy administration.

**Never blindly trust that Git says `enforce: restricted`** if the live cluster still applies `baseline` or the policy engine is unhealthy.

### 8.2. Policy Lifecycle Should Not Rely on cluster-admin for Every Developer

A clean permission model:

~~~text
Developer:
  - Proposes policy changes/exceptions via PR
  - Deploys workloads in permitted namespaces
  - Cannot directly edit enforce labels or exception bindings

Security reviewer:
  - Reviews controls, risk, exception scope, expiration

Platform operator/GitOps identity:
  - Reconciles policy bundles and admission resources with least privilege
  - May update managed namespace policy labels

Audit automation:
  - Read-only inventory reporting drift and exception expiration
~~~

If every developer can run `patch namespaces` or modify exception objects directly, Git reviews can be bypassed. **Protecting the policy delivery pipeline is part of the policy itself.**

### 8.3. Source of Truth for Exceptions

Exceptions belong in the same code-review workflow as policies, or in a linked, verifiable risk system:

~~~text
Exception request EX-2026-042
  ↓ approved
PR updating exception registry
  ↓ CI validates scope/TTL/approvers
GitOps applies valid exception resource
  ↓ reconcile
Cluster admission applies scoped exception
  ↓ telemetry
Expiry automation removes it
  ↓ verification
Policy test confirms deny behavior returns
~~~

Never record an exception only in a standalone wiki expecting the policy engine to know about it. Never patch live CRDs if Git will revert them or leave approvals unrecorded.

### 8.4. Use Commit Hashes and Release Tags in Investigations

When a Pod is unexpectedly rejected, answer:

1. Which policy release was active at request time?
2. Which commit/review altered the rule or scope?
3. Which controller/CRD version is running?
4. Which Pod template image digest/Helm values were rendered?
5. Did an exception just expire or get revoked?
6. Has live config drifted from the release?

These facts matter far more than a filename like `policy-final-v3-new.yaml`. **Filenames are not reliable version identifiers.**

### 8.5. Preventing Out-of-Band Changes

Additional safeguards:

- Branch protections and `CODEOWNERS` on policy/exception directories.
- Required CI policy tests before merge.
- Commit/release signing or provenance where supported.
- RBAC restricting patch/delete on admission resources and namespace labels.
- API auditing on policy, binding, and exception changes.
- Continuous drift alerting rather than one-time post-deploy sync checks.
- Break-glass procedures requiring an owner, TTL, and post-incident review.

Even legitimate break-glass changes must be audited and **reconciled into an approved commit or reverted** once the incident closes.

## 9. CI/CD Testing of Policies and Exceptions

### 9.1. Minimum Pipeline Stages

~~~mermaid
flowchart TD
    PR["Policy or exception Pull Request"] --> SCHEMA["Schema/YAML validation"]
    SCHEMA --> UNIT["Policy unit tests: allow/deny"]
    UNIT --> SCOPE["Exception scope + TTL + ownership tests"]
    SCOPE --> RENDER["Render Helm/Kustomize manifests"]
    RENDER --> SIM["Evaluate policy on rendered manifests"]
    SIM --> APPROVAL["Code review + security sign-off"]
    APPROVAL --> CANARY["GitOps canary rollout"]
    CANARY --> VERIFY["Live policy/admission verification"]
~~~

No single CLI fits every engine. Kyverno CLI, Gatekeeper/OPA `conftest`, CEL unit test tooling, and server-side admission dry-run each have **distinct syntax, coverage, versioning, and limits**. Build pipelines around your real engine rather than copying unverified commands.

### 9.2. Test Rendered Manifests

Helm/Kustomize output can diverge in `securityContext` from base templates because:

- Environment values toggle `privileged` on in production.
- Chart dependencies or sidecar injectors add containers missing `allowPrivilegeEscalation: false`.
- A Kustomize overlay strips `seccompProfile`.
- Helm Job hooks and CronJob templates aren't tested alongside Deployments.
- Init containers or ephemeral containers with distinct rules are overlooked.

Validate **rendered Pod templates** across:

~~~text
Deployment
StatefulSet
DaemonSet
Job
CronJob
Pod
Helm hooks / operator-generated workloads where possible
~~~

Never scan only one sample Deployment file and declare an entire namespace compliant.

### 9.3. Negative Tests Detect Silently Disabled Policies

During engine/cluster upgrades, positive tests can keep passing even when a rule **stopped being enforced**:

~~~text
Valid Pod → admitted
Invalid privileged Pod → admitted  ← CRITICAL REGRESSION
~~~

Negative tests must retain known-bad manifests and verify **deny** under `enforce` (or expected warning/audit records under `warn`/`audit`). This separates "policy enforcement broke" from "every workload is now secure."

### 9.4. Out-of-Scope Exception Tests

An exception meant solely for `namespace A / Deployment X / control C` should be tested for:

| Test Case | Should Exception Apply? |
| --- | --- |
| Namespace A, exact workload X, control C, unexpired | **Yes** when enforced correctly |
| Namespace B, same name X, control C | **No** |
| Namespace A, workload Y, control C | **No** |
| Namespace A, workload X, different control D | **No** |
| Namespace A, workload X, control C, expired | **No** |
| Namespace A, annotation copied from X to another Pod | **No** |
| Exception revoked yet cached | Must be detected, never treated as success |

For every row, verify **identity/ownership** and engine matching logic. Relying solely on Pod names or user-editable labels creates spoofing flaws.

### 9.5. CI Rejection Criteria for Exception Governance

Useful pipeline checks:

~~~text
Reject if:
  policyId does not exist
  namespace/workload scope uses disallowed wildcards
  approver equals requester for high-risk groups
  expiresAt is in the past
  duration exceeds policy maximum without special sign-off
  owner or remediationPlan is missing
  exception lacks a reviewed ticket/PR link
  imageDigest or ServiceAccount scope omitted when required
  control set to "all" instead of a specific control ID
  production exception only has staging approval
~~~

These are **recommended policy-as-code checks**, not built-in Kubernetes validators. Implement them in real CI/controllers and verify rejection behavior.

### 9.6. Keep CI Logs from Leaking Sensitive Data

Rendered Kubernetes manifests in CI may contain:

- Image pull credentials or Secret references.
- Sensitive environment variables/ConfigMaps.
- Private registry URLs, internal hostnames, or certificate details.
- `ServiceAccount` tokens if misconfigured.

When running policy tests:

- Use dummy fixtures instead of real credentials.
- Never dump full Secret YAML or `helm --debug` output into public logs.
- Redact tokens and authorization headers from request payloads.
- Restrict retention and access on policy test artifacts.
- Do not persist admission audit payloads holding Secret data unnecessarily.

Policy compliance must never be built by **exposing secrets in compliance pipelines**.

### 9.7. Server-Side Dry-Run Is Useful, Not a Production Replica

~~~bash
kubectl apply --dry-run=server -f pod-example.yaml
~~~

Server-side dry-run asks the API server to evaluate the request **without persisting the object**. It runs supported admission checks and reports violations. Still:

- Behavior depends on current API version, scope, namespace labels, and admission config.
- Webhooks whose `sideEffects` disallow dry-run may behave differently than on live `apply`.
- It creates no Pod, so it catches no image pull, scheduling, CSI mount, or app readiness bugs.
- It does not replace policy engine CLI tests or GitOps rendered-manifest validation.
- It cannot predict every action controllers perform asynchronously later.

**Dry-run is safer than applying a violating Pod directly**, yet testing against production namespaces still requires authorization and change control—never probe policy boundaries on clusters you do not own.

## 10. Observing Policies, Violations, and Exception State

### 10.1. Three Minimum Signal Layers

| Layer | Signals | Question Answered |
| --- | --- | --- |
| **Desired** | Git revision, policy pack version, exception registry | Which policy did we approve? |
| **Actual admission** | Namespace labels, policy resources, controller health, admission outcomes | What is the cluster enforcing? |
| **Outcome** | Denied requests, warnings, audit annotations, Deployment Available, incidents | Is policy stopping violations while keeping workloads healthy? |

Counting denials alone is insufficient: zero denials might mean all workloads comply **or** the policy engine crashed. Pair denial counts with canary negative checks to prove enforcement works.

### 10.2. Operational Dashboards

Metrics to monitor:

- Total policy violations by policy ID, severity, namespace, and owner.
- Admission deny rate and false-positive rate post-release.
- Count of namespaces at `warn`/`audit`/`enforce` per PSS version.
- Policy engine/webhook availability, latency, timeouts, and `failurePolicy`.
- Active exceptions, exceptions expiring in 7/14/30 days, and overdue exceptions.
- Exceptions renewed repeatedly or missing remediation owners.
- Policy drift between GitOps and live cluster.
- Deployment/StatefulSet/DaemonSet/Job failures caused by admission.
- Service SLOs/latency/5xx rates after each rollout wave.

Exact Prometheus metric names vary by admission provider, `kube-state-metrics`, audit pipeline, and engine. **Never assume a metric name exists identically on every cluster**; check the active exporter/version.

### 10.3. Critical Alerts

Examples of events to alert on:

~~~text
CRITICAL:
  Policy engine unavailable while configured fail-open
  Production namespace changed enforce=restricted → privileged
  Overly broad ClusterRoleBinding created for policy exception editors

HIGH:
  Expired exception still matching workloads
  Policy pack drifted from Git for over one reconcile cycle
  Sudden spike in admission denials after policy rollout

WARNING:
  Exception expiring within 7 days
  New manifest triggering restricted warnings in staging
  Workload raising host-access flags or capabilities
~~~

Tune severities and thresholds for your organization. **High alert volume alone does not mean strong enforcement**; check signal-to-noise and false negatives.

### 10.4. What Audit Logs Should and Should Not Capture

Useful metadata:

~~~text
timestamp
cluster / namespace
authenticated user / groups / ServiceAccount
verb, API group, resource, name
policy ID, policy version
decision (allowed / warning / audit / denied)
exception ID if applied
GitOps revision and rollout wave
~~~

Avoid storing plaintext Secret values, full request bodies containing credentials, private keys, tokens, or user payloads unless required. Kubernetes audit levels like `RequestResponse` can record secrets if overly broad. Security telemetry requires **least privilege, retention caps, and redaction**.

### 10.5. Admission Webhook Errors: Fail-Open or Fail-Closed?

A validating webhook defines `failurePolicy` to govern behavior when the webhook **cannot be reached or returns a failure-class error**. Common options:

- `Fail`: matching requests can be rejected when the webhook cannot evaluate them, prioritizing zero bypassed violations at the cost of availability impact.
- `Ignore`: certain failures are ignored, reducing outage risk from webhook downtime at the cost of temporary enforcement gaps.

**These are not PSA's `warn`/`audit`/`enforce` modes.** They belong to different mechanisms/configurations. Choose based on criticality, webhook HA, timeouts, match scope, and bypass detection. Never switch all production webhooks to `Ignore` just to turn deploys green.

### 10.6. Know What Still Blocks When a Policy Engine Dies

Example:

~~~text
PSA restricted still running inside API server
Kyverno image provenance webhook loses connectivity

→ PSA can still block privileged Pods,
  but image provenance checks may stop enforcing
  depending on failurePolicy and engine health.
~~~

**Never equate "PSA is enabled" with "all admission security controls are active."** Inspect each policy type and enforcement layer separately.

## 11. Safe Lab: Pinning PSS Versions and Moving from Warn to Enforce

### 11.1. Lab Objectives

Execute **inside an owned lab namespace**:

1. Verify Kubernetes version, namespace create/read permissions, and active PSA.
2. Pick a **PSS version supported by the API server** and pin it on the test namespace labels.
3. Use `enforce=baseline` and `warn/audit=restricted` to spot violations **without creating violating Pods**.
4. Use `kubectl apply --dry-run=server` on two manifests: one compliant Pod and one non-compliant Pod.
5. Raise `enforce=restricted` on the lab namespace, re-run the negative test, and observe admission denial.
6. Record evidence: namespace labels, policy version, commands, status/reason, and expected vs. observed outcomes.
7. Clean up only self-created resources; never touch real application namespaces.

**All intentionally violating manifests run via server-side dry-run only.** Never deploy real privileged Pods, `hostPath` Pods, `hostNetwork` Pods, or host-privileged containers just to "prove" policy.

### 11.2. Prerequisites and Warnings

- An organization-approved sandbox/staging cluster; never production.
- Rights to create your own namespace or an assigned lab namespace, plus permission to label **that specific namespace**.
- PSA enabled with no exemptions nullifying checks for your user or lab namespace.
- Kubernetes version supports the PSS version you plan to pin; examples below use `v1.30` **only if compatible with your cluster**. Older clusters must use a supported version and verify policy semantics.
- Rights to create/dry-run Pods in the lab; no `kube-apiserver` admission config access required.
- Other org admission policies may reject manifests for non-PSS reasons; read exact messages rather than blaming PSA for everything.
- Never alter labels on unowned namespaces or namespaces running others' workloads.

**This lab does not run against a live cluster during authoring.** Learners run these steps only after environment approval.

### 11.3. Pre-Change Namespace Checks

Read-only commands:

~~~bash
kubectl config current-context
kubectl version
kubectl get namespace pss-policy-lab
kubectl get namespaces --show-labels
kubectl auth can-i create namespaces
kubectl auth can-i update namespaces
kubectl auth can-i create pods -n pss-policy-lab
~~~

`kubectl version` shows client/server versions when connected, without proving every policy mechanism is active. `get namespaces --show-labels` exposes namespace metadata; run only where allowed and keep internal names/environments private.

If you lack namespace creation/labeling permissions, **stop before making cluster changes**. Complete the YAML analysis steps and ask a platform owner to share sandbox outputs rather than requesting `cluster-admin`.

### 11.4. Create the Lab Namespace

Only if the namespace does not already exist, you hold create rights, and the name is dedicated to you:

~~~bash
kubectl create namespace pss-policy-lab
kubectl get namespace pss-policy-lab --show-labels
~~~

Do not overwrite an existing namespace owned by someone else. Verify the namespace is empty or dedicated solely to this lab; otherwise pick a unique name and update all commands/manifests accordingly.

### 11.5. Start with baseline enforce, restricted warn/audit

The following **assumes the cluster supports PSS `v1.30`**; elsewhere substitute an approved version and verify compatibility:

~~~bash
kubectl label namespace pss-policy-lab \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/enforce-version=v1.30 \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/warn-version=v1.30 \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/audit-version=v1.30 \
  --overwrite

kubectl get namespace pss-policy-lab --show-labels
kubectl get namespace pss-policy-lab -o yaml
~~~

**Scope:** these labels apply to **namespace `pss-policy-lab`**, not a single Pod. Pods failing `restricted` yet passing `baseline` can be admitted under `enforce` with warnings; audit logs violations when an audit pipeline is configured.

### 11.6. Restricted-Compliant Pod Manifest

Save as `pod-compliant.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: compliant-sample
  namespace: pss-policy-lab
  labels:
    app.kubernetes.io/name: pss-policy-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 300"]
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
~~~

Breakdown:

- Runs with `runAsNonRoot` and non-root UID/GID.
- Declares `RuntimeDefault` seccomp at Pod level.
- Disallows privilege escalation and drops all Linux capabilities per `restricted` requirements.
- Uses no host namespaces, `hostPath`, privileged mode, or default token automounting.
- Small CPU/memory requests/limits with no Service/Ingress/public ports.

**This sample satisfies the `restricted` PSS checks described**, though other admission engines may still require image signatures, registry allowlists, labels, scan status, or extra fields. Passing every cluster is not guaranteed.

### 11.7. Intentionally Non-Compliant Manifest (Dry-Run Only)

Save as `pod-noncompliant.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: noncompliant-dryrun-only
  namespace: pss-policy-lab
  labels:
    app.kubernetes.io/name: pss-policy-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: demo
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 300"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: true
        capabilities:
          drop: ["ALL"]
~~~

This manifest **intentionally omits** `runAsNonRoot` and `seccompProfile`, while setting `allowPrivilegeEscalation: true`. It fails several `restricted` checks—which **does not make it an exploit Pod**. Its sole purpose is triggering admission checks **without persisting objects or running containers**.

**Run with `--dry-run=server` only. Do not run regular `kubectl apply` on this manifest even while the namespace is `enforce=baseline`.**

### 11.8. Test Under baseline enforce

~~~bash
kubectl config current-context
kubectl get namespace pss-policy-lab --show-labels

# Compliant Pod, queries admission only without creating resource:
kubectl apply --dry-run=server -f pod-compliant.yaml

# Intentionally non-restricted Pod, dry-run only:
kubectl apply --dry-run=server -f pod-noncompliant.yaml

# Confirm no Pods were created by dry-run:
kubectl -n pss-policy-lab get pods
~~~

Expected outcomes:

- `compliant-sample` evaluates cleanly.
- `noncompliant-dryrun-only` passes `baseline` with **warnings** for `restricted`, assuming PSA warn is active and no other policy blocks it.
- `kubectl get pods` shows none of these test Pods because server-side dry-run persists nothing.

**Do not expect verbatim identical output strings**: PSS version, client, API server, and other webhooks alter warning/denial wording. If a `Forbidden` stems from RBAC or another engine, record the actual cause.

### 11.9. Raise Only the Lab Namespace to restricted enforce

After confirming you are targeting your lab namespace with only lab resources:

~~~bash
kubectl label namespace pss-policy-lab \
  pod-security.kubernetes.io/enforce=restricted \
  --overwrite

kubectl get namespace pss-policy-lab --show-labels

# Positive test:
kubectl apply --dry-run=server -f pod-compliant.yaml

# Negative test: expect PSA rejection under restricted:
kubectl apply --dry-run=server -f pod-noncompliant.yaml
~~~

When PSA `restricted` is properly enabled, the second request **is expected to fail**, typically reporting a PodSecurity violation. **A non-zero exit code on the negative test is success** when the denial reason matches—never "make it green" by disabling `enforce`.

If the violating Pod is still admitted on dry-run:

1. Confirm the request targeted `pss-policy-lab`.
2. Check namespace labels and pinned version.
3. Verify PSA is enabled and no exemption applies.
4. Check the exact manifest sent and ensure no wrapper swallowed errors.
5. Ask the platform owner to inspect cluster admission configuration.

**This signals an enforcement gap to investigate, not a reason to deploy a real dangerous Pod.**

### 11.10. Record Results and Versions

| Field | Value to Record |
| --- | --- |
| Cluster/context | Approved sandbox context |
| Kubernetes server version | Output of `kubectl version` |
| PSS pinned version | Actual namespace version, e.g., `v1.30` |
| Test 1 | Compliant Pod dry-run pass/fail and reason |
| Test 2 | Non-compliant Pod under `baseline` enforce + `restricted` warn |
| Test 3 | Non-compliant Pod under `restricted` enforce |
| Alternative admission | Whether other webhooks/constraints affected outcomes |
| Evidence | Commands, timestamps, redacted outputs, owner |

Record concrete observations rather than simply writing "PASS." A negative test passes only when rejection **comes from the target control** or the exact reason is verified.

### 11.11. Clean Up the Lab

Using dry-run only creates no Pods. Verify:

~~~bash
kubectl config current-context
kubectl -n pss-policy-lab get pods
kubectl get namespace pss-policy-lab --show-labels
~~~

If **you created** the namespace solely for this lab, are authorized to delete it, and verified no out-of-scope resources exist:

~~~bash
kubectl delete namespace pss-policy-lab
~~~

**Deleting a namespace destroys every resource inside it and can cause data loss.** Never run this on shared namespaces, namespaces holding real PVCs/Secrets/workloads, or without approval. If the platform provisioned a reusable namespace for you, let the platform owner manage cleanup/labels instead of deleting it.

### 11.12. If You Lack Namespace Update Rights: Desk Exercise Alternative

Analyze this matrix on paper:

| Namespace Labels | Compliant Pod | Baseline-Compliant Pod Failing Restricted |
| --- | --- | --- |
| `enforce=baseline, warn=restricted` | Usually admitted | Can be admitted + `restricted` warnings |
| `enforce=restricted, warn=restricted` | Usually admitted | Denied on `restricted` violations |
| `enforce=privileged, audit=restricted` | Usually admitted | Not blocked by PSA `enforce`; violation may be audited |

Assumes PSA is active, no exemptions apply, no extra admission policies interfere, and versions match. **Paper analysis does not replace real test evidence on a live cluster.**

## 12. Thought Lab: Verifying Scoped, Expiring Exceptions

**Do not deploy an invented exception CRD**, since real schemas depend on the engine. This lab provides thought-experiment CI boundary tests to adopt once your team selects an approved engine.

### 12.1. Scenario

Suppose policy `WS-POD-002` requires `seccompProfile: RuntimeDefault`. A vendor agent awaiting an image upgrade gets an approved exception:

~~~text
Exception ID: EX-2026-042
Scope:
  cluster: staging-cluster
  namespace: telemetry-system
  workload: Deployment/legacy-agent
  serviceAccount: telemetry-system/legacy-agent
  imageDigest: approved digest
Control:
  require-seccomp only
Validity:
  2026-11-01 00:00 UTC → 2026-12-01 00:00 UTC
Approvers:
  platform-security + platform-operations
~~~

### 12.2. Test Matrix

| Request | Expected Result |
| --- | --- |
| Legacy agent matching image/SA/namespace, unexpired, missing seccomp | Exempted **only** from seccomp check if engine enforces correctly |
| Same legacy agent also requesting `privileged: true` | Still rejected by privileged ban |
| Pod `another-app` in same namespace, missing seccomp | Rejected |
| Pod with same name in a different namespace, missing seccomp | Rejected |
| Pod copying exception annotation with a different `ServiceAccount` | Rejected |
| Legacy agent switching to an unapproved image digest | Exception fails to match; rejected |
| Request at or past expiration per TTL rule | Rejected; exception no longer Active |
| Exception revoked early | Rejected once controller confirms removal |
| Engine unreachable | Handled per approved `failurePolicy` with alerts |

### 12.3. Common Testing Mistakes

- Testing only "target Pod is admitted" without testing unrelated Pods.
- Skipping checks verifying **other** controls still enforce.
- Treating app-editable namespace labels as sole match criteria.
- Testing in CI while ignoring actual engine/controller behavior.
- Never testing after the expiration timestamp, only before it.
- Ignoring whether another RoleBinding/deployment identity can impersonate the workload.
- Skipping live verification that GitOps actually removed a revoked exception.

### 12.4. If Exceptions Lack True TTL Enforcement

Mark the status **"fails exception governance requirements,"** even if the YAML contains `expiresAt`. Remediation steps:

1. Identify which controller, CI check, or reconciler enforces expiration.
2. Design fail-safe behavior if time cannot be verified.
3. Test expiration using simulated clocks in a test harness—never alter cluster clocks.
4. Audit edit rights on exception objects and scope matching.
5. Prove negative tests **actually get denied** post-expiration.

Never alter system clocks or stop admission webhooks on shared clusters to test TTLs.

## 13. Choosing Where Exceptions Live Without Over-Permissive Scope

### 13.1. Pod Security Admission: Convenient Baseline, Coarse Exception Scope

With PSA, administrators can:

- Set per-namespace `enforce/warn/audit` levels.
- Pin PSS versions via namespace labels.
- Configure control-plane admission exemptions by supported fields (`usernames`, `namespaces`, `runtimeClasses`).

PSA **has no standard Pod annotation** granting a temporary single-rule exemption for one Deployment. If you strictly need "workload X may omit seccomp until date Y," PSA alone usually cannot express it cleanly. Options:

1. **Fix the workload** to satisfy PSS without an exception—always first choice.
2. **Isolate into a dedicated namespace** with a looser PSS level if approved, enforcing strict tenancy controls and acknowledging the wider namespace boundary.
3. **Use a complementary admission policy engine** with finer scoping and governance, understanding it **cannot override PSA `enforce=restricted`**. If PSA denies a Pod, another engine returning "allow" does not override PSA's denial.
4. Modify PSA control-plane exemptions **only via platform owners** when blast radius and auditing justify it.

That third point is critical: **adding an exception in Kyverno/Gatekeeper will not let a Pod bypass PSA `restricted` if PSA rejects the same Pod**. Design admission layers cohesively rather than expecting one engine's exception to overrule another engine.

### 13.2. ValidatingAdmissionPolicy and Bindings

On supported Kubernetes versions, `ValidatingAdmissionPolicy` expresses validation rules in CEL on Kubernetes objects, while `ValidatingAdmissionPolicyBinding` binds policies to target scopes and actions such as `Deny`, `Warn`, and `Audit` per API version.

Conceptual **illustration only—not a deployable manifest**:

~~~text
Policy:
  Rule: require Pods to carry an approved owner annotation

Binding for staging:
  validationActions = [Warn, Audit]

Binding for production canary:
  validationActions = [Deny, Audit]

Exception:
  requires evidence-backed scoping logic and controller governance,
  never developer-editable skip=true annotations
~~~

**Never confuse `ValidatingAdmissionPolicy` actions with PSA labels**: both use words like Warn/Audit/Deny, yet their APIs, schemas, scopes, and semantics are entirely separate. Exception logic using CEL parameters, bindings, or match conditions must align with your exact Kubernetes version.

### 13.3. Kyverno: Match Policies and Exceptions to Your Live Version

Kyverno is a Kubernetes policy engine supporting validate/mutate/generate rules depending on version and configuration. Certain versions provide dedicated exception mechanisms such as `PolicyException` and scoping selectors. However:

- CRDs, schemas, feature flags, and field names change across versions.
- Exception effects across rules and admission scopes must be tested.
- Rights to create/edit exceptions are sensitive.
- Never let an exception match cluster-wide when only one Pod/Deployment needs it.
- Never assume an `expiresAt` field is enforced unless the controller or automation actively implements it.

**Never copy a blog `PolicyException` YAML from another version straight into production.** Pin the engine version, inspect live CRD schemas on an approved cluster, and run reviewed tests. This lesson intentionally **omits speculative CRD snippets that could be applied by mistake**.

### 13.4. Gatekeeper/OPA: Constraint Scope and Custom Exceptions

Gatekeeper defines OPA/Rego-based constraints and templates via CRDs. Depending on version/implementation, you can configure namespace selectors, excluded namespaces, or Rego exclusion logic.

Keep in mind:

- Not every "exclude namespace" setting is an owned, time-boxed exception.
- If deployers can freely edit labels used for exclusions, scope controls can be bypassed.
- Relaxing a constraint for a namespace impacts all workloads in that namespace.
- Audit and admission evaluation can run on different schedules/contexts; verify both.
- Pin and test Rego logic, unit tests, and controller/CRD versions as policy code.

**Excluding an entire namespace from a webhook via broad match/exclude settings** can silently disable unrelated controls sharing that engine. Scope exceptions at the exact rule/policy level instead of turning off whole-namespace validation.

### 13.5. Overlapping Policy Engines: One "Allow" Cannot Veto a "Deny"

~~~text
Legacy Pod failing restricted
    │
    ├─ PSA enforce=restricted → DENY
    │
    └─ Policy engine X exception → ALLOW for rule X only

Final request outcome remains DENY from PSA.
~~~

Multiple validating admission layers run in the chain. One rule opting not to reject cannot override another layer actively rejecting. Maintain a **policy coverage map** showing which controls live in PSA, CEL, webhooks, or runtime, and handle exceptions in the matching layer or remediate the workload.

### 13.6. Set Failure Policies by Risk and Resilience

For webhook-based policy engines:

| Factor | Question |
| --- | --- |
| **Criticality** | Must the control fail-closed, or can it fall back to audit briefly? |
| **Availability** | Does the webhook have HA, tuned timeouts, node placement, and PDBs? |
| **Scope** | Does the webhook match only relevant resources/namespaces or all API traffic? |
| **FailurePolicy** | Should unreachable errors trigger `Fail` or `Ignore`? |
| **Audit** | Are operators alerted whenever evaluation gaps occur? |
| **Rollback** | Can a bad policy bundle revert without deleting every webhook? |
| **Bootstrap** | Could the webhook block its own controller/recovery Pods? |

These are platform-level decisions requiring controlled change management. A `Fail` webhook matching all resources without HA can cause a wide outage; an `Ignore` webhook on a critical security control creates silent bypasses.

### 13.7. Valid Engine-Layer Exceptions Require Verification Beyond YAML

Never assume an exception works simply because:

~~~text
kubectl get policyexceptions
NAME           STATUS
legacy-agent   Active
~~~

That output comes from engine-specific CRDs and merely confirms the object exists. Still verify:

- The target Pod matches the exception yet remains checked by other rules.
- Unrelated Pods do not match.
- Git source matches live objects with zero drift.
- Expiration actually triggers denial.
- Audit logs record the exception ID when the Pod is admitted.
- Reconcilers and the policy engine stay healthy.

**An `Active` exception whose effective scope is overly broad or expired remains a security flaw.**

## 14. Troubleshooting Runbook for Policies and Exceptions

### 14.1. Incident Triage Flow

~~~mermaid
flowchart TD
    A["Workload fails to spawn Pods / unexpected policy behavior"] --> B{"Was the API request rejected?"}
    B -->|Yes| C{"Mentions PSA or admission policy?"}
    C -->|Yes| D["Find policy ID/version, namespace labels, violated fields"]
    C -->|No| E["RBAC 403, quota, API validation, webhook outage, image/other"]
    D --> F{"Can workload manifest be fixed immediately?"}
    F -->|Yes| G["Remediate + dry-run + rollout"]
    F -->|No| H["Risk review + narrow exception + owner/TTL/approval"]
    B -->|No| I{"Should the violating manifest have been denied?"}
    I -->|Yes| J["Check enforce mode, policy scope, engine health, exemptions"]
    I -->|No| K["Monitor warnings/audit + performance/SLOs"]
    H --> L["CI boundary tests + canary + live verification"]
    J --> L
    L --> M["GitOps reconcile + audit + remediation deadline"]
~~~

### 14.2. Scenario A — Pods Rejected After Rollout

Symptoms:

~~~text
ReplicaSet/Job controller fails to create new Pods.
Status/Events contain "violates PodSecurity" or
messages from a validating webhook/policy engine.
~~~

Authorized inspection commands:

~~~bash
kubectl config current-context
kubectl -n YOUR_NAMESPACE get deploy,statefulset,daemonset,job,cronjob
kubectl -n YOUR_NAMESPACE get pods -o wide
kubectl -n YOUR_NAMESPACE get events --sort-by=.metadata.creationTimestamp
kubectl -n YOUR_NAMESPACE describe deployment YOUR_DEPLOYMENT

# Namespace labels showing PSA enforce/warn/audit/version:
kubectl get namespace YOUR_NAMESPACE --show-labels
kubectl get namespace YOUR_NAMESPACE -o yaml
~~~

Rejected Pods may not exist for `kubectl describe pod`: admission denial happens **before object persistence**. Inspect ReplicaSet/Job events, authorized controller logs, and apply/CI outputs.

Resolution steps:

1. Record the exact policy ID, condition, and reason.
2. Inspect source manifests and rendered Pod templates, including sidecars and init containers.
3. Compare live cluster policy versions against Git releases.
4. Remediate `securityContext`/image/template where feasible.
5. Run positive and negative tests via dry-run/policy CLI.
6. Only if immediate remediation is impossible, request an exception with owner, TTL, and approvals.
7. Roll out cleanly and verify Ready Pods and SLOs.

**Never downgrade an entire namespace to `privileged` as a default debugging step.**

### 14.3. Scenario B — YAML Looks Valid Yet Admission Still Rejects

Possible reasons:

- Image signature/registry policy outside PSA.
- Sidecar injector inserting a non-`restricted` container.
- An init container omitting dropped capabilities.
- Pod Security rules updated under the pinned PSS version.
- `RuntimeClass` or OS-specific policies, or a separate engine rule.
- `ValidatingAdmissionPolicy` or custom webhooks enforcing extra rules.
- Webhook timeout or `failurePolicy: Fail`, unrelated to manifest content.
- RBAC, quotas, or schema validation before/after admission.

**Read the real error message** rather than assuming `runAsNonRoot: true` suffices. `Restricted` enforces seccomp, capabilities, privilege escalation, and host access too.

### 14.4. Scenario C — Policy Logs Audit Violations Without Blocking Pods

This may be **working as designed** under `warn`/`audit`. Check:

~~~bash
kubectl get namespace YOUR_NAMESPACE -o yaml
kubectl get namespace YOUR_NAMESPACE --show-labels
~~~

With PSA:

~~~text
enforce=baseline
warn=restricted
audit=restricted
~~~

Pods passing `baseline` yet failing `restricted` **are allowed**. If security policy mandates blocking `restricted` violations, schedule moving **`enforce=restricted`** after testing and remediation rather than only raising audit levels.

If terminals show no warnings, do not assume audit is broken; client warnings and audit annotations travel separate channels across clients, CI, and audit pipelines.

### 14.5. Scenario D — Violating Pod Unexpectedly Admitted

Potentially serious. Check:

1. Was the Pod created in the intended namespace or a looser one?
2. Does PSA enforce the right level and version without broad exemptions?
3. Is a policy engine down or configured with `failurePolicy: Ignore`?
4. Is the policy still in `warn`/`audit` mode rather than `enforce`?
5. Did match selectors skip that namespace/label/owner?
6. Is there GitOps drift or a manual override on cluster?
7. Is an expired exception still live, or overly broad in scope?
8. Did another mutating webhook alter the Pod before validation?

Verify with **server-side dry-run in a policy-matched sandbox**—never spawn a real privileged Pod in production to prove a gap.

### 14.6. Scenario E — Exception Expired Yet New Pods Still Pass

Steps:

~~~text
1. Read exception record: ID, expiresAt, status, owner.
2. Check current UTC time and system timezone assumptions.
3. Inspect live exception object and controller reconcile health.
4. Compare Git source against live deployed object.
5. Check for overlapping exceptions covering the same policy/scope.
6. Run a negative test for that workload/control in an authorized environment.
7. Pause policy rollout waves if TTL enforcement is unreliable.
8. Revoke the exception via owner/change process and audit impact.
9. Verify post-expiry requests fail when non-compliant.
~~~

**Never skew node/control-plane clocks to force expiration.** Standardize on ISO 8601 UTC/offsets if workflows mix local timezones.

### 14.7. Scenario F — Approved Exception Still Results in Blocked App

Possible causes:

- Exception is `Approved` yet not `Active`/reconciled.
- Engine CRD/schema version mismatch.
- PSA `enforce=restricted` rejects independently of another engine's exception.
- Image digest, SA, namespace, owner, or policy ID fails to match.
- Exception already expired or was revoked.
- Pod violates **another control** outside the exception.
- Admission webhook failed closed during an outage.
- GitOps overwrote the exception resource.

**Never add wildcard scopes to "let the Pod pass"** before diagnosing the mismatch. Keep scope narrow and fix the exact record with approval.

### 14.8. Scenario G — GitOps Keeps Overwriting Namespace Labels

Symptoms:

~~~text
Admin manually labels enforce=restricted.
Minutes later GitOps reconciles back to enforce=baseline.
Admin reapplies restricted.
→ Configuration drift and tug-of-war.
~~~

Remediation:

1. Identify the approved source of truth.
2. Inspect GitOps app revision and namespace manifest/overlays.
3. Submit a security-approved PR updating the Git source.
4. Stop manual out-of-band patching.
5. Once GitOps reconciles, verify live labels and run negative tests.
6. Audit who patched directly and why.

Never disable GitOps cluster-wide to preserve a local manual patch without proper change authorization.

### 14.9. Scenario H — Policy Engine Unreachable During Deploys

During a policy webhook outage, verify **API server stability and critical workloads** first rather than blindly restarting components:

- Are webhook Service/Endpoints healthy with valid TLS certificates?
- Are policy controller Pods/replicas/PDBs/tolerations Ready?
- Are NetworkPolicies, DNS, or node rules blocking API-to-webhook calls?
- How are `failurePolicy`, timeouts, and match scopes behaving?
- Is there a bootstrap deadlock where admission blocks recovery of the engine's own Pods?
- Did a recent release modify webhook configs or CA bundles?

Distinguish **"policy evaluated and denied"** from **"API server could not reach engine."** Rolling back the policy engine needs platform-owner coordination to keep other security controls intact.

### 14.10. Scenario I — HPA Scales Up Yet New Pods Are Blocked by Policy

Suppose HPA scales a Deployment from 3 to 8 replicas and the ReplicaSet requests new Pods. After the namespace switches to `enforce=restricted`, the old template fails admission:

~~~text
HPA desiredReplicas = 8
Deployment spec.replicas = 8
Ready Pods stay = 3
ReplicaSet Events = FailedCreate due to policy violation
~~~

**This is not an HPA tuning flaw.** Remediate the Pod template or apply a controlled exception; raising `maxReplicas` does nothing. The same applies when DaemonSets respond to new nodes, Jobs/CronJobs hit schedules, or Pods recreate after node failure.

### 14.11. Scenario J — New Policy Breaks Operator Child Pods

An Operator Deployment may pass `restricted`, yet **custom resources reconciled by the operator** generate child Pods lacking `securityContext`. Therefore:

- Inspect both the operator Pod and **operator-generated workload Pods**.
- Check operator API/version options for injecting child `securityContext`.
- If a third-party chart lacks support, engage the vendor/maintainer instead of patching live Pods that controllers overwrite.
- Test upgrades/rollouts through full operator reconciliation, not just `helm lint`.
- Any necessary exception must scope strictly to generated workloads with a remediation deadline.

### 14.12. Incident Response When Exception Abuse Is Suspected

If signs suggest a workload is exploiting an overly broad exemption:

1. Open an incident recording policy/exception IDs, scope, owners, timestamps, and live revisions.
2. Restrict edit rights on exception objects and preserve audit evidence.
3. Identify which Pods were admitted under the exception; inspect logs/runtime/SA/Secrets within authorized scope.
4. Narrow or revoke the exception through change/incident workflows without causing unplanned outage to critical systems.
5. If Secrets/credentials may be exposed, coordinate revocation/rotation rather than only patching policy.
6. Fix root causes in approvals, scope matching, and automated expiry checks.
7. Re-run negative tests and confirm live enforcement.
8. Conduct a blameless postmortem focused on systemic safeguards.

Never paste full Secrets or private registry credentials into tickets or chat, even when documenting abuse scope.

## 15. Case Study: How a Legacy Agent Exception Weakened an Entire Namespace

### 15.1. Initial Architecture

An operations team runs three workload groups:

~~~text
Namespace payments:
  payment-api (Deployment, non-root)
  payment-worker (Deployment, non-root)

Namespace telemetry-system:
  telemetry-agent (DaemonSet, older vendor image)
  telemetry-collector (Deployment, non-root)

Namespace platform-system:
  CSI/CNI/system controllers under separate permissions
~~~

Security prepares `policy-pack-v2.4.0`:

~~~text
Target:
  application namespaces enforce=restricted
  warn/audit=restricted prior to enforce

Goal:
  block unapproved hostPath,
  privilege escalation, missing seccomp, and excessive capabilities
~~~

The vendor `telemetry-agent` reads host logs via read-only `hostPath`. **PSS `restricted` forbids `hostPath`**, so new Pods fail admission once `enforce=restricted` takes effect. While an exception may be justified here, it does **not** mean every Pod in the namespace should run `privileged`.

### 15.2. The Mistake

To "unblock rollout," an engineer alters namespace labels:

~~~yaml
# RISK ANALYSIS EXAMPLE — DO NOT APPLY.
metadata:
  name: telemetry-system
  labels:
    pod-security.kubernetes.io/enforce: privileged
~~~

Consequences:

- `telemetry-agent` passes PSA, but **every Pod in `telemetry-system`** now falls under `enforce=privileged`.
- Other workloads like `telemetry-collector` or future deployments lose PSA guardrails.
- External policy engines might block some issues, yet **never assume** full overlap with PSS.
- Any actor with Pod create rights in that namespace can exploit the relaxed tier.
- No automatic expiration exists; the label lingers long after the vendor fixes its image.

The mistake was **loosening an entire namespace to solve one workload's requirement** without evaluating blast radius.

### 15.3. Half-Measure: Adding an Exception Only in Another Engine

The team tries defining `EX-2026-042` in a separate policy engine:

~~~text
policy engine exemption:
  workload=telemetry-agent
  control=deny-hostPath
  expiry=2026-12-01
~~~

Yet PSA on the namespace still enforces `restricted`. Admission stays **DENY** because PSA rejects `hostPath` independently of that engine. This is not an exception bug: **overlapping admission layers must align**.

### 15.4. Proper Two-Path Remediation

**Path A — Preferred: Eliminate the Exception:**

1. Check whether the vendor supports log APIs, CSI mounts, or hostPath-free collection.
2. Upgrade the agent/image to satisfy `restricted` if feasible.
3. Test the DaemonSet on a canary node pool and verify log completeness.
4. Keep PSA `restricted` and close the exception request once unnecessary.

**Path B — Controlled Exception When Immediate Fixes Aren't Possible:**

1. Isolate `telemetry-agent` into a **dedicated platform-managed namespace** if architecture permits, separate from normal apps.
2. Pick the tightest PSS tier supporting the requirement—with read-only `hostPath` and no privileged flag, evaluate **`baseline` instead of `privileged`** if supported by rules and backend behavior.
3. Retain **`warn/audit=restricted`** to preserve visibility and remediation tracking.
4. Restrict **who can create Pods/DaemonSets** in that namespace via RBAC/admission.
5. Minimize `ServiceAccount` rights, constrain node placement, tighten network/runtime exposure, and verify CNI/`hostNetwork` behavior.
6. Record ID, owner, approvals, expiry, approved image digest, and ticket.
7. Alert before expiration and ensure automation/owners handle revocation.
8. Verify both allowed legacy Pods and that unrelated Pods **cannot abuse the wider namespace boundary** under actual tenancy/admission rules.

**Even with PSA `baseline` in a dedicated namespace, protection relaxes for every Pod inside that namespace.** Never call it a "single-Pod exception" when namespace is the enforcement boundary; document residual risk and compensating controls.

### 15.5. How the Corrected Release Can Be Recorded

~~~text
Policy pack v2.4.0:
  application namespaces = enforce restricted
  telemetry-agent namespace = baseline + warn/audit restricted
  temporary exception record EX-2026-042

Controls:
  tight namespace RBAC
  dedicated ServiceAccount
  approved image digest
  tested logging/network controls
  dedicated node pool if required

Review:
  vendor remediation deadline
  expiry at 2026-12-01 UTC
  weekly metrics + pre-expiry alerts
  verify live and Git removal post-fix
~~~

Once the vendor removes `hostPath` in a newer agent:

1. Deploy the new image to staging/canary under `restricted`.
2. Verify complete telemetry and stable performance.
3. Roll out, delete the exception from Git, and verify live cluster removal.
4. Return the namespace to `restricted` or migrate the workload to a standard namespace.
5. Verify a dry-run `hostPath` Pod is once again **denied** under `restricted`.
6. Archive the risk record with test evidence, audit logs, and commit hash.

### 15.6. Missing the Deadline

Never secretly renew an exception just because the app works. Responsible choices:

- Complete the planned image/design remediation.
- Obtain fresh approval for a short extension after re-evaluating compensating controls.
- If risk becomes unacceptable, plan workload retirement or migration through incident/change channels.
- Enforce real TTLs or auditable manual revocation controls.

**Both availability and security require accountable owners.** Let an unmonitored expiry break critical Pod creation and you trigger an outage; silently relax cluster-wide policy out of fear of outages and you create latent security exposure.

### 15.7. Lessons Learned

- Namespace `enforce` is a **shared security boundary**, not a per-DaemonSet toggle.
- An allow/exception in one engine cannot override a PSA `deny` in another layer.
- Where an exception is enforced and how scope matches matter as much as its text.
- Paper deadlines mean nothing without technical enforcement and ownership.
- Restoring posture requires running **negative deny tests** after revocation—not merely closing a ticket.

## 16. Common Misconceptions About Policy Versioning and Exceptions

**"Policy in Git means the cluster enforces it."** False. Verify GitOps sync, live labels/objects, and admission behavior.

**"Putting a version in the filename suffices for auditing."** False. You need commits/tags, stable rule IDs, change approvals, engine compatibility, and deployment revisions.

**"PSS version always equals Kubernetes cluster version."** False. PSA can pin older supported PSS versions to avoid unexpected shifts.

**"Using `latest` is always safest."** False. Cluster upgrades can shift standard rules; test compatibility and roll out intentionally.

**"Pinning PSS forever is safest."** False. Old standards miss newer hardening controls; plan scheduled version bumps.

**"PSA `warn` blocks non-restricted Pods."** False. `warn` only emits warnings; `enforce` determines rejection.

**"PSA `audit` rejects Pods."** False. `audit` only records violations without denying requests.

**"Turning on `restricted` deletes existing non-compliant Pods."** False. PSA acts at admission; running Pods can stay up.

**"A Pod just needs a `skip-psa` annotation."** False. PSA recognizes no such ad-hoc Pod annotation.

**"One engine's exception overrides all PSA denials."** False. Independent admission layers can still deny the request.

**"`enforce=privileged` exempts only the legacy Pod."** False. It lowers protection across the entire namespace.

**"A dedicated exception namespace equals a single-Pod exception."** False. You must control who else can deploy there.

**"Developer-added annotations prove an exception was approved."** False. Untrusted actor metadata is not authorization.

**"Writing `expiresAt` makes Kubernetes auto-revoke the exception."** False. A controller, admission check, or automation must enforce it.

**"Ticket status `Expired` proves the exception is inactive live."** Uncertain. Verify live cluster state and run negative tests.

**"Auto-renew without review if remediation slipped."** False. Fresh risk acceptance and a new deadline are required.

**"Passing positive policy tests proves enforcement works."** False. A disabled engine also admits valid Pods; run negative tests.

**"All warnings become Kubernetes Event objects."** False. Client warnings, audit annotations, and Events operate separately.

**"Webhook `failurePolicy: Ignore` is the same as PSA `warn`."** False. One handles webhook reachability errors; the other is a PSS mode.

**"`failurePolicy: Fail` is always best everywhere."** False. Balance availability, scope, HA, and recovery deadlocks.

**"Testing Deployments covers workload security."** False. Jobs, CronJobs, DaemonSets, init/ephemeral containers, and operator child Pods need coverage too.

**"Reading Secret values is needed to audit `securityContext`."** False. Audit Pod specs/metadata with least privilege and protect credentials.

**"Policy rollback means all violating Pods are fixed."** False. Re-verify live objects, scopes, exceptions, and SLOs.

**"Flipping `enforce` cluster-wide finishes rollout faster."** Often causes outages when replacements or scale-ups fail.

**"Exceptions have nothing to do with RBAC."** False. Who can modify admission policies, namespace labels, or exceptions is core security.

**"Policy code doesn't need testing per engine version."** False. CRDs/APIs/semantics can break across upgrades.

**"Restricted Pods have zero image vulnerabilities."** False. PSS never replaces image scanning, signing, or runtime protection.

**"HPA raised desired replicas and Pods aren't spawning—must be out of nodes."** Not necessarily. ReplicaSet Pod creation may be failing admission.

**"Taints and NetworkPolicy fully contain `hostNetwork`/privileged Pods."** False. Verify CNI/runtime/host boundaries and apply defense in depth.

**"Removing the exception from Git immediately revokes it live."** False if sync/controllers failed or another grant remains active.

**"Adding a deny-all policy eliminates the need for exceptions."** Unhelpful. Breaks workloads, while cross-engine semantics vary; design order and scope carefully.

**"An `Approved` label guarantees the app runs."** False. Reconciliation may fail, PSA may still deny, or the app may crash at startup.

**"More denials equals higher security compliance."** False. Goal is risk reduction, low false positives, healthy SLOs, and proven active controls.

## 17. Self-Check Exercises with Suggested Answers

### Exercise 1 — Policy Source Version vs. PSS Version

Git policy pack carries tag `v2.4.0`, while namespace PSA sets `enforce-version: v1.30`. Do these numbers share the same versioning system?

**Suggested Answer:** No. `v2.4.0` is the organization's policy bundle revision; `v1.30` is the PSS version evaluated by PSA. Engine controllers and the Kubernetes server also carry separate versions.

### Exercise 2 — Why Pin PSS?

A cluster upgrades Kubernetes versions while a namespace uses `enforce-version: latest`. Why can behavior shift even with unchanged YAML?

**Suggested Answer:** `latest` pulls the server's newest PSS specification, whose checks evolve across releases. Pinning a supported version controls rollout behavior, paired with a planned schedule to test and bump pins.

### Exercise 3 — Reading Three Labels

A namespace has:

~~~yaml
pod-security.kubernetes.io/enforce: baseline
pod-security.kubernetes.io/warn: restricted
pod-security.kubernetes.io/audit: restricted
~~~

Will a Pod passing `baseline` yet violating `restricted` definitely be denied?

**Suggested Answer:** Not by this PSA `enforce` setting. It can be admitted with warnings/audit logs, though other admission rules might still deny it.

### Exercise 4 — Enforce Restricted

The lab namespace switches to `enforce=restricted`; a Pod sets `allowPrivilegeEscalation: true` and omits seccomp. Expected outcome?

**Suggested Answer:** Denied by PSA if cluster/version/exemptions align, because it violates `restricted`. Test safely using `kubectl apply --dry-run=server`.

### Exercise 5 — Old Pods Still Running

After moving a namespace to `restricted`, an old root Pod remains `Running`. Is PSA broken?

**Suggested Answer:** Insufficient to conclude that. PSA works at admission and does not kill existing Pods. Dry-run a new violating Pod and monitor rollout replacements.

### Exercise 6 — Homegrown Exception Annotation

A developer adds `security.example.com/skip-psa: "true"` to a Pod. Does PSA skip `restricted` checks?

**Suggested Answer:** No. PSA ignores arbitrary custom annotations. Custom exceptions require a trusted admission engine with verified ownership rules.

### Exercise 7 — Who Manages Exceptions?

A dev team can deploy Deployments and also edit all exception objects. What is the weakness?

**Suggested Answer:** Actors needing to bypass policy can self-approve exceptions. Separate requesters from security/platform approvers and lock down exception RBAC.

### Exercise 8 — Written Expiry Unchecked

YAML states `expiresAt: 2026-12-01`, yet no controller reads that field. On Dec 2 the exception still works. Assessment?

**Suggested Answer:** The exception **lacks genuine expiration enforcement**. Implement admission/controller/CI+reconciler TTL checks and verify post-expiry denial.

### Exercise 9 — Two Admission Layers

Kyverno grants an exception for a missing seccomp Pod while PSA `enforce=restricted` remains active. Is the Pod admitted?

**Suggested Answer:** PSA can still deny it; an allowance/exception in another engine cannot override PSA. Either fix the Pod or align scopes validly across both layers.

### Exercise 10 — Namespace-Level Exception

One DaemonSet needs `hostPath`, so the team sets the whole namespace to `enforce=privileged`. Name three risks.

**Suggested Answer:** Every Pod in the namespace loses PSA constraints; anyone with Pod create access can abuse it; no TTL/ownership limits apply; other engines might not fill every gap. Prefer eliminating `hostPath` or tightening exception scope.

### Exercise 11 — Negative Testing

A policy forbids `privileged: true`. Testing a normal Pod shows it gets admitted. Does that prove the policy enforces?

**Suggested Answer:** No. You need an intentionally invalid manifest **denied** under `enforce`, alongside scope and engine-health checks.

### Exercise 12 — CI Exception Boundary Tests

An exception targets Deployment X in namespace A. List three negative tests.

**Suggested Answer:** Workload Y in A is denied; Deployment X in namespace B is denied; Pod X violating a different control is denied; also check expired TTLs and spoofed annotations.

### Exercise 13 — Role of GitOps

Git specifies `enforce=restricted` while the live namespace shows `baseline`. Is a merged PR enough to confirm enforcement?

**Suggested Answer:** No. Inspect GitOps sync/health, revision, live labels, API audits, and run a negative admission test—this indicates drift.

### Exercise 14 — Deleting an Exception in Git

You delete an exception file in Git while the GitOps controller is paused. Can you mark it "revoked"?

**Suggested Answer:** No. The live cluster may still retain the exception resource. Reconcile/remove it live, then confirm via negative tests and audits.

### Exercise 15 — Pinning an Unsupported Version

A lab runs a Kubernetes release older than the copied `v1.30` PSS version. What should you do?

**Suggested Answer:** Check server version, pick an actually supported and owner-approved PSS version, and avoid forcing invalid labels or faking test results.

### Exercise 16 — Dry-Run Limits

A Pod passes `kubectl apply --dry-run=server`. Can you conclude it will reach `Ready` on a node?

**Suggested Answer:** No. Dry-run skips image pull, scheduling, CSI mounts, networking init, and readiness probes. Run safe lab/workload tests on an authorized cluster.

### Exercise 17 — Admission Modes During Rollout

A legacy namespace currently runs `warn/audit=restricted` and shows many violations. Should `enforce=restricted` be turned on immediately?

**Suggested Answer:** First inventory workloads, remediate Pod templates, check operator-generated Pods, pilot a canary, monitor SLOs, and handle approved exceptions. Flipping `enforce` immediately risks stalling replacements and Jobs.

### Exercise 18 — HPA Scaling Failures

HPA `desired=10`, Deployment `Available=4`; ReplicaSet Events show PodSecurity violations. Should you raise `maxReplicas`?

**Suggested Answer:** That does not fix the cause. HPA already asked to scale; admission blocks new Pods. Fix `securityContext` or issue a reviewed narrow exception, then monitor `Available`.

### Exercise 19 — Indirect Pod Creation

An Operator Deployment passes `restricted`, yet child Pods it spawns get denied. Why did CI miss this?

**Suggested Answer:** CI tested only the Operator Deployment manifest, not generated child Pod templates or CRD-driven workloads. Test full reconciliation in a sandbox across operator versions/values.

### Exercise 20 — PSS Tiers

A team claims passing `baseline` means an app meets all minimum org security standards. Can you trust that claim?

**Suggested Answer:** No. `Baseline` covers limited Pod fields; org policies may require `restricted`, image signatures, RBAC, NetworkPolicy, runtime logging, and app controls.

### Exercise 21 — Label-Based Policy Bypass

An admission engine skips Pods carrying `security-reviewed=true`, while all developers can set labels. Why is this unsafe?

**Suggested Answer:** Deployers can attach that label themselves to bypass checks. Matching must rely on protected identities, ownership, or tamper-resistant exception records.

### Exercise 22 — Single-Control Exception

A Pod holds a 14-day exemption for seccomp yet simultaneously sets `privileged: true`. Should it pass because its exception is `Approved`?

**Suggested Answer:** No. The exception applies only to seccomp; the `privileged` prohibition remains enforced—negative tests confirm this boundary.

### Exercise 23 — Timestamp Format

An exception sets `expiresAt: 2026-12-01 09:00` with no timezone. What is the risk?

**Suggested Answer:** Ambiguity between UTC and local timezones; standardize on ISO 8601 with `Z`/offset, define cutoff semantics, and test without altering node clocks.

### Exercise 24 — Exception Approvals

A service owner opens a PR, self-approves it, and edits the production exception CRD directly. Which controls failed?

**Suggested Answer:** Independent review, separation of duties, RBAC limits on exception resources, scope/TTL validation, and auditing.

### Exercise 25 — Expiring Critical Exceptions

An exception is about to expire, remediation slipped, and revoking it will halt Pod replacement for a critical app. Correct action?

**Suggested Answer:** Escalate before expiry; perform a risk re-review, accelerate remediation or issue a short approved renewal, and establish availability/rollback plans. Never silently renew forever or disable cluster enforcement.

### Exercise 26 — Policy Release Rollback

A new policy release accidentally blocks a production Job. Should you drop every namespace to `privileged`?

**Suggested Answer:** No. Identify the exact rule/version/scope, roll back the scoped policy release with approval or fix the Job, keep unrelated controls intact, and verify SLOs and tests.

### Exercise 27 — Webhook Fail vs. Ignore

A policy webhook goes unreachable. Does `failurePolicy: Ignore` guarantee zero security regression?

**Suggested Answer:** No. Failures are bypassed, weakening enforcement; configure alerts, HA/recovery, and deliberate risk choices. `Fail` prioritizes blocking at the expense of availability risk.

### Exercise 28 — Missing PSA Audit Terminal Output

A namespace sets `audit=restricted`, yet deployers see no terminal warnings. Is audit broken?

**Suggested Answer:** Not necessarily. Audit logs and client warnings follow different paths; inspect the audit pipeline and relevant test events.

### Exercise 29 — Policy Engine Upgrades

After upgrading the policy engine, some exception CRDs stop matching. Why pin versions in a compatibility matrix?

**Suggested Answer:** Schemas, behaviors, and feature gates evolve; test policy pack + engine/CRD + Kubernetes + workload versions together before rollout.

### Exercise 30 — Helm Value Differences

Staging Pods pass `restricted`, yet production Pods get denied post-render. Name two causes.

**Suggested Answer:** Different values omit `securityContext`; different sidecars/init containers are injected; PSS/engine versions differ; Helm hooks or operator-generated workloads weren't tested with prod values.

### Exercise 31 — Security Telemetry

Denial counts drop to zero after deployment. Does that guarantee stronger security?

**Suggested Answer:** No. Either all workloads comply or the engine failed open, crashed, or stopped matching. Run negative tests, check live engine health, and detect drift.

### Exercise 32 — Sensitive Audit Logs

A tester enables `RequestResponse` auditing across all Secrets to log policy evidence. Why is this risky?

**Suggested Answer:** Request/response bodies can expose plaintext Secret values or tokens. Audit minimal metadata, enforce redaction, restrict RBAC, and bound retention.

### Exercise 33 — Shared Exception Namespaces

A legacy app gets its own `baseline` namespace, yet another dev team also gets `create pods` there. Why isn't the exception narrow?

**Suggested Answer:** `baseline` covers all Pods in the namespace, letting the second team deploy looser workloads. Restrict tenancy/RBAC, add layered admission rules, and document residual risk.

### Exercise 34 — Protecting Policy Controllers

A `Fail` webhook's own Pod gets denied during restart by a newly tightened policy. Consequence and prevention?

**Suggested Answer:** Bootstrap deadlock causing admission outage. Test controller recovery paths, run HA replicas, and scope exemptions carefully without stripping production validation.

### Exercise 35 — Change-Chain Investigation

Day 1 merges a new policy pack; Day 2 GitOps sync fails; Day 3 an engineer manually switches a namespace to `privileged`; Day 4 a privileged Pod enters. What evidence should you gather?

**Suggested Answer:** Git commits/tags/approvals; GitOps sync logs; namespace label history; API audit actor/timestamps; policy engine/PSA health; admitted workloads and risk impact. Restore source of truth and re-verify denial.

### Exercise 36 — Verifying Revocation

After deleting an exception CRD and verifying it is gone, can you skip negative tests?

**Suggested Answer:** No. Overlapping exceptions, loose namespace policies, or fail-open engines could persist. Verify legacy violating Pods now fail and valid Pods still pass.

### Exercise 37 — Warnings Are Not a Score

Namespace A emits 100 `restricted` warnings from a looping Job; Namespace B has 1 warning on a privileged workload. Should remediation prioritize strictly by count?

**Suggested Answer:** No. Prioritize by severity, blast radius, data sensitivity, workload type, real exposure, and remediation feasibility.

### Exercise 38 — Dropping Admission Because Runtime Exists

A cluster runs strong runtime threat detection, so ops plans to disable PSA. Wise move?

**Suggested Answer:** Runtime detection and admission are complementary layers. Admission prevents risky configs up front; runtime catches live behavior. Neither replaces the other.

### Exercise 39 — Signed Policy Source with Expanded Scope

A policy pack is validly signed, yet a merged PR broadened scope from namespace A to all namespaces. Does the signature prove the policy is safe?

**Suggested Answer:** No. Signatures verify origin/integrity under a trust model, not policy appropriateness. Semantic diffs, tests, security review, and approvals remain essential.

### Exercise 40 — Capstone Scenario

Cluster A runs PSA `restricted` `v1.30`; newer Cluster B uses `latest`; `policy-pack-v2.4.0` shipped with a legacy-agent exception. On Cluster A positive tests pass; on B operator-spawned Pods get denied even though the exception registry says `Active`. In what order do you investigate?

**Suggested Answer:** Confirm live manifests and actual policy/engine/PSS versions per cluster; read the exact deny reason; check whether PSA denies independently of the exception engine; inspect operator-generated child Pods vs. base templates; check GitOps drift, exception scope, and expiry; remediate workloads or apply an approved scoped adjustment; verify positive/negative tests in matching staging before production rollout. Never drop to `privileged` or add wildcard exceptions.

## 18. Policy Release and Exception Governance Checklist

### 18.1. Before Changing Policy

- [ ] Policy has a clear ID, control description, severity, owner, and business rationale.
- [ ] API/admission domain identified: Pod Security Standards, CEL policy, policy engine, or RBAC/NetworkPolicy.
- [ ] Affected workloads/Pod templates inventoried by namespace and owner.
- [ ] Pods, Deployments, StatefulSets, DaemonSets, Jobs, CronJobs, operator child Pods, and init/ephemeral containers reviewed where applicable.
- [ ] Current namespace `enforce`, `warn`, `audit` levels and pinned PSS versions documented.
- [ ] Cluster/Kubernetes version, policy engine/API/CRD versions, and workload image versions identified.
- [ ] Planned PSS version upgrade path exists rather than letting `latest` cause unexpected drift.
- [ ] Wildcard scopes or `privileged` avoided without strong justification and special sign-off.
- [ ] Least-privilege metadata audited without dumping Secret values.

### 18.2. Authoring Policy-as-Code

- [ ] Policy source stored in Git source of truth with clear revisions/tags.
- [ ] PR includes security/platform review, change summary, and linked risk/ticket.
- [ ] Test suite includes positive, negative, and boundary cases.
- [ ] CI evaluates Helm/Kustomize rendered manifests rather than base inputs alone.
- [ ] Tested against the exact Kubernetes + engine + CRD + policy pack version matrix slated for rollout.
- [ ] Negative tests verify denials under `enforce`, preventing silent engine disablement.
- [ ] Relevant update/patch paths and workload controller behaviors tested.
- [ ] Release notes, changelog, migration guide, and rollback target prepared.
- [ ] Test fixtures, CI logs, and artifacts contain zero real credentials/Secrets/tokens.
- [ ] Ownership matrix maps which controls belong to PSA vs. other engines.

### 18.3. Before Moving Warn/Audit to Enforce

- [ ] Warnings and audit violations inventoried and triaged by severity.
- [ ] Common Pod templates remediated for compliance.
- [ ] Canary namespace/wave validated live Pod admission and SLOs.
- [ ] Tested across rolling updates, autoscaling, Pod restarts, node failures, and Job schedules.
- [ ] Plans and approved exceptions established for legacy agents/third-party operators.
- [ ] Verified policy webhooks cannot deadlock their own recovery Pods.
- [ ] Webhook HA, `failurePolicy`, timeouts, and audit alerting reviewed.
- [ ] Service owners notified of switch timing with on-call contacts ready.
- [ ] Narrow-scope rollback ready without disabling cluster security broadly.
- [ ] Live enforcement verified via namespace labels, policy resources, and dry-run negative tests.

### 18.4. Before Approving an Exception

- [ ] Request specifies an exact policy ID/control rather than exempting an entire bundle.
- [ ] Demonstrates why immediate workload/image remediation via lower-risk design isn't feasible.
- [ ] Scope constrained to cluster/namespace/workload/image/`ServiceAccount` as supported by the engine.
- [ ] Developer-editable Pod labels/annotations are not accepted as sole authorization proof.
- [ ] Owner, risk acceptance, independent approvers, and tracking ticket clearly recorded.
- [ ] Short ISO 8601 UTC/offset expiration and remediation deadline defined.
- [ ] Compensating controls tested rather than merely listed.
- [ ] RBAC on exception objects locked down to authorized actors.
- [ ] Automation/controller **enforces actual expiry** rather than just sending reminder emails.
- [ ] Pre-expiry review calendar and emergency renewal rules established.
- [ ] Confirmed PSA/other engines won't keep blocking the exempted control unintentionally.
- [ ] Shared `privileged` namespaces avoided when only one workload needs relaxation.

### 18.5. While an Exception Is Active

- [ ] Git/registry exception record matches live resource reconciled by the policy engine.
- [ ] Target workload passes **only the approved control**.
- [ ] Unrelated workloads/namespaces/images/controls **are not exempted**.
- [ ] Logs audit policy ID + exception ID, timestamps, and applied scope.
- [ ] Alerts watch for upcoming expirations, orphaned owners, and repeated renewals.
- [ ] Policy engine health and fail-open conditions monitored.
- [ ] Workload replacement/rollouts tested rather than assuming existing `Running` Pods suffice.
- [ ] All exception edits go through reviewed PRs, never ad-hoc live patches.
- [ ] Incident revocation plan accounts for operational availability impact.

### 18.6. Upon Revocation or Expiration

- [ ] Workload updated to pass enforced policy without an exception.
- [ ] Record removed from source of truth via approved PR.
- [ ] Reconciler verified to have removed/disabled the live exception, not just closed the ticket.
- [ ] Negative test run: old violating manifest is rejected post-expiry/revocation.
- [ ] Positive test run: compliant manifest remains admitted.
- [ ] No overlapping grants/exceptions remain allowing the deviation.
- [ ] Namespace labels restored to approved policy level/version.
- [ ] No unintended legacy Pods continue spawning.
- [ ] Audit trail captures closure time, approver, and verification evidence.
- [ ] Residual dedicated namespaces/node pools cleaned up for cost and risk hygiene.

### 18.7. During a Policy Incident

- [ ] Confirm exact kubeconfig context and namespace before making changes.
- [ ] Read admission outputs and ReplicaSet/Job/controller events rather than searching only for rejected Pods.
- [ ] Distinguish PSA denial, webhook denial, webhook outage, RBAC Forbidden, quotas, and API validation.
- [ ] Check active policy pack, pinned PSS version, engine version, and GitOps revision.
- [ ] Never drop cluster-wide `enforce` to `privileged` as a hasty fix.
- [ ] Never delete admission webhooks or control-plane settings without approval.
- [ ] Choose template remediation or an approved scoped policy rollback.
- [ ] If an emergency exception is required, enforce timebox, owner, approval, and positive/negative tests.
- [ ] Post-recovery, verify Deployment `Available`, HPA behavior, and request SLOs.
- [ ] Postmortem targets systemic release/test/exception governance fixes, not just surface symptoms.

## 19. Summary and Sustainable Operations Model

### 19.1. Four Questions Every Policy Release Must Answer

| Question | Minimum Evidence |
| --- | --- |
| **Which policy?** | Policy ID, Git commit/tag, PSS/engine/API versions |
| **Where and in which mode?** | Namespace/cluster scope, `enforce`/`warn`/`audit`, live resources |
| **Who is exempt, from what, until when?** | Exception ID, workload/SA/control scope, owner, approvers, enforced expiry |
| **How do we know it works?** | Positive/negative tests, GitOps sync, admission telemetry, app SLOs |

Missing any one of these leaves changes hard to audit, hard to roll back, and prone to surprising teams during rolling updates or node failures.

### 19.2. Mental Formula for Exceptions

Measure an exception not by how many YAML fields it contains, but by:

~~~text
Controlled Exception =
  narrowest feasible scope
  + specific control
  + trusted approval authority
  + finite time window
  + tested compensating controls
  + live admission/engine enforcement
  + post-revocation verification evidence
~~~

Having ID/approval/expiry text without **real enforcement** leaves governance incomplete; matching every Pod lacks minimal scope even if the window is one day.

### 19.3. Connection to Kubernetes Desired-State Model

Policy-as-code and exceptions require the same reconciliation loop as app workloads:

~~~mermaid
flowchart TD
    SOURCE["Git: reviewed policy + exceptions"] --> CI["Tests, risk approvals, version"]
    CI --> RELEASE["Policy release"]
    RELEASE --> RECON["GitOps / controller reconcile"]
    RECON --> LIVE["Live admission state"]
    LIVE --> WORKLOAD["Pod/Deployment/Job lifecycle"]
    WORKLOAD --> SIGNAL["Policy violations + SLO + audit"]
    SIGNAL --> REV["Review / remediation / expiry"]
    REV --> SOURCE
~~~

**Desired policy** matters only when **actual admission** converges without drift and **outcomes** are observed. An expiring exception must be revoked from the live cluster, not just closed in a ticket.

### 19.4. Conclusion

Policy versioning and controlled exceptions are **security change governance**, not just authoring rules in YAML. Kubernetes provides Pod Security Standards/Admission (`privileged`, `baseline`, `restricted` paired with `enforce`, `warn`, `audit`), while external engines add custom constraints. Every mechanism carries its own **scope, versioning, execution path, and limits**, so an exception approved in one engine **never overrides** a denial from another layer.

Well-run policy is **versioned in Git**, validated on rendered manifests, rolled out through canaries/waves, observed across both denials and SLOs, paired with rollback paths, and guarded against drift. Exceptions are credible only when scoped to **the right workload, right control, right namespace, backed by independent approval, enforced expiry, and verified revocation**. Never rely on self-declared annotations, wildcards, `privileged` namespaces, or deleted webhooks to hurry past a legacy Pod.

In Kubernetes environments where Pods continuously churn through Deployment rollouts, HPA, scheduling, node failures, and Job controllers, policy shifts can impact **application resilience** unexpectedly. Uniting policy-as-code, RBAC, admission, networking, storage, Secret governance, auditing, and desired-state operations safeguards workloads while keeping **deployment, observability, incident recovery, and exception revocation safe and verifiable**.
