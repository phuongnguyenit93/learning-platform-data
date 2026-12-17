# Pod Security Admission with enforce, audit, and warn

## 1. Deployment Problem: Keeping Dangerous Pods Out at the Admission Gate

A development team is preparing to deploy an API onto Kubernetes. The application was built using an image with a fixed digest, scanned for vulnerabilities, and verified for provenance; however, the manifest still contains `privileged: true`, a `hostPath` pointing to the node filesystem, and a process running as UID 0. CI issued warnings, yet at deployment time an account authorized to create Pods can still send that dangerous configuration to `kube-apiserver`.

To guard the boundary **before a Pod is accepted**, Kubernetes provides **Pod Security Admission (PSA)**, a built-in admission controller that enforces **Pod Security Standards (PSS)** at the namespace level. PSA has three independent modes:

- **`enforce`**: rejects Pods that do not meet the configured PSS level.
- **`audit`**: adds an annotation to the **API audit event** for violations; **does not reject on its own**.
- **`warn`**: returns a warning to the client/API requester; **does not reject on its own**.

A mature rollout does not enable `restricted` in `enforce` mode across all namespaces immediately. A safer approach is to inventory workloads, run **`warn` and `audit` at the target level**, fix non-compliant Pod templates, test with server-side dry-run and canaries, and gradually raise `enforce`. Crucially, changing namespace labels does not restart or evict old Pods; it primarily affects **future admission requests**.

This lesson belongs to the **Deployment Controls** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module: building container security thinking from image design, SBOM/CVE, and registries to Linux privileges, secrets, Pod/Kubernetes controls, runtime monitoring, and incident response. The lesson focuses on **one specific mechanism: PSA and coordinated use of enforce/audit/warn**, with configuration examples, verification methods, non-destructive labs, and operational runbooks.

> **Key Takeaway:** `enforce` decides **whether a Pod passes admission**; `warn` shows issues to the requester; `audit` serves monitoring and auditing. All three rely on PSS, yet **do not replace** Kubernetes RBAC, image verification, network policies, secret management, business policy, or actual protection enforced by the kernel/container runtime.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish between PSS (the standard set), PSA (the admission mechanism), other policy engines, and the legacy PodSecurityPolicy.
2. Accurately explain the difference between `enforce`, `audit`, and `warn`, including when they are configured at **different levels**.
3. Apply and read namespace labels `pod-security.kubernetes.io/<mode>` and `<mode>-version`, understanding `latest` versus version pinning.
4. Distinguish admission outcomes of **direct Pods** versus **Deployment, StatefulSet, DaemonSet, and Job/CronJob templates**.
5. Predict the impact of raising policy on a namespace with existing Pods, controllers, rollouts, and autoscaling.
6. Design a transition workflow from observation to enforcement, including dry-run and rollback without widening privileges.
7. Understand cluster-wide defaults, exemptions by usernames/runtimeClasses/namespaces, and the risk of mistakenly exempting controller identities.
8. Apply PSS Baseline and Restricted according to the exact Kubernetes version, without assuming PSA checks all aspects of container security.
9. Complete logic simulation labs, read-only metadata inspection, controlled server-side dry-runs, and audit/incident drills.
10. Produce checklists and evidence for auditable policy rollouts.

## 2. PSS, PSA, and the Admission Chain: Three Concepts to Distinguish

### 2.1. Pod Security Standards (PSS)

PSS describes **which Pod configurations are allowed** across three standard levels:

| Level | Meaning | Example Use Case |
|---|---|---|
| `privileged` | Level virtually unrestricted by PSS | Specialized system workloads managed separately |
| `baseline` | Blocks configurations with obvious privilege escalation potential | Minimum step for most applications |
| `restricted` | Applies stricter hardening best practices, reducing compatibility with legacy apps | Standard application workloads after manifests are fixed |

These are **cumulative rule sets**: `restricted` includes `baseline` restrictions and adds conditions such as non-root, seccomp, Linux capabilities, privilege escalation, and volume types, depending on the PSS version.

### 2.2. Pod Security Admission (PSA)

PSA is Kubernetes' **built-in admission controller** (stable since v1.25), applying PSS at the **namespace** level for Pod/workload-related requests. It is configured via namespace labels and optional control-plane defaults/exemptions. PSA **does not automatically mutate** Pods to comply with policy; it evaluates and returns outcomes according to the mode.

### 2.3. Other Policy Engines

Kyverno, OPA/Gatekeeper, ValidatingAdmissionPolicy, image-signature policies, IAM/RBAC, and security scanners can complement PSA with custom rules, such as:

- Allowing only trusted image registries/digests/signers.
- Requiring requests/limits, labels, owners, or NetworkPolicy.
- Blocking unapproved `ServiceAccount` or external secret providers.
- Restricting `hostPath` more granularly by workload and platform policy.

**PSA should not be treated as a replacement for all other admission policies.** It is an intentionally scoped standard set, without "arbitrary custom Python rules" inside namespace labels.

### 2.4. PodSecurityPolicy (PSP) Has Been Removed

PSP was the legacy admission mechanism removed from Kubernetes in v1.25. PSA/PSS is the built-in successor for general Pod security levels, yet **does not cover every capability of PSP**. When migrating, inventory specialized policies and adopt another admission solution where PSS does not cover them.

## 3. Pod Admission Flow

~~~mermaid
flowchart TD
  SOURCE["GitOps / kubectl / controller"] --> API["kube-apiserver receives request"]
  API --> AUTHN["Authentication"]
  AUTHN --> AUTHZ["RBAC / authorization"]
  AUTHZ --> MUT["Mutating admission / defaults per config"]
  MUT --> PSA["Pod Security Admission evaluates PSS"]
  PSA --> ENF{"enforce policy passed?"}
  ENF -->|"No"| REJECT["Reject Pod request"]
  ENF -->|"Yes"| OTHER["Remaining admission controllers in pipeline"]
  OTHER --> STORE["Persist accepted Pod object"]
  PSA -. "warn violations" .-> WARN["Warning to API client"]
  PSA -. "audit violations" .-> AUDIT["API audit event annotation"]
  STORE --> KUBELET["Scheduler, kubelet, CRI and runtime"]
~~~

Conceptual diagram; it **does not guarantee the exact order of every admission webhook/plugin** across all versions or clusters. RBAC, mutating webhooks, policy validation, and storage are separate components. PSA runs during **request processing**; it does not attach seccomp/SELinux inside the kernel or wait for containers to start before deciding.

### 3.1. Two Different Outcomes

- **Admission result:** Does the Pod spec satisfy PSS and get permitted for creation/modification per the request?
- **Runtime security result:** Does the Pod actually run with the expected image, seccomp, AppArmor/SELinux, non-root, mounts, and permissions?

A Pod can **PASS PSA** yet fail to run because the image does not exist, image architecture mismatches, the scheduler finds no node, CSI volumes fail to mount, or the runtime lacks support for a security feature. Conversely, a running Pod might be a legacy workload created **before** the namespace policy was tightened.

## 4. The Three Modes: `enforce`, `audit`, `warn`

### 4.1. Behavior Table

| Mode | When a Pod Violates the Mode's Policy | Is the Pod Rejected by PSA via This Mode? | Who Observes It? |
|---|---|---|---|
| `enforce` | Admission rejects the violating Pod | **Yes** | API requester/controller, API response |
| `audit` | Records a violation annotation in the Kubernetes audit event | **No** | Security/Platform via the API audit pipeline |
| `warn` | Returns a warning to the API client | **No** | Developer/CI/kubectl/GitOps client if surfaced |

A Pod can pass `enforce=baseline` while simultaneously **violating** `warn=restricted` and `audit=restricted`. That Pod is accepted (assuming no other admission rejects it), the client sees a warning, and the audit event records the violation; this is an intentional transition strategy, **not a policy conflict**.

### 4.2. `enforce` Is Not a Remediation Engine

PSA rejects requests; it **does not automatically rewrite**:

- `privileged: true` to `false`.
- `hostPath` to `emptyDir`.
- A root process to non-root.
- Seccomp `Unconfined` to `RuntimeDefault`.

Developers must fix the PodSpec or corresponding build/runtime setup and retry. Separate mutating webhooks may alter configurations, but that is not PSA's job.

### 4.3. `warn` Is Not a Security Barrier

Warnings may appear in `kubectl` or API client tools, yet Pods can still be accepted when only `warn` is enabled. Do not build compliance programs on the assumption that deployers will always read and follow warnings.

### 4.4. `audit` Does Not Mean an Event in `kubectl get events`

`audit` violations are written as **annotations on Kubernetes API audit events** per audit configuration, and do not necessarily appear as a Kubernetes **Event object** in the namespace. If audit logging is not enabled/capturing the right event stage or the pipeline does not ingest audit annotations, operators may see nothing even though the mode is configured.

### 4.5. Three Modes Operate Independently on the Same PSS Foundation

Organizations can choose:

~~~text
enforce = baseline
audit   = restricted
warn    = restricted
~~~

Do not mistake `audit=restricted` for **enforcing Restricted**. Rejection authority rests with `enforce`. Nor do all three modes need the same level to operate.

## 5. Namespace Labels: Exact Syntax

PSA uses a label pair per mode:

~~~text
pod-security.kubernetes.io/<MODE>: <LEVEL>
pod-security.kubernetes.io/<MODE>-version: <VERSION>
~~~

Where:

- `MODE` is `enforce`, `audit`, or `warn`.
- `LEVEL` is `privileged`, `baseline`, or `restricted`.
- `VERSION` can be `latest` or **a valid Kubernetes minor version** formatted as `v1.XX`.
- The version label is **optional**; if omitted, behavior follows the admission configuration default/current version.

### 5.1. Safe Namespace Template for a Transition Roadmap

~~~yaml
# TEMPLATE: for review only; do not apply to uninventoried production namespaces.
apiVersion: v1
kind: Namespace
metadata:
  name: training-psa
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: v1.34
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.34
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.34
~~~

`v1.34` is an **illustrative value**; select a version supported by the running API server and tested against that version's PSS. If the cluster runs an older Kubernetes version, do not copy newer versions into manifests. Organizations should manage version pins via GitOps and an upgrade workflow.

### 5.2. Six Labels with Distinct Roles

| Label | Example | Effect |
|---|---|---|
| `.../enforce` | `baseline` | Blocks Pods violating Baseline |
| `.../enforce-version` | `v1.34` | Pins the policy version for enforce |
| `.../audit` | `restricted` | Records audit data for Restricted violations |
| `.../audit-version` | `v1.34` | Pins the policy version for audit |
| `.../warn` | `restricted` | Surfaces warnings for Restricted violations |
| `.../warn-version` | `v1.34` | Pins the policy version for warn |

The `...` strings in the table merely abbreviate the `pod-security.kubernetes.io` prefix; real configurations must use the **full label key**.

### 5.3. Namespace Labels Differ from Pod Labels

These labels live **on the Namespace object**. Putting `pod-security.kubernetes.io/enforce: restricted` in a **Pod's** `metadata.labels` does not switch the Pod or namespace to Restricted. If a developer has permission to edit Namespace labels, they can alter the security posture of the entire namespace; therefore, protect namespace update rights and GitOps reconciliation.

## 6. Combining the Three Modes for Phased Rollout

### 6.1. Roadmap from Baseline to Restricted

| Phase | `enforce` | `audit` | `warn` | Goal |
|---|---|---|---|---|
| Controlled survey | Per cluster default or approved level | `baseline` | `baseline` | Gain visibility into violations without sudden blocking |
| Minimum standardization | `baseline` | `restricted` | `restricted` | Block basic hazards, build remediation backlog |
| Canary testing | `restricted` | `restricted` | `restricted` | Verify functionality and rollouts |
| Target production | `restricted` | `restricted` | `restricted` | Enforce with monitoring/exception governance |

This is a **reference roadmap**, not a mandate to force every namespace to Restricted. Infrastructure workloads sometimes need privileges disallowed by PSS Restricted; isolate those workloads in governed namespaces/trust domains rather than loosening all apps.

### 6.2. Observing Before Enforcing

When enabling only `warn`/`audit` at Restricted:

- Those two modes **do not reject** Pods.
- Warnings can appear in `kubectl` or API clients that display warnings.
- Audit annotations are recorded according to API audit configuration.
- DevSecOps teams inventory violating workloads and fix manifests before raising `enforce`.

If the control plane has **cluster-wide `enforce` defaults** or another validating webhook, requests can still be rejected. "Warn/audit do not block" describes the effect of **those two modes alone**, not a guarantee that all admission checks will pass.

### 6.3. Risks of Raising Enforce

Moving from `enforce=baseline` to `enforce=restricted`, new Pods can be blocked for lacking non-root, `allowPrivilegeEscalation: false`, seccomp, capability drops, or for using disallowed volume/host settings. Impacts often **surface late**: when a ReplicaSet replaces a Pod, HPA scales out, a CronJob triggers, or a node drains.

### 6.4. Why Auditing Privileged Is Rarely Useful

PSS `privileged` imposes no standard Pod security constraints, so `audit=privileged` rarely helps identify workloads needing hardening. Choose Baseline/Restricted according to observation goals.

### 6.5. Same Level Does Not Create Three Layers of Kernel Enforcement

Setting all three modes to `restricted` does not mean the kernel performs three passes of confinement. PSA evaluates admission configuration; kernel/container runtime enforcement of seccomp, AppArmor, SELinux, or capabilities is a separate process.

## 7. Direct Pods vs. Deployment/Job Templates

### 7.1. Request Target Matrix

| API Request | `enforce` | `warn` / `audit` |
|---|---|---|
| Create Pod directly | Can **reject violating Pod** | Can warn/audit |
| Create Deployment with violating Pod template | Does not use enforce to block the Deployment itself solely for its template | Can warn/audit on the template |
| ReplicaSet controller creates Pod | **Pod is checked and can be rejected** | Can warn/audit |
| Create Job/CronJob with violating template | Workload object may be stored if other admission allows | Can warn/audit |
| Job controller creates Pod | **Pod can be rejected** | Audit/warnings per request |

Therefore, **"kubectl apply deployment.yaml succeeded" does not prove Pods will start**. Deployment/Job controllers creating Pods later can receive `Forbidden`; check `FailedCreate`, Ready replicas, rollout status, and API audit logs.

### 7.2. Two-Request Sequence Diagram

~~~mermaid
sequenceDiagram
  participant CI as Developer / CI
  participant API as kube-apiserver
  participant RS as ReplicaSet Controller
  participant PSA as Pod Security Admission
  CI->>API: Create Deployment with Pod template
  API->>PSA: warn/audit template
  PSA-->>CI: Warning if template violates warn policy
  API-->>CI: Deployment accepted if other checks pass
  RS->>API: Create Pod from template
  API->>PSA: enforce on actual Pod
  PSA-->>RS: Forbidden if Pod violates enforce
  Note over RS: Desired replicas != Ready replicas
~~~

This illustrates the logic; real controller chains also involve Deployment/ReplicaSet reconciliation and other admission hooks. `warn`/`audit` on workload templates aims to catch errors early, **not** replace Pod admission.

### 7.3. Evidence to Monitor

- `kubectl rollout status deployment/NAME -n NAMESPACE` with appropriate permissions.
- ReplicaSet events such as `FailedCreate`.
- `Progressing`/`Available` conditions and desired vs. Ready replicas.
- Job/CronJob Pod creation failures.
- API audit events containing PodSecurity annotations or admission rejections.

Never exempt all ReplicaSet/Job controllers to resolve Pod creation failures. That could allow anyone able to create templates for those controllers to bypass controls.

## 8. Namespace Policy Changes, What About Running Pods?

### 8.1. PSA Does Not Evict Old Pods

A namespace has Pod A running `privileged: true`. Platform changes the label to `enforce=restricted`. PSA **does not delete, evict, restart, or modify** Pod A; the old Pod can continue running. **New** Pods with a similar spec will be rejected upon creation.

### 8.2. Changing Enforce Can Emit Warnings About Existing Pods

When adding or changing `enforce`/`enforce-version` labels, PSA can evaluate existing Pods against the new policy and return warnings. This is an **inventory/remediation signal**, not proof that old Pods have been hardened.

### 8.3. Delayed Impacts

Events that create new Pods:

- Deployment or StatefulSet rollout/rollback.
- HPA autoscaling or manual scale-out.
- Pod crash/eviction, node failure, or node drain.
- Next scheduled CronJob run and Job retries.
- Pod recreation after disaster recovery/cluster upgrade.

A cluster may look "green" right after a label change yet **lose self-healing capability** because Pod replacements get rejected. Test rollouts/scaling and failover scenarios before enforcing.

### 8.4. Pod Updates Not Re-Evaluated the Same Way

PSA documentation notes certain updates are exempt from policy re-evaluation, such as metadata changes (excluding legacy seccomp/AppArmor annotations) and valid changes to `activeDeadlineSeconds` or `tolerations`. This is compatibility behavior, not a loophole for creating new dangerous Pods.

### 8.5. Compliance Over Time

Do not measure "100% compliant" solely by current namespace labels. Separate:

1. **Policy coverage**: which namespaces enable which modes?
2. **Admission efficacy**: are violating Pod creation requests properly blocked?
3. **Running posture**: do any existing running Pods still violate PSS?
4. **Recovery readiness**: can Pod replacements be recreated under current `enforce`?

## 9. Pinning PSS Versions: `latest` vs. `v1.XX`

### 9.1. Why Is PSS Versioned?

PSS checks evolve across Kubernetes releases: conditions for Linux/Windows workloads, allowed sysctls, SELinux types, certain runtime/security fields, and other controls. Even with the same `restricted` label, `latest` can evaluate a different set of checks after upgrading `kube-apiserver`.

### 9.2. Comparing Options

| Version | Advantage | Risk or Effort |
|---|---|---|
| `latest` | Follows the latest PSS updates supported by the API server | Can trigger new warnings/rejections after cluster upgrades |
| Fixed `v1.XX` | Decouples cluster upgrades from PSS check upgrades | Must schedule and plan policy testing/upgrades |

When using `latest` in labs, record the running Kubernetes version. For production, pin a verified version and advance to newer versions deliberately.

### 9.3. Enforce and Observation Can Use Different Versions

~~~yaml
# TEMPLATE: use only versions supported by the current cluster/API server.
metadata:
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: v1.34
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.35
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.35
~~~

The idea is to keep enforcing a tested Baseline version while collecting evidence for a newer Restricted version. Do not copy `v1.35` if the cluster runs an older version or lacks support for that policy.

### 9.4. Pinning Does Not Freeze Every Policy

Pinning the PSS version **does not** freeze runtime/seccomp profiles, other admission webhooks, kubelet behavior, or image digests; all have independent lifecycles. CI and observability must record cluster version, PSS level/version, and effective admission configuration.

### 9.5. Upgrade Plan

1. Select the target Kubernetes minor release and matching PSS version.
2. Check release notes/PSS diffs, especially Linux/Windows behavior.
3. Test `warn/audit` at the target version in staging.
4. Fix Pod templates, custom admission conflicts, and rollout tests.
5. Review exemptions/cluster defaults on the control plane.
6. Bump `enforce-version` with change approval and monitoring.

## 10. Cluster-Wide Defaults and Unlabeled Namespaces

### 10.1. Missing Mode Label Does Not Mean Unrestricted

`kube-apiserver` can be configured with `PodSecurityConfiguration.defaults` for `enforce`, `audit`, and `warn`. When a namespace omits a mode label, effective behavior can fall back to cluster defaults. Upstream defaults to `privileged/latest` when uncustomized; **managed clusters/organizations may differ**.

~~~bash
# Read-only: list namespaces without an explicit enforce label.
kubectl get namespaces --selector='!pod-security.kubernetes.io/enforce'
~~~

That list **does not prove** those namespaces have no enforcement, because cluster defaults and exemptions still apply.

### 10.2. Reference Control-Plane Config

~~~yaml
# CONTROL PLANE CONFIGURATION SKETCH, DO NOT use kubectl apply.
apiVersion: pod-security.admission.config.k8s.io/v1
kind: PodSecurityConfiguration
defaults:
  enforce: baseline
  enforce-version: v1.34
  audit: restricted
  audit-version: v1.34
  warn: restricted
  warn-version: v1.34
exemptions:
  usernames: []
  runtimeClasses: []
  namespaces: []
~~~

This is **PodSecurity admission controller configuration**, not a Pod/Namespace API object. Administration differs across self-managed `kube-apiserver`, distributions, or managed Kubernetes. Do not alter the control plane in an application lab.

### 10.3. Effective Configuration

To determine which policy namespace N enforces, you need:

- Namespace labels for each mode and version.
- Cluster-wide defaults per mode/version.
- Kubernetes control-plane version and supported PSS policy versions.
- Actual exemptions list (namespaces, runtimeClasses, usernames).
- Other admission components and RBAC.

Never look at a single `kubectl get ns -L .../enforce` output and declare the cluster secure.

### 10.4. Who Manages What?

Platform owners govern admission defaults/exemptions; namespace/team owners propose levels; Security defines baselines and targets; GitOps keeps labels consistent; SRE verifies rollouts/SLOs. **RBAC for updating namespace metadata** must be restricted because lowering `enforce` to `privileged` alters the security posture.

## 11. Exemptions: Very Broad Immunity

### 11.1. Three Exemption Types in PSA

PSA supports exemptions configured in the admission controller:

| Type | Target | Risk |
|---|---|---|
| `usernames` | Authenticated or impersonated username of the API request | Exempting a controller identity can indirectly exempt all workloads it creates |
| `runtimeClasses` | Pods/workloads selecting an exempt `runtimeClassName` | If users can freely choose that `runtimeClass`, they can bypass controls |
| `namespaces` | Exempt namespace | Every request in that namespace bypasses PSA |

Exemptions are not arbitrary annotations developers can attach to Pods. They are **explicitly listed in control-plane configuration** or the provider's equivalent.

### 11.2. Exempting Can Bypass All Three Modes

A request exempted from PSA under configured conditions bypasses **enforce, audit, and warn** of PSA for that request. Consequently, an exempt request may **not generate `audit-violations` annotations** as Security teams might expect. Track exemptions separately and maintain other Kubernetes API audit logging/monitoring.

### 11.3. Why Not Exempt the ReplicaSet Controller?

When a human user creates a Deployment, the ReplicaSet controller actually creates the Pod. Exempting the end user's username (if any) does not necessarily exempt requests sent by the controller. However, exempting the **controller principal** allows anyone permitted to create workload templates processed by that controller to indirectly create Pods bypassing PSA. That is why controllers should only be exempted in truly exceptional cases after a full control-plane risk review.

### 11.4. RuntimeClass Exemptions Also Need Governance

An exempt `runtimeClassName` can be chosen in PodSpec if no validation restricts it. If users can create Pods and pick an exempt `runtimeClass`, they gain a path around PSA even in a Restricted namespace. Verify permissions and add admission validations governing `RuntimeClass` selection.

### 11.5. Exemptions Do Not Replace a Namespace Exception Strategy

A system DaemonSet needing node-level privileges should reside in a separately governed namespace and trust domain with an owner, least privileges, image provenance, node isolation, and auditing. Never raise an entire application namespace to `privileged` just to run one agent.

### 11.6. Exception Approval Form

~~~text
Exception ID:
Requester / owner:
Workload and namespace:
Reason Baseline/Restricted is not compatible:
Exact blocked PSS fields:
Why code/manifests cannot be fixed now:
Chosen mechanism (namespace / runtimeClass / username):
Who can use or choose this exemption:
Compensating controls:
Approver:
Expiry and re-review date:
Telemetry and rollback plan:
~~~

Do not record tokens, kubeconfigs, private keys, or unnecessary sensitive details in the form.

## 12. RBAC and GitOps: Who Can Change Namespace Labels?

### 12.1. Two Distinct Permissions

A principal allowed to create Deployments in a namespace does not necessarily have `update/patch namespaces`. This is a vital separation: **developers** modify Pod templates, while **platform/security** controls namespace posture. If a role has broad write access to Namespace metadata, that actor can lower `enforce` and neutralize policy for subsequent workloads.

### 12.2. Governance Rules

- Restrict `patch/update namespaces` and designate clear owner groups.
- Manage namespace labels via GitOps or an authorized controller protected by PR approvals.
- Audit every change to `enforce`, `audit`, `warn`, and version labels.
- Detect drift between live namespaces and repository policy.
- Require an expiration and justification for any downgrade to a weaker level.
- Protect control-plane exemptions from out-of-band modifications.

### 12.3. Read-Only Role Example

~~~yaml
# EXAMPLE: ClusterRole allowing only reading namespace metadata.
# No binding included; do not apply without platform approval.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: read-namespace-policy-labels
rules:
  - apiGroups: [""]
    resources: ["namespaces"]
    verbs: ["get", "list"]
~~~

This does not itself restrict label edits. Standard Kubernetes RBAC does not support granting `patch` for **only a subset of namespace label keys**. Granular label-change control requires an admission policy and appropriate governance workflows.

### 12.4. Risk of Automated Workflows Lowering Enforce

A CD script that flips a namespace from Restricted to Privileged before applying and switches it back creates a **security window** where other workloads can also be created without Restricted checks. That is not a safe workaround. Fix the manifest or design a dedicated trust domain and approved exception.

## 13. What Do Baseline and Restricted Require?

### 13.1. Baseline: Preventing Common Risks

PSS Baseline checks typically block or restrict:

- Privileged containers.
- Unnecessary host namespaces (`hostNetwork`, `hostPID`, `hostIPC`).
- `hostPath` volumes and low-level host process/access settings.
- Disallowed `hostPorts`/host networking and capability configurations per PSS version.
- Explicitly unsafe AppArmor/SELinux/seccomp values per supported version.
- Unsafe `sysctls`/`proc` mounts or volume modes.

Exact lists and allowed values **must be checked against the official PSS specification for the exact version**, especially in clusters running mixed Windows/Linux workloads.

### 13.2. Restricted: Stricter Than Baseline

Restricted adds common constraints for Linux Pods:

| Control | Restricted Intent | Where to Check? |
|---|---|---|
| Non-root | `runAsNonRoot: true`, do not declare UID 0 | Pod-level and all containers |
| Privilege escalation | `allowPrivilegeEscalation: false` | Each applicable container/init/ephemeral container |
| Linux capabilities | `drop: ["ALL"]`; narrow capability additions | Container `securityContext` |
| Seccomp | Explicit `RuntimeDefault` or approved `Localhost` | Pod-level or per container per rules |
| Volumes | Only allowed types like `emptyDir`, `projected`, `secret`, `configMap`, `persistentVolumeClaim`, `csi` per PSS | `spec.volumes` |
| No privilege/host exposures | Constraints inherited from Baseline | Effective Pod spec |

**Not** all best practices are checked by Restricted: PSS Restricted **does not mandate by default** `readOnlyRootFilesystem: true`, image signatures, resource limits, NetworkPolicy, or secret rotation. Those controls require separate policies when needed by the organization.

### 13.3. Inspect Init and Ephemeral Containers Too

A Pod with a compliant app container and a `privileged` init container can still be rejected. Checks apply to `containers[*]`, `initContainers[*]`, and, for applicable PSS fields, `ephemeralContainers[*]`. Do not review only one container because it is the main entrypoint.

### 13.4. Windows Pod Nuance

Linux-specific restrictions like seccomp, Linux capabilities, and `allowPrivilegeEscalation` are conditioned on `spec.os.name` in supported PSS versions. Do not try to force seccomp onto a Windows Pod as if Windows nodes used Linux LSMs. The PSS policy version must match the cluster's OS mix.

### 13.5. "Policy Allowed" Does Not Automatically Make a Container Safe

PSS Restricted accepts certain `Localhost` seccomp/AppArmor profiles, yet **does not inspect the contents of each profile**. A profile named "approved" could be overly permissive or absent on the node. Verify node provisioning, runtime evidence, image validation, and application-level protections.

## 14. Reference Manifest: Pod at the Restricted Level

### 14.1. Linux Pod Sample for Learning Only

~~~yaml
# TEMPLATE ONLY, image digest is a placeholder, do not run verbatim.
apiVersion: v1
kind: Pod
metadata:
  name: restricted-reader
  namespace: training-psa
  labels:
    app: restricted-reader
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: reader
      image: registry.example.invalid/approved/reader@sha256:VERIFIED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          cpu: 250m
          memory: 128Mi
      volumeMounts:
        - name: temporary
          mountPath: /tmp
  volumes:
    - name: temporary
      emptyDir:
        sizeLimit: 16Mi
~~~

### 14.2. What Does This Sample Demonstrate?

- Explicit seccomp `RuntimeDefault` meets typical Restricted requirements.
- Non-root UID/GID and `allowPrivilegeEscalation: false`.
- Drops `ALL` Linux capabilities.
- No `privileged`, no `hostPath`, no host namespaces.
- Only writable path is a size-limited `emptyDir`; read-only rootfs is an additional control.
- `automountServiceAccountToken: false` avoids mounting the default API token if the app does not need it.

### 14.3. Before Real Use

Supply a real approved image digest (64 hex characters) and verify the image works with UID 10001, write paths/ports, volume permissions, resource requirements, and other admission policies. `registry.example.invalid` is not a real registry. The Pod specifies no entrypoint, relying on the Docker image `CMD`. **Do not run `kubectl apply` with this template in production.**

### 14.4. Is It Guaranteed to PASS Restricted 100%?

That cannot be claimed without checking the exact **Kubernetes/PSS version**, mutations, OS-specific fields, and actual admission result. This configuration is **designed to illustrate principles**, not act as a certifier. AppArmor/SELinux may be governed by node/runtime settings; PSA does not validate runtime enforcement.

## 15. Anti-Pattern Manifest: Configurations That Should Be Blocked

### 15.1. Anti-Pattern for Analysis Only, Do Not Apply

~~~yaml
# ANTI-PATTERN — DO NOT DEPLOY, NO PRIVILEGED LAB NEEDED.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-training-fixture
  namespace: training-psa
spec:
  hostPID: true
  containers:
    - name: unsafe
      image: registry.example.invalid/demo/unsafe@sha256:INVALID_DIGEST
      securityContext:
        privileged: true
        runAsUser: 0
      volumeMounts:
        - name: host-files
          mountPath: /host-files
  volumes:
    - name: host-files
      hostPath:
        path: /host/unused-training-path
~~~

`INVALID_DIGEST` intentionally makes the image reference unusable; **do not attempt to deploy this sample to a real host/cluster**. The lesson uses these fields strictly for analysis:

- Baseline/Restricted rightly block `privileged: true`, `hostPID`, and `hostPath`.
- Restricted can also block UID 0 and missing no-privilege-escalation, seccomp, or capabilities per PSS version.
- `warn`/`audit` generate feedback without being responsible for blocking.
- `enforce` at the appropriate level blocks **Pod creation**.

### 15.2. One Dangerous Field Fails the Whole Pod

A Pod with four compliant containers and one `privileged` init container can still be rejected. PSS evaluates the entire Pod rather than "averaging scores" across containers.

### 15.3. Proper Remediation Path

Eliminate dangerous privilege needs through architectural changes/non-root execution, use PVC/`emptyDir` instead of `hostPath` when appropriate, drop capabilities, use default seccomp, and set explicit volume permissions. Request exceptions only when genuinely unavoidable, with an owner, scope, and expiry.

## 16. PSA Does Not Replace Other Control Layers

| Layer | What PSA Does | What Must Be Added |
|---|---|---|
| Image supply chain | Does not verify image signer/digest/SBOM | Signature/provenance validation, SBOM/CVE/secret scans |
| Runtime syscalls | Checks certain `securityContext` values | Kubelet/CRI seccomp, AppArmor/SELinux profile enforcement |
| Privileges | Checks Pod spec against PSS | Non-root runtime tests, capability audits, node hardening |
| Network | Does not create NetworkPolicy | Egress/ingress policies and CNI enforcement |
| Secrets | Does not protect credentials in images/logs | Secret manager, RBAC, rotation, redaction |
| Tenant isolation | Does not inspect app user IDs/data ownership | Application authorization and storage access controls |
| Availability | Does not limit CPU/memory or ensure replicas | ResourceQuota, requests/limits, PDB/HPA, SLOs |
| Audit | Annotates under `audit` mode | API audit policy, log pipeline, alerting |
| Namespace governance | Only reads labels/config | RBAC, GitOps, admission guarding namespace metadata |

### 16.1. PSA PASS Does Not Guarantee CVE-Free

An image containing critical CVEs can still PASS Restricted if the PodSpec complies with PSS. Image scanning/patching and runtime policies must operate separately. Conversely, a properly signed image digest does not excuse a `privileged: true` Pod.

### 16.2. PSA Does Not Encrypt Data or Restrict Egress

A non-root container with broad network access can still exfiltrate data it is authorized to read. Additional controls such as egress NetworkPolicy, TLS, and application-level authorization remain critical.

## 17. Reading Warnings, Forbidden Responses, and Audit Annotations

### 17.1. How Does `warn` Appear?

A `kubectl` client or tool supporting Kubernetes API warning headers may display text similar to:

~~~text
Warning: would violate PodSecurity "restricted:v1.34":
  allowPrivilegeEscalation != false
  unrestricted capabilities
  runAsNonRoot != true
~~~

This is an **illustrative example**, not a log captured from a real cluster. Warnings indicate which fields violate target PSS checks without blocking the API request when `enforce` is at a weaker level. Output varies by version, resource type, and admission path.

### 17.2. When `enforce` Rejects

**Mock** example:

~~~text
Error from server (Forbidden): pods "unsafe-training-fixture"
is forbidden: violates PodSecurity "baseline:v1.34":
  privileged
  host namespaces
  hostPath volumes
~~~

Exact HTTP/API status and messages may vary. Read the **PodSecurity violation details** and distinguish them from RBAC `Forbidden` (lacking permission to create Pods), resource quota, namespace termination, or webhook rejection.

### 17.3. `audit` Attaches to API Audit Events

With PSA audit mode, API audit logs may contain annotations:

~~~json
{
  "auditID": "FAKE-AUDIT-ID",
  "objectRef": {
    "resource": "pods",
    "namespace": "training-psa",
    "name": "demo"
  },
  "annotations": {
    "pod-security.kubernetes.io/audit-violations": "would violate PodSecurity \"restricted:v1.34\": allowPrivilegeEscalation != false"
  }
}
~~~

In production, inspect **Kubernetes API audit events** from an appropriate audit pipeline rather than only `kubectl get events`. Annotation fields/formats vary by version; the mock above has no incident investigation value.

### 17.4. Audit Events May Contain Other Annotations

Per the API audit reference, related annotations may include:

- `pod-security.kubernetes.io/audit-violations`.
- `pod-security.kubernetes.io/enforce-policy`.
- `pod-security.kubernetes.io/exempt` (in exemption contexts).

Do not treat the absence of `audit-violations` as "every Pod is compliant": the request might be out of scope, exempt, dropped by the audit policy/collector, or the workload may not have recreated Pods.

### 17.5. Safe Evidence Handling

Audit records can contain usernames, namespaces, resource names, PodSpecs, labels/annotations, or sensitive metadata. Never print raw request objects containing credentials, Secret `data`, or tokens. Use redacted annotation reasons, request IDs, resource IDs, timestamps, and minimal context.

## 18. Failure Causes Easily Mistaken for PSA

| Observed Error | Could Be Caused By | How to Distinguish |
|---|---|---|
| `Forbidden` on Pod creation | RBAC, PSA, or webhook | API error message and Kubernetes audit |
| `FailedCreate` on ReplicaSet | PSA blocking Pod, quota, other admission | ReplicaSet events + error reason |
| `Pending` | Scheduler, resource shortage, PVC, affinity | Pod conditions/events; PSA already accepted the Pod |
| `ImagePullBackOff` | Registry auth/TLS/image reference | Image pull events; PSA does not inspect image content |
| `CrashLoopBackOff` | App/runtime/volume/permissions | Container logs, exit reason, node/CRI info |
| `Permission denied` at runtime | DAC, AppArmor/SELinux, seccomp, fs permissions | Node/runtime audit, UID/GID/caps |
| No warn output seen | Client does not display it, request exempt, mode not enabled | Namespace/defaults, API warnings, audit |
| No audit record seen | Missing audit policy/pipeline, request exempt | Audit config, exemptions, collector status |
| Deployment created but 0 Ready | Pod creation denied or scheduling/start error | ReplicaSet events + Pod list |
| HPA scales yet no new Pods | Pod admission deny, scheduling/quota | HPA/ReplicaSet events and audit |

### 18.1. Do Not Diagnose Solely by HTTP Status Code

Kubernetes admission and RBAC can both return `403 Forbidden`. Compare error text, API audit user, `objectRef`, `responseStatus`, policy version, and resource name. One cause can coexist with another; remediate based on evidence.

### 18.2. `Pod Running` Does Not Prove Current Admission Posture

A Pod may have been accepted **before** the namespace raised `enforce`. Running non-compliant Pods therefore represent debt that must be measured and cleared via controlled rollouts; do not lower labels just to "turn metrics green".

## 19. Observability: Measuring What PSA Actually Does

### 19.1. Relevant `kube-apiserver` Metrics

Kubernetes-documented metrics include:

| Metric | Content | Proper Interpretation |
|---|---|---|
| `pod_security_evaluations_total` | Count of policy evaluations across provided metric dimensions | Does not equal rejected Pods or running Pods |
| `pod_security_exemptions_total` | Requests exempted from PSA | Unexpected spikes signal a governance issue to review |
| `pod_security_errors_total` | Errors impeding normal evaluation | Do not lump together with violation counts |

Prometheus labels and metric availability depend on Kubernetes version/control-plane monitoring. **Do not assume every managed cluster lets app teams scrape `kube-apiserver` metrics**.

### 19.2. Two Metric Layers

**Admission control-plane:** mode/version per namespace, evaluations, exemptions, errors, violations, and denied requests.

**Running workload posture:** count of running Pods failing target PSS, privileged host access, violations by owner, blocked rollouts, and unmigrated workloads.

A dashboard counting only `enforce rejects` can look "green" even if all running Pods were created before the policy change or all requests pass through exemptions.

### 19.3. Useful SLOs/Alerts

- Rate of Pod `FailedCreate` caused by PSA in enforcing namespaces.
- Namespace `enforce` label downgraded from Restricted to Baseline/Privileged without approval.
- Spike in audit violations by team and policy version.
- New exemptions or usage of exempt `runtimeClasses`.
- GitOps policy drift: namespaces lacking effective controls per organizational baseline.
- Pod creations denied after a rollout/deployment update.
- API audit ingestion failures or rising `pod_security_errors_total`.
- Drop in Pod readiness/replica availability after raising `enforce`.

Do not turn a single warning violation into an immediate Sev-1 incident; prioritize by privilege level, exploitability, exposure, and service impact.

### 19.4. Securing Audit Logs

Kubernetes API audit data can include account information and Pod metadata; collect only needed fields and enforce strict read access, retention, encryption, and redaction. Never put raw audit logs containing tokens or Secret object data into learning materials.

## 20. Safe Transition Roadmap to `enforce=restricted`

### 20.1. Before Raising Policy

1. **Inventory:** namespaces, owners, running Pods, controllers, init/sidecars, hostPath, privileged, SELinux/seccomp.
2. **Effective policy:** determine labels, defaults, exemptions, and PSS versions.
3. **Observe:** enable target `warn/audit` (with approval) and verify the pipeline.
4. **Backlog:** classify violations by manifest source, owner, and risk level.
5. **Remediation:** fix Dockerfiles, non-root images, volume mounts, and `securityContext`.
6. **Test:** server dry-run and integration/staging with the same API server policy version.
7. **Canary:** apply Restricted enforce to an equivalent lab namespace/workload and measure errors.
8. **Change window:** raise policy in production under change control and a rollback strategy.
9. **Verify:** check Pod recreation, rollouts, HPA, CronJobs, and persistence/backups.
10. **Handover:** record exception debt, monitoring, incident owner, and the next PSS version upgrade schedule.

### 20.2. Illustrative Workflow

~~~mermaid
flowchart TD
  INV["Inventory workloads and current PSA defaults"] --> OBS["warn/audit at target Restricted"]
  OBS --> TRIAGE["Classify violations by owner and PSS field"]
  TRIAGE --> FIX["Fix app/image/manifest; minimize exceptions"]
  FIX --> DRY["Server-side dry-run and staging tests"]
  DRY --> OK{"Ready for enforce?"}
  OK -->|"No"| FIX
  OK -->|"Yes"| CAN["Canary enforce Restricted"]
  CAN --> SLO{"Pods recreate and service SLO pass?"}
  SLO -->|"No"| ROLLBACK["Investigate/rollback approved changes"]
  SLO -->|"Yes"| PROMOTE["Promote enforce with version pin"]
  PROMOTE --> MON["Audit, monitor, verify recovery scenarios"]
~~~

### 20.3. Do Not Raise Enforce Before Checking CronJobs

CronJobs only create Jobs/Pods on schedule; a weekly batch job may fail for the first time after a policy change. Inventory and dry-run Pod templates of batch jobs, scheduled tasks, migrations, hooks, and autoscalers—not just continuously running Deployments.

### 20.4. Analyzing Rollout Failures

If a deployment update stalls due to PSA:

- Read the reason; do not assume a registry/network error.
- Preserve the ReplicaSet/Pod spec and policy version as evidence.
- Roll back to a known-good **Restricted-compliant** manifest if available.
- Fix violating fields per PSS and re-test on staging.
- Do not disable `enforce` across the whole namespace to rescue one workload unless there is explicit risk approval and a replacement plan.

## 21. Lab Rules: Mock Data and Permitted Namespaces

### 21.1. Practice Environment

Labs A/B/E/F/H use only **Python standard library and in-memory mock configurations**. Lab C inspects metadata from an **authorized** test Kubernetes cluster. Lab D runs server dry-runs strictly in an **approved lab namespace**. Lab G is a tabletop drill.

Every result must be recorded as `PASS`, `FAIL`, or `NOT_EXECUTED` with clear scope. A passing fixture does not prove a real Kubernetes API server or PSS version is enforcing.

### 21.2. Prohibited Actions

- Do not alter production namespace labels to "test".
- Do not create `privileged`, `hostPID`, `hostNetwork`, or `hostPath` Pods on a node.
- Do not request `cluster-admin` or exempt a controller identity just to pass a lab.
- Do not edit API server `PodSecurityConfiguration`, kubelet, or admission plugins.
- Do not disable validating webhooks, PSS, or the control-plane audit pipeline.
- Do not delete/roll out all Pods, Deployments, or PVCs to "clean up".
- Do not copy kubeconfigs/tokens or Secret data into code/logs.
- Do not run `--dry-run=client` and claim **PSA server** evaluated it.

### 21.3. Separating Test Evidence

| Check | Can Prove | Cannot Prove |
|---|---|---|
| Python fixture | Logic programmed in the exercise | Real PSA behavior |
| YAML review | Manifest design | Admission server enforcement |
| `kubectl get` | Metadata within permission scope | Runtime profiles enforced |
| `kubectl label --dry-run=server` | How server evaluates a label change | That namespace or Pods were actually changed |
| `kubectl create --dry-run=server` | Admission test of a Pod request | That the Pod can schedule or run |
| API audit event | PSA signal per audit config | That all running Pods are compliant |
| Integration test | App/Pod runs under test policy | That image/app has no CVEs |

## 22. Lab A — Simulating the Three Modes: `enforce`, `audit`, `warn`

### 22.1. Goal

A Pod can PASS Baseline yet FAIL Restricted and still be accepted under `enforce=baseline`, while `warn/audit=restricted` emit signals. The script **does not call any cluster**.

### 22.2. Python Fixture

~~~python
# Python 3 standard library only; NOT a real PSA engine.
PSS = {
    "privileged": set(),
    "baseline": {"privileged", "hostPID", "hostPath"},
    "restricted": {
        "privileged", "hostPID", "hostPath",
        "missingNonRoot", "missingSeccomp",
        "missingDropAll", "allowPrivilegeEscalation",
    },
}
pod = {
    "name": "legacy-web",
    "violations": {"missingNonRoot", "missingSeccomp"},
}
modes = {
    "enforce": "baseline",
    "audit": "restricted",
    "warn": "restricted",
}

def evaluate(pod_data, policies):
    results = {}
    for mode in ("enforce", "audit", "warn"):
        level = policies[mode]
        violations = sorted(pod_data["violations"] & PSS[level])
        results[mode] = {"level": level, "violations": violations}
    results["admitted_by_fixture"] = not bool(results["enforce"]["violations"])
    results["warning"] = bool(results["warn"]["violations"])
    results["audit_annotation"] = bool(results["audit"]["violations"])
    return results

result = evaluate(pod, modes)
assert result["admitted_by_fixture"] is True
assert result["warning"] is True
assert result["audit_annotation"] is True

stronger = dict(modes, enforce="restricted")
strict_result = evaluate(pod, stronger)
assert strict_result["admitted_by_fixture"] is False
assert strict_result["enforce"]["violations"] == [
    "missingNonRoot", "missingSeccomp"
]
print("BASELINE_ENFORCE:", result)
print("RESTRICTED_ENFORCE:", strict_result)
~~~

### 22.3. Expected Outcome

Initially `admitted_by_fixture=True`, `warning=True`, `audit_annotation=True`. Switching `enforce` to Restricted yields `admitted_by_fixture=False`. The script is a **simulation** and cannot prove a Pod runs in real Kubernetes.

### 22.4. Questions

1. Why is `warn=restricted` insufficient to block a Pod missing `runAsNonRoot`?
2. When `enforce=baseline` while `audit=restricted`, which team monitors the audit data?
3. Should `enforce=privileged` with `warn=restricted` be a long-term production target?
4. If another validating webhook rejects the request, will the overall outcome match `admitted_by_fixture`?

## 23. Lab B — Checking Namespace Labels and Policy Version

### 23.1. Goal

Validate the six namespace labels, invalid levels, unpinned versions, and `latest`. This lab requires no YAML library or Kubernetes cluster.

### 23.2. Python Fixture

~~~python
PREFIX = "pod-security.kubernetes.io/"
MODES = ("enforce", "audit", "warn")
LEVELS = {"privileged", "baseline", "restricted"}
labels = {
    PREFIX + "enforce": "baseline",
    PREFIX + "enforce-version": "v1.34",
    PREFIX + "audit": "restricted",
    PREFIX + "audit-version": "v1.34",
    PREFIX + "warn": "restricted",
    PREFIX + "warn-version": "v1.34",
}

def check_namespace_labels(values):
    findings = []
    for mode in MODES:
        level = values.get(PREFIX + mode)
        version = values.get(PREFIX + mode + "-version")
        if level not in LEVELS:
            findings.append(mode + ":MISSING_OR_INVALID_LEVEL")
        if version is None:
            findings.append(mode + ":VERSION_NOT_PINNED")
        elif version == "latest":
            findings.append(mode + ":LATEST_VERSION_DRIFT_REVIEW")
        elif not (version.startswith("v1.") and version[3:].isdigit()):
            findings.append(mode + ":BAD_VERSION_FORMAT")
    return findings

assert check_namespace_labels(labels) == []
missing = dict(labels)
del missing[PREFIX + "warn-version"]
assert check_namespace_labels(missing) == ["warn:VERSION_NOT_PINNED"]
latest = dict(labels, **{PREFIX + "audit-version": "latest"})
assert check_namespace_labels(latest) == [
    "audit:LATEST_VERSION_DRIFT_REVIEW"
]
print("LAB_B_PASS_LABEL_FORMAT_FIXTURE")
~~~

### 23.3. Important Limitation

The script only checks **formatting per lab policy**; it does not query real PSS, cluster defaults, exemptions, or version support. The string `v1.99` can pass the regex even though the running Kubernetes cluster does not support it. Real deployments must check the API server version.

### 23.4. Exercise

Change to `enforce=restricted` while `warn/audit=baseline`. A Pod violating only Restricted may be rejected by enforce, whereas Baseline warning/audit modes **do not report the same violation**. Observation must match the target level and version.

## 24. Lab C — Inspecting PSA Configuration with Read-Only Kubernetes Commands

### 24.1. Prerequisites and Scope

Use only the kubeconfig granted by the organization for the **training cluster/namespace**. Commands only `get` metadata, do not read Secret contents, do not modify namespaces, and do not need `pods/exec`. Without a Kubernetes lab, mark `NOT_EXECUTED`.

### 24.2. Check Client/Server Versions

~~~bash
kubectl version --client
kubectl version
~~~

The second command may require API server discovery access; run only if authorized. Output provides client/server facts and does not confirm default PSS config.

### 24.3. Read Namespace Labels

~~~bash
kubectl get namespace training-psa --show-labels

kubectl get namespace training-psa \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}'

kubectl get namespaces --selector='!pod-security.kubernetes.io/enforce'
~~~

The escaped dot in JSONPath illustrates `kubectl jsonpath` syntax; client variants may handle escaping differently. If output is empty, inspect `kubectl get ns training-psa -o json` and review properly redacted **metadata.labels** rather than assuming no enforcement exists.

### 24.4. Inspect PodSpecs and Controllers

~~~bash
kubectl -n training-psa get pods -o wide
kubectl -n training-psa get deployments,replicasets,jobs,cronjobs
kubectl -n training-psa get events --sort-by=.lastTimestamp
~~~

`get events` can reveal object names, internal paths, and sensitive messages; do not post raw output to public tickets. Some clusters restrict controller/event reads; do not request elevated privileges just to pass the lab.

### 24.5. How to Interpret Results

| Observation | Safe to Infer | Not Safe to Infer |
|---|---|---|
| Namespace `enforce=baseline` | Label requests baseline | All running Pods are compliant |
| Missing enforce label | Explicit enforce not set | Cluster default = privileged |
| `warn=restricted` | Client can receive Restricted warnings | Pod was blocked by warn |
| Deployment Ready 0/2 | Pods are not serving desired replicas | PSA is the sole cause |
| No Kubernetes Event | No event seen per permissions/retention | API audit recorded no violation |
| Pod has `RuntimeDefault` | PodSpec declares seccomp | Specific kernel filter was verified |

### 24.6. Questions

1. How do you determine effective policy when labels are empty and you cannot view control-plane defaults?
2. Does a Deployment currently running 2 Pods prove it can still scale out after raising enforce?
3. Why can `kubectl get events` not replace API audit logs?

## 25. Lab D — Server-Side Dry-Run Before Raising Enforce

### 25.1. Prerequisites

Execute strictly on a **test cluster, in the `training-psa` namespace approved by Platform**. Requires namespace read/patch permissions to test label changes (even in dry-run) and Pod creation to test admission. If unavailable, record `NOT_EXECUTED`. Do not attempt privilege escalation and do not touch production.

### 25.2. Dry-Run Namespace Label

~~~bash
# BASH SAMPLE: writes no changes to the API datastore.
# Use only on a test namespace after confirming the right context.
kubectl config current-context

kubectl label --dry-run=server --overwrite \
  namespace training-psa \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=v1.34
~~~

When adding/changing enforce labels, the API server may warn if **existing Pods** fail the new level/version. The dry-run command **does not modify namespace labels** and does not delete Pods. `v1.34` only applies if the cluster supports it; substitute the version approved by Platform.

### 25.3. Dry-Run a Minimal Pod

~~~bash
# BASH/HEREDOC — server-side admission check without creating a Pod.
kubectl -n training-psa create --dry-run=server -f - <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: psa-compliant-dryrun
spec:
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
        capabilities:
          drop: ["ALL"]
YAML
~~~

This command **does not pull images or run containers** when dry-run is properly supported by the API server. Because the Namespace may still have `enforce=baseline`, the Pod is checked against the **policy active at request time**, **not** Restricted merely because the prior `kubectl label --dry-run=server` succeeded. To test real Restricted enforcement, use a test namespace **actually** created/configured as Restricted by an authorized owner, or a dedicated governed admission simulation.

### 25.4. Safe Negative Test via Dry-Run

If the test namespace genuinely enforces `restricted` and has approval, you can submit **dry-run only** a manifest missing `runAsNonRoot`/`seccompProfile` to observe rejection. No `privileged`/`hostPath` or dangerous syscalls are needed. Example **intentionally non-compliant** Pod:

~~~yaml
# SUBMIT ONLY WITH --dry-run=server IN LAB; DO NOT APPLY.
apiVersion: v1
kind: Pod
metadata:
  name: psa-negative-fixture
  namespace: training-psa
spec:
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
~~~

The negative Pod command is intentionally not given as `kubectl apply` to avoid accidental deployment. Use the manifest strictly for analysis or feed into `kubectl create --dry-run=server -f -` after **verifying context/namespace/permissions**.

### 25.5. Limits of Server Dry-Run

- Admission/validation executes on the server; no object is persisted when dry-run is handled properly.
- Mutating/validating webhooks may be invoked per dry-run semantics; properly configured webhooks must declare compatible `sideEffects`.
- It does not confirm the Pod will schedule, pull images, mount volumes, run cleanly, or preserve availability during rollout.
- A Namespace label dry-run and a Pod dry-run are **two independent requests**; the second request does not adopt simulated labels from the first.
- `--dry-run=client` is primarily client-side generation/validation and **does not replace server admission**.
- Do not use production API clients/namespaces for simulation if webhooks could trigger side effects.

### 25.6. Evidence to Submit

Record only the redacted context name, lab namespace, effective PSS level/version, result `ALLOWED/DENIED`, sanitized warning reason without secrets, and `NOT_EXECUTED` if permissions were lacking.

## 26. Lab E — Simulating an Accepted Deployment Whose Pod Is Blocked

### 26.1. Goal

Illustrate two distinct admission requests. Do not deploy a real Deployment and do not create a Pod.

### 26.2. Python Fixture

~~~python
requests = [
    {
        "resource": "deployments",
        "name": "legacy-web",
        "templateViolatesRestricted": True,
    },
    {
        "resource": "pods",
        "name": "legacy-web-xyz",
        "templateViolatesRestricted": True,
    },
    {
        "resource": "pods",
        "name": "fixed-web-abc",
        "templateViolatesRestricted": False,
    },
]

def simulate_psa_request(request):
    violating = request["templateViolatesRestricted"]
    if request["resource"] == "deployments":
        return {
            "accepted_by_psa_fixture": True,
            "warning": violating,
            "audit": violating,
            "enforce_checked_on_template": False,
        }
    return {
        "accepted_by_psa_fixture": not violating,
        "warning": violating,
        "audit": violating,
        "enforce_checked_on_template": True,
    }

results = [simulate_psa_request(item) for item in requests]
assert results[0]["accepted_by_psa_fixture"] is True
assert results[0]["warning"] is True
assert results[0]["enforce_checked_on_template"] is False
assert results[1]["accepted_by_psa_fixture"] is False
assert results[2]["accepted_by_psa_fixture"] is True
print(results)
~~~

### 26.3. Lesson

`kubectl apply deployment` succeeding does not prove Pod creation will succeed. The ReplicaSet controller issues a separate Pod request that can be rejected by `enforce`. Monitor controller events/conditions rather than only GitOps sync status.

### 26.4. What the Fixture Does Not Simulate

This is not a full simulation of the ReplicaSet/Job controller, API admission ordering, webhooks/RBAC, PSS policy versions, or exemptions. **Another** validating webhook might block the Deployment template immediately upon apply, so never assume Deployments always PASS in every cluster.

## 27. Lab F — Classifying a Kubernetes API Audit-Violation Fixture

### 27.1. Goal

Identify audit annotations from the right source and distinguish client warnings from API audit events. The lab uses mock Python dicts and does not read real control-plane logs.

### 27.2. Python Fixture

~~~python
# Fake audit events; no production API tokens or raw request bodies.
events = [
    {
        "id": "req-1",
        "verb": "create",
        "objectRef": {"resource": "pods", "namespace": "training"},
        "annotations": {
            "pod-security.kubernetes.io/audit-violations":
                'would violate PodSecurity "restricted:v1.34": runAsNonRoot != true',
            "pod-security.kubernetes.io/enforce-policy": "baseline:v1.34",
        },
    },
    {
        "id": "req-2",
        "verb": "create",
        "objectRef": {"resource": "pods", "namespace": "training"},
        "annotations": {
            "pod-security.kubernetes.io/enforce-policy": "restricted:v1.34",
        },
    },
    {
        "id": "req-3",
        "verb": "create",
        "objectRef": {"resource": "pods", "namespace": "system"},
        "annotations": {
            "pod-security.kubernetes.io/exempt": "namespace",
        },
    },
]

VIOLATIONS_KEY = "pod-security.kubernetes.io/audit-violations"
EXEMPT_KEY = "pod-security.kubernetes.io/exempt"

def classify(event):
    annotations = event.get("annotations") or {}
    if EXEMPT_KEY in annotations:
        return "EXEMPT_REQUEST_REVIEW"
    if VIOLATIONS_KEY in annotations:
        return "PSS_AUDIT_VIOLATION"
    return "NO_AUDIT_VIOLATION_ANNOTATION"

results = {item["id"]: classify(item) for item in events}
assert results == {
    "req-1": "PSS_AUDIT_VIOLATION",
    "req-2": "NO_AUDIT_VIOLATION_ANNOTATION",
    "req-3": "EXEMPT_REQUEST_REVIEW",
}
print("LAB_F_PASS", results)
~~~

### 27.3. Mandatory Limitation

`NO_AUDIT_VIOLATION_ANNOTATION` does not prove a Pod is completely safe. The event could be misconfigured, out of scope, exempted, dropped by the audit collector, or emitting only other policy-specific fields. Never treat mock JSON as control-plane evidence.

### 27.4. Questions

1. Will a `Forbidden` from RBAC necessarily carry `audit-violations`?
2. Is `kubectl get events` equivalent to API audit annotations?
3. If an exemption bypasses enforce/audit/warn, what must an organization measure besides violations?

## 28. Lab G — Tabletop: Raising `enforce` and Losing Self-Healing

### 28.1. Mock Scenario

~~~text
08:00 Namespace payments has 4 legacy Pods Running.
08:15 Security sees Restricted warn/audit violations: non-root, seccomp.
08:30 Team has not fixed the Deployment template yet, but flips enforce=restricted.
08:45 System remains 4/4 Ready; release dashboard is green.
10:00 Planned node drain occurs; ReplicaSet needs to create 2 new Pods.
10:01 PSA rejects Pod creates because the template still violates Restricted.
10:05 Deployment drops to 2/4 Ready; SLO begins breaching.
10:10 Ops wants to strip all PSA labels to recover the service.
~~~

Do not run drain, scale, or namespace patches in real environments. This is a tabletop drill.

### 28.2. Roles

| Role | Responsibility |
|---|---|
| App owner | Fix image/container runtime for non-root and seccomp |
| SRE | Rollout/ReplicaSet events, availability, failover testing |
| Security | Triage violations, decide permitted controls |
| Platform | Namespace labels, admission defaults, exception policy |
| Release owner | Canary/rollback of image and policy versions |
| Incident lead | Severity, communication, evidence, recovery |

### 28.3. Recommended Decisions

1. Halt further rollouts/drains upon signs of blocked Pod creations.
2. Record audit IDs, namespace labels, current `enforce-version`, ReplicaSet/Deployment images, and affected Pod templates.
3. Verify whether `Forbidden` on Pod creation is genuinely PSA rather than quota/webhook/RBAC.
4. If a known-good **Restricted-compliant** image/Pod template exists, roll out that version per change policy.
5. Otherwise, execute the **smallest** risk-approved containment/rollback with owner/expiry; avoid cluster-wide downgrades or exempting controllers.
6. Fix the manifest and run positive/negative tests in a Restricted lab namespace.
7. Scale replicas back, drill node replacement, and verify SLOs post-remediation.
8. Add rollout-readiness checks to future policy change gates.

### 28.4. Deliverable

A timeline/decision table:

~~~text
Time | Request type | PSS level/version | Pod status |
Cause hypothesis | Evidence | Containment |
Approval | Remediation | Runtime verification | Residual risk
~~~

### 28.5. Questions

1. Why did 4/4 Ready at 08:45 not prove recovery capability?
2. Will fixing the current Deployment template recreate new Pods through `enforce`?
3. If an exception is needed, why not exempt the ReplicaSet controller?
4. How should CronJobs, StatefulSets, or Jobs be checked before a policy change?

## 29. Lab H — Simulating Exemption Risk

### 29.1. Goal

Understand the three exemption dimensions and why a controller exemption has a huge blast radius. The lab **does not access** `kube-apiserver`.

### 29.2. Python Fixture

~~~python
exemptions = {
    "usernames": {"system:serviceaccount:system:example-controller"},
    "runtimeClasses": {"trusted-special-runtime"},
    "namespaces": {"system-maintenance"},
}

requests = [
    {"id": "a", "user": "alice", "namespace": "payments", "runtimeClass": None},
    {"id": "b", "user": "alice", "namespace": "system-maintenance", "runtimeClass": None},
    {"id": "c", "user": "bob", "namespace": "payments", "runtimeClass": "trusted-special-runtime"},
    {
        "id": "d",
        "user": "system:serviceaccount:system:example-controller",
        "namespace": "payments",
        "runtimeClass": None,
    },
]

def exemption_reasons(request, policy):
    reasons = []
    if request["user"] in policy["usernames"]:
        reasons.append("USERNAME")
    if request["namespace"] in policy["namespaces"]:
        reasons.append("NAMESPACE")
    if request["runtimeClass"] in policy["runtimeClasses"]:
        reasons.append("RUNTIMECLASS")
    return reasons

observed = {r["id"]: exemption_reasons(r, exemptions) for r in requests}
assert observed == {
    "a": [],
    "b": ["NAMESPACE"],
    "c": ["RUNTIMECLASS"],
    "d": ["USERNAME"],
}
print("LAB_H_EXEMPTION_FIXTURE", observed)
~~~

### 29.3. Explanation

For an exempted request, all three PSA modes are **skipped** according to the exemption mechanism. However, the Python fixture does not simulate authentication, impersonation, controller request principals, RuntimeClass API semantics, or cluster audit logging.

### 29.4. Governance Exercises

- If a user can create Pods and choose `runtimeClassName: trusted-special-runtime`, what PSA bypass path arises?
- Exempting a namespace hosting multiple apps affects what scope?
- Is exempting the username of a controller that creates Pods on behalf of users more dangerous than exempting a human developer's username on direct Pods?
- What monitoring is needed when `audit-violations` is absent on exempt requests?

## 30. Lab I — Comparing Two Policy Versions Before Upgrade

### 30.1. Goal

Drill the difference between a pinned PSS check set and a newer post-upgrade set; **does not require fetching real cluster policy docs** and does not alter the API server.

### 30.2. Python Fixture

~~~python
# Example only: fake rule IDs, NOT actual Kubernetes v1.34/v1.35 changes.
policy_old = {"noPrivileged", "noHostPath", "nonRoot", "seccomp"}
policy_new = policy_old | {"approvedSysctlListChange", "newVolumeFieldReview"}

workload = {
    "name": "legacy-writer",
    "violations": {"newVolumeFieldReview"},
}

def policy_failures(pod, rules):
    return sorted(pod["violations"] & rules)

old_fail = policy_failures(workload, policy_old)
new_fail = policy_failures(workload, policy_new)
assert old_fail == []
assert new_fail == ["newVolumeFieldReview"]
print("OLD_POLICY_ERRORS:", old_fail)
print("NEW_POLICY_ERRORS:", new_fail)
print("LAB_I_VERSION_DELTA_FIXTURE_ONLY")
~~~

### 30.3. Takeaways

Passing an older version and failing a newer version is a realistic scenario as PSS evolves. However, **`newVolumeFieldReview` and `approvedSysctlListChange` are completely fictional names**, not actual rules added by Kubernetes in v1.35. Check the PSS diff/release notes for your exact cluster version and run `warn`/`audit`/dry-run.

### 30.4. Using This Lab in an Upgrade Plan

1. Pin current versions in critical namespaces.
2. Identify the target Kubernetes minor and PSS versions.
3. Review actual check diffs; assign owners to affected workload groups.
4. Collect warnings/audit data at the target version.
5. Fix non-compliant templates and test scaling/rollout in staging.
6. Advance `enforce-version` during a change window rather than auto-mutating `latest`.

## 31. Runbook When New Pod Creation Is Rejected by PSA

### 31.1. Investigation Triage Flow

~~~mermaid
flowchart TD
  ERR["Pod/ReplicaSet creation fails"] --> RB{"API denied? Forbidden?"}
  RB -->|"No"| OTHER["Check scheduler, image, quota, PVC, runtime"]
  RB -->|"Yes"| MSG{"Error states violates PodSecurity?"}
  MSG -->|"No"| AUTH["Review RBAC and other admission webhooks"]
  MSG -->|"Yes"| POL["Read namespace enforce level/version/defaults/exemption"]
  POL --> FIELD["Identify PSS fields causing denial"]
  FIELD --> FIX{"Can fix manifest/image?"}
  FIX -->|"Yes"| REPAIR["Non-root, seccomp, capabilities, volumes, etc."]
  FIX -->|"No"| EX["Risk-approved scoped exception design"]
  REPAIR --> TEST["Server dry-run / staging / canary"]
  EX --> TEST
  TEST --> READY{"Pod recreation and SLO pass?"}
  READY -->|"Yes"| CLOSE["Record evidence and close"]
  READY -->|"No"| ERR
~~~

### 31.2. Minimum Evidence to Collect

~~~text
Incident/Change ID:
Cluster context, namespace:
Effective enforce/audit/warn levels and versions:
API server version and admission defaults known?:
Resource type requested (Pod/Deployment/Job):
Pod UID (if any) / request audit ID:
ServiceAccount/controller identity:
Image digest, workload owner:
PSS violation reason fields (redacted):
Other RBAC/webhook/quota errors:
ReplicaSet/Job controller events:
Ready/desired replicas, user-facing SLO:
Approved fix/rollback and verifier:
~~~

Do not paste full Pod request bodies if they contain Secret data/tokens, credentials in env vars, or internal sensitive URLs.

### 31.3. Scoping Failure and Impact

When a Pod is rejected at creation, there is usually **no Pod object for `kubectl describe pod NAME`**; check controller events and API audit request events. If a Deployment resource was created, inspect ReplicaSet `FailedCreate`/conditions instead of looking only for a non-existent Pod.

### 31.4. Fixing by Root Cause

| Violation | Typical Appropriate Fix |
|---|---|
| `privileged: true` | Remove privileged need; isolate privileged platform component if truly required |
| `hostPID/hostNetwork/hostIPC` | Use default namespaces or controlled platform mechanisms |
| `hostPath` | Use appropriate PVC/`emptyDir`/CSI; avoid host filesystem |
| `runAsNonRoot` invalid | Fix image/user, file permissions, and process ports |
| `allowPrivilegeEscalation` missing/true | Set `false` when workload supports it and test setuid behavior |
| `capabilities.drop` missing ALL | Drop `ALL` and add back minimal capabilities only if PSS/version permits |
| `seccompProfile` missing | Use `RuntimeDefault` or approved `Localhost` on Linux |
| Unsafe SELinux/AppArmor type | Use runtime/default or approved profile/type |
| Blocked by newer PSS version | Read policy diff and fix manifest; do not pin back permanently |

### 31.5. Rollback Under Change Control

Prefer restoring a **known-good compliant image/manifest** and approved policy version rather than lowering `enforce` for the entire namespace. If emergency posture changes are unavoidable, document scope, approval, monitoring, expiry, and policy restoration plan—never "drop to privileged and forget".

### 31.6. Closure Verification

- New Pods are created in the namespace with appropriate enforcement.
- Deployment/Job reaches expected replicas/completions.
- Restricted warning/audit violations are resolved or tracked with time-bound governance.
- No label drift or unreviewed exemptions remain.
- Canary/scale/node-drain paths have been tested.
- Both application SLOs and security controls are satisfied.

## 32. Runbook When Warnings/Audit Spike Without Pod Rejections

### 32.1. Check Effective Modes

Having `warn=restricted`/`audit=restricted` with `enforce=baseline` is **intentional** during migration. Do not assume PSA is broken simply because there are no rejections. The right response is triaging warnings, gauging risk, and planning fixes.

### 32.2. Separating "New Violations" from "Pre-Existing Debt"

- Newly deployed template violating Target Restricted.
- Pods running since before the namespace was tightened.
- Infrequent workloads (CronJobs, migration Jobs) not yet creating new Pods.
- A client continuously retrying the same rejected request, generating flood audit events.
- An exempt namespace producing no violation annotations.

Design deduplication by workload/namespace/policy field/version so alerts are not flooded by controller retries.

### 32.3. Prioritizing Remediation

| Violation | Typically Higher Priority Because |
|---|---|
| Privileged / hostPath / host namespaces | Blast radius reaches the node |
| Unapproved capabilities / seccomp Unconfined | Kernel attack surface |
| Not non-root / privilege escalation | Process privilege elevation |
| Unsafe SELinux/AppArmor settings | Weakened confinement |
| Missing `securityContext` in an init container | Prevents overlooking a Pod phase |
| PSS version mismatch | Can block Pods upon policy upgrade even if unblocked now |

Final priority depends on data/trust domain, exposure, and compensating controls—not raw finding counts alone.

### 32.4. Do Not Disable Auditing to Make Dashboards Look Good

Switching `audit=privileged` or disabling the API audit pipeline to drop violations to zero means **losing visibility**, not remediating. Maintain source evidence and owner SLAs while filtering/deduplicating properly.

## 33. GitOps, Drift Detection, and Change Control

### 33.1. Two Configuration Sources to Reconcile

A repository contains:

~~~yaml
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.34
~~~

Yet the live Namespace might have been changed to `baseline` by someone, or have unexpected cluster defaults/exemptions. GitOps sync PASS does not guarantee effective admission if GitOps does not manage that namespace or permissions were tampered with.

### 33.2. Drift Analysis

Reconcile at least:

1. Git namespace labels vs. **live Namespace labels**.
2. Cluster defaults + exemptions from Platform sources.
3. PSS version evaluated by the API server.
4. Running Pods not meeting target.
5. Admission results from canary/server dry-runs.
6. Controller reconciliation and availability.

### 33.3. Approval by Change Type

| Change | Who Approves | Evidence |
|---|---|---|
| Raising `warn/audit` target level | Platform + Security | Backlog, healthy audit ingestion |
| Raising `enforce` level | App owner + Platform + SRE | Canary, rollout, recovery paths |
| PSS version bump | Platform + Security | Release diff, integration test |
| New exemption | Security/risk owner | Exception scope/TTL/monitoring |
| Lowering `enforce` | Incident/change approver | Impact, alternatives, rollback expiry |
| Disabling API audit | Not a routine mitigation | Special risk/governance |

### 33.4. Never Let Workloads Mutate Policy Themselves

An app's Helm chart must never lower namespace `enforce` to "ensure installation". Namespace posture is a governance asset; app charts should require operators to prepare a compliant namespace or surface a clear configuration error rather than seizing control-plane permissions.

## 34. Exemptions and Break-Glass Must Not Become Long-Term Bypass Paths

### 34.1. When Exceptions Are Truly Needed

A CNI/CSI/node agent may require host access beyond Restricted. Place it in a clearly owned infrastructure namespace with a separate policy at the needed level, combined with trusted images, node admission, minimized host privileges, practical seccomp/LSM, and extra auditing.

### 34.2. Break-Glass Checklist

- Incident ID/approver recorded.
- Exact workload, namespace, and required privilege path identified.
- Remediation/known-good rollback prioritized first.
- If policy must be lowered, minimize scope and duration.
- Automation/scheduled review tracks exception expiry.
- Monitor all Pod creations during the exception window.
- Reapply intended labels and verify once resolved.
- Postmortem explains why normal release gates missed it.

### 34.3. Exempting a User Differs from Exempting a Controller

The user directly creating a Pod and the controller creating Pods on the user's behalf are usually **two different authenticated identities**. Exempting an end user may not let Deployment Pods pass; exempting the ReplicaSet controller opens a massive PSA bypass scope. Do not solve errors by exempting controllers cluster-wide.

### 34.4. Exception Burn-Down Plan

Every exception needs a remediation ticket, owner, deadline, and periodic verification of whether it is still needed. A "temporary privileged namespace" sitting around for years without dedicated auditing can become a privilege escalation path for other workloads.

## 35. Real-World Scenarios: Predicting PSA Outcomes Accurately

### Scenario 1 — `enforce=baseline`, `warn=restricted`

Pod is not privileged/hostPath, yet lacks `runAsNonRoot` and `seccompProfile`. **Expected result:** may pass PSA Baseline, while receiving a Restricted warning. **Do not** conclude the Pod is secure under Restricted.

### Scenario 2 — Only `audit=restricted` Enabled

Team claims all violating Pods are blocked. **Answer:** false; audit does not reject. You must know enforce defaults/labels and other admission controls to determine whether requests are accepted.

### Scenario 3 — Audit Missing from `kubectl get events`

PSA audit annotations live on API audit events, not necessarily in the Events API. Check audit policy/collectors and access permissions instead of tweaking PSS because "there are no events".

### Scenario 4 — Label Added to **Pod** Instead of Namespace

Developer adds `pod-security.kubernetes.io/enforce: restricted` to Pod metadata. **Answer:** does not alter the namespace's PSA mode. Policy labels belong on the Namespace (or control-plane defaults).

### Scenario 5 — Namespace Lacks an `enforce` Label

Platform enforces `enforce=baseline` via cluster defaults. A script assumes the namespace is unrestricted. **Answer:** the script inferred wrongly; inspect defaults and exemptions.

### Scenario 6 — Deployment Saved, Yet Pods Fail to Create

Deployment manifest contains `hostPath`; creating the Deployment succeeds, while ReplicaSet reports `FailedCreate` when creating Pods. **Answer:** enforce checks actual Pod creation; workload templates typically trigger warn/audit first. Check controller events.

### Scenario 7 — CronJob Fails Only When Scheduled

Namespace raised enforce on Monday; a CronJob running Sunday fails to create its Pod and is rejected. **Answer:** inventory infrequently executed workloads and test templates before the change.

### Scenario 8 — `privileged` Pod Still Running After Raising to Restricted

**Answer:** PSA does not evict existing Pods. This is remediation debt. Upon recreation, the Pod may be rejected. Do not treat Running as compliant.

### Scenario 9 — `warn` Shown While `kubectl apply` Succeeds

**Answer:** expected `warn` behavior. The Pod/Deployment is admitted if enforce/other admission permits; warnings tell developers to fix manifests before Restricted becomes enforced.

### Scenario 10 — `Forbidden` Without Mentioning PodSecurity

A user lacks RBAC `create pods`. **Answer:** do not blame PSA. Inspect API error text, audit user/authorization, and webhook responses.

### Scenario 11 — `Forbidden: violates PodSecurity`

Pod lacks dropping `ALL` Linux capabilities under Restricted. **Answer:** fix `securityContext.capabilities.drop` per PSS version and image needs; do not request `cluster-admin` since RBAC is not the cause.

### Scenario 12 — Image Signed, Yet Pod Rejected by PSA

**Answer:** image signatures verify artifact/trust identity per policy, not Pod security constraints. Fix the manifest.

### Scenario 13 — Pod PASSES Restricted, Yet Image Has CVEs

**Answer:** PSA does not scan images. Keep admission alongside SBOM/CVE scanning, signatures/provenance, and separate runtime protections.

### Scenario 14 — Pod PASSES Restricted Without `readOnlyRootFilesystem`

**Answer:** PSS Restricted does not mandate read-only rootfs by default. If required by the organization, add ValidatingAdmissionPolicy/Kyverno/OPA/Gatekeeper.

### Scenario 15 — Privileged Init Container

Main app is non-root with `RuntimeDefault` seccomp, while an init container is `privileged`. **Answer:** policy evaluates the whole Pod; relevant init/ephemeral containers must comply too—there is no "averaging" across containers.

### Scenario 16 — Cluster Upgrade and `latest`

After upgrading Kubernetes, a Pod template starts emitting new PSS warnings even though Git did not change. **Answer:** `latest` now points to a newer policy version. Check the PSS diff, pin if needed, and migrate in a controlled manner.

### Scenario 17 — Newer `audit-version`, Older `enforce-version`

Audit violations rise while enforce still admits Pods. **Answer:** this can be an intentional readiness measurement for a policy upgrade, not necessarily drift.

### Scenario 18 — Exempting ReplicaSet Controller Username

Platform tries to "eliminate FailedCreate" by exempting the controller principal. **Answer:** high risk because the controller can create Pods on behalf of any user creating matching Deployments. Never use this shortcut.

### Scenario 19 — Exempting a User-Selectable RuntimeClass

A user authorized to create Pods can set an exempt `runtimeClassName`. **Answer:** can bypass PSA; protect RuntimeClass selection/privileges via admission governance.

### Scenario 20 — Exempting a System Namespace

A namespace hosting CNI/CSI node agents is exempted from PSA. **Answer:** may be justified, yet requires restricting who creates workloads, enforcing image provenance, auditing, and monitoring `pod_security_exemptions_total`.

### Scenario 21 — Exempt Request Missing `audit-violations`

**Answer:** exemptions skip enforce/audit/warn; do not treat missing annotations as compliant. Maintain separate exemption monitoring.

### Scenario 22 — Server Dry-Run of Label Returns Warnings

`kubectl label --dry-run=server` reports existing Pods violate Restricted. **Answer:** no namespace label update occurred and Pods were not modified. Use output as backlog, not as proof enforcement is deployed.

### Scenario 23 — Pod Dry-Run PASSES After Namespace-Label Dry-Run

The Pod request still uses the old live policy, not the label simulated in the earlier dry-run request. **Answer:** two independent requests; only a real test namespace with the target mode/version validates enforcement in a lab.

### Scenario 24 — API Audit Pipeline Disabled

Team enables `audit=restricted` and reports "zero violations in three days". **Answer:** inconclusive when audit policy/pipeline is not ingesting annotations. Restore observability and assess backlog.

### Scenario 25 — GitOps Status Synced, Yet 0 Ready

Deployment template was stored, while the ReplicaSet cannot create Pods due to PSA. **Answer:** distinguish resource sync from runtime health; check `FailedCreate` and ReplicaSet conditions.

### Scenario 26 — Developer Allowed to Edit Namespace

A Helm release lowers enforce to Privileged and reverts it afterward. **Answer:** security window risking bypass by other workloads. Restrict namespace update permissions and require fixing the chart.

### Scenario 27 — Windows Pod and Linux Restricted Controls

A custom admission linter demands `seccompProfile` on a Windows Pod. **Answer:** incompatible with PSS OS-specific fields; inspect `spec.os.name` and PSS version, and apply separate Windows policies.

### Scenario 28 — AppArmor Localhost Profile Allowed by PSS

Pod declares a Localhost profile not loaded on the node; PSA allows it yet runtime fails to start. **Answer:** PSS checks do not guarantee the profile exists or is enforced on nodes. Run node inventory and canaries.

### Scenario 29 — Single Namespace Mixing Trust Domains

One agent needs `hostPath`, regular APIs do not. Team downgrades the entire namespace to Privileged. **Answer:** isolate the system agent/namespace by owner and policy with compensating controls; never widen privileges for all apps.

### Scenario 30 — Pod `Running`, Yet Data Exfiltration Occurs

Restricted Pod still holds permission to read a Secret and unrestricted egress. **Answer:** PSA does not replace Secrets RBAC, mTLS, egress NetworkPolicy, or application authorization. Add defense-in-depth.

## 36. Reliable PSA Deployment Checklist

### A. Governance and Scope

- [ ] Inventory namespaces, owners, workload classes, and data sensitivity.
- [ ] Know cluster version, API server admission configuration, and supported PSS versions.
- [ ] Identify cluster-wide defaults/exemptions and their administrators.
- [ ] Establish a minimum baseline for application namespaces.
- [ ] Prevent app teams from arbitrarily lowering `enforce` or editing control-plane exemptions.
- [ ] Manage Namespace labels via change control/GitOps with drift checks.
- [ ] Protect exempt RuntimeClasses (if any) from uncontrolled selection.
- [ ] Never exempt controller usernames cluster-wide just to resolve Pod creation failures.

### B. Labels and Versions

- [ ] `pod-security.kubernetes.io/enforce` has an approved level.
- [ ] `pod-security.kubernetes.io/audit` measures the target level (typically Restricted).
- [ ] `pod-security.kubernetes.io/warn` surfaces clear feedback to developers.
- [ ] `enforce-version` is pinned/tested if stability is required by the organization.
- [ ] `audit-version` and `warn-version` do not drift outside the change plan.
- [ ] All labels are placed on the Namespace object, not Pods.
- [ ] Never assume a namespace without labels has no enforcement if control-plane defaults exist.
- [ ] Schedule PSS version upgrades alongside Kubernetes release reviews.

### C. Workload Templates

- [ ] Checked Deployments, StatefulSets, DaemonSets, Jobs, CronJobs, and direct Pods.
- [ ] Checked app, init, sidecar, and ephemeral containers per PSS version.
- [ ] No `privileged`/`hostPID`/`hostNetwork`/`hostIPC`/`hostPath` unless separately approved.
- [ ] Restricted workloads run non-root and `allowPrivilegeEscalation: false` where Linux policy requires.
- [ ] Linux capabilities minimized; drop `ALL` under Restricted.
- [ ] Explicit `seccompProfile` at appropriate level; `Localhost` profiles governed.
- [ ] AppArmor/SELinux settings comply with PSS and node support.
- [ ] Volume types and sysctls follow policy per PSS version.
- [ ] Do not confuse PSS Restricted with mandatory read-only rootfs or signed images.
- [ ] Do not alter labels to mask app permission/image compatibility errors.

### D. Admission and Audit

- [ ] Understand `enforce` only rejects violating Pod requests without auto-fixing Pods.
- [ ] Understand `warn` does not reject, and `audit` writes **API audit annotations**.
- [ ] Audit policy/collectors retain PSA annotations with proper access/retention.
- [ ] Monitor `pod_security_evaluations_total`, `pod_security_exemptions_total`, and `pod_security_errors_total` where available.
- [ ] Defined how CI/GitOps API clients surface warnings.
- [ ] Do not replace full API auditing with `kubectl get events`.
- [ ] Monitor exempt requests separately rather than assuming violation annotations exist.
- [ ] Distinguish PSA denials, RBAC denials, validating webhook errors, and quota errors.
- [ ] Security logs exclude unnecessary raw credentials, Secrets, or private tokens.

### E. Transition and Availability

- [ ] Used target-level `warn/audit` before `enforce` to gauge backlog.
- [ ] Ran server-side dry-runs in a test namespace/cluster.
- [ ] Fixed images/manifests and ran functional integration tests with non-root, seccomp, and volumes.
- [ ] Audited existing non-compliant Pods; changing labels does not evict them.
- [ ] Checked ReplicaSet `FailedCreate` and Deployment desired/Ready replicas.
- [ ] Checked infrequently run CronJob/Job templates.
- [ ] Tested HPA scale-out, rolling updates, node drain/replacement, and recovery.
- [ ] Validated in a canary namespace or representative workload before production.
- [ ] Documented rollback to a known-good compliant release.
- [ ] Emergency exceptions have an owner, risk approval, expiry, and monitoring.

### F. Defense-in-Depth

- [ ] Image digest/provenance/signature/SBOM/CVEs verified by separate pipeline/tools.
- [ ] Kubernetes RBAC/ServiceAccounts least-privileged, avoiding unnecessary default tokens.
- [ ] Secret management, credential rotation, auditing, and encryption at rest have owners.
- [ ] CNI NetworkPolicy/egress restrictions verified effective where needed.
- [ ] Runtime seccomp/AppArmor/SELinux/node hardening backed by separate evidence.
- [ ] Application authorization does not rely on PSA for tenant/data isolation.
- [ ] Resources/quotas, readiness/liveness, and observability governed.
- [ ] Pods passing admission yet failing at runtime are triaged at the proper layer.

### G. Post-Audit and Continuous Improvement

- [ ] Live Namespace labels match Git source and cluster-default policy.
- [ ] No unapproved `enforce=privileged` or exemption drift.
- [ ] Running Pod posture evaluated alongside admission evaluation metrics.
- [ ] Dashboard tracks violations by namespace/owner/PSS version.
- [ ] Runbooks exist for Pod `Forbidden`, ReplicaSet `FailedCreate`, and audit gaps.
- [ ] Incidents after PSS version bumps reviewed and test suites updated.
- [ ] Never declare production PASS based solely on running Python fixtures.

## 37. Evaluation Rubric and Lab Report

### 37.1. Rubric

| Criterion | Passing | Failing |
|---|---|---|
| PSS vs. PSA | Distinguishes policy specification from admission mechanism | Calls both a single syscall security tool |
| Three modes | Clearly states enforce rejects, audit annotates, warn notifies client | Believes warn/audit block Pods |
| Namespace labels | Uses all six keys and valid level/version values | Places mode labels on Pods |
| Defaulting | Understands cluster defaults/exemptions when labels are empty | Concludes missing enforce label = unrestricted |
| Versioning | Understands `latest`/pinned and upgrade deltas | Hard-codes a PSS version higher than cluster |
| Pod vs. controller | Knows Deployment template may be accepted while Pod is rejected | Reports deployment accepted = ready |
| Legacy Pods | Knows existing Pods are not evicted upon raising enforce | Thinks changing labels fixes all running Pods |
| RBAC governance | Restricts permission to change Namespaces and exemptions | Allows app Helm chart to lower enforce |
| Exemption scope | Understands usernames/runtimeClasses/namespaces and controller risk | Exempts ReplicaSet controller to fix errors |
| Audit evidence | Distinguishes API audit annotations from Kubernetes Events | Inspects only `kubectl get events` |
| PSS Restricted | Grasps core controls and limits | Claims Restricted mandates image signatures |
| Lab A/B | Accurate policy/mode/version fixtures | Claims real API server tested when running Python only |
| Lab C | Read-only metadata inspection, notes limitations | Dumps entire kubeconfig/secrets |
| Lab D | Server-side dry-run and understands independent requests | Believes label dry-run altered Namespace |
| Lab E/F | Distinguishes Pod admission from audit annotations | Uses mocked outputs as production audit evidence |
| Lab G | Has rollback/canary/scale test plan | Downgrades cluster-wide namespaces to rescue |
| Lab H/I | Evaluates exempt scope and policy version drift | Stops monitoring because of exemptions |
| Incident response | Ties owner/SLO/security posture and evidence | Disables PSA uncontrollably |
| Delivery | Modifies only scoped manifests and labels under change approval | Deletes Pods across the namespace to test |

### 37.2. Lab Report Template

~~~text
Assignment: deployment-controls-002
Topic: Pod Security Admission with enforce, audit, and warn
Module: DEVSECOPS_CONTAINER_SECURITY
Mode: Python fixtures / authorized Kubernetes test namespace
Production policy changes made: NO

Cluster and namespace context:
  kube-apiserver version:
  namespace:
  responsible owner:
  effective cluster PSA defaults (if known):
  configured exemptions (if known):

Current namespace labels:
  enforce / version:
  audit / version:
  warn / version:
  Kubernetes/PSS version:

Workload inventory:
  Deployment/StatefulSet/DaemonSet/Job/CronJob templates:
  initializers/sidecars/ephemeral containers:
  running noncompliant Pods:
  target Restricted violation categories:
  expected Pod recreation paths:

Lab results:
  A mode fixture: PASS / FAIL / NOT_EXECUTED
  B labels/version fixture: PASS / FAIL / NOT_EXECUTED
  C metadata-only kubectl: PASS / FAIL / NOT_EXECUTED
  D server-side dry-run in test cluster: PASS / FAIL / NOT_EXECUTED
  E Deployment vs Pod simulation: PASS / FAIL / NOT_EXECUTED
  F API audit annotation fixture: PASS / FAIL / NOT_EXECUTED
  G rollout incident tabletop: PASS / FAIL / NOT_EXECUTED
  H exemption fixture: PASS / FAIL / NOT_EXECUTED
  I version upgrade fixture: PASS / FAIL / NOT_EXECUTED

Security and availability evidence:
  denied Pod requests and reason:
  warning/audit signal and retention:
  ReplicaSet/Job FailedCreate incidents:
  currently Ready and expected replicas:
  HPA/CronJob/rollout/node-drain test scope:
  RBAC and namespace label change approval:
  exception owner / deadline:
  rollback and next action:
  unknowns:
~~~

### 37.3. Grading Unexecuted Sections

Lack of a Kubernetes lab is no reason to fabricate results. Learners can complete fixtures and accurately document `NOT_EXECUTED` for server dry-runs. Reasoning quality regarding **mode, request type, namespace/defaults, PSS version, and operational impact** matters more than holding production privileges.

### 37.4. Cleanup

Python labs create data only in RAM and generate no Kubernetes resources. Lab C only reads metadata. Lab D uses `--dry-run=server`, requiring no Pod/Namespace deletion when run properly. If an organization provisions a dedicated lab namespace, clean up only resources with **confirmed ownership**, never running `kubectl delete --all`, `docker system prune`, or deleting shared PVCs.

## 38. References and Checking the Exact Version

PSA/PSS and Kubernetes API behavior must be checked against the **actual cluster `kube-apiserver` version**. The official sources below cover labels, modes, policy versions, exemptions, admission, and related security boundaries:

1. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — three modes, namespace labels, workload templates, exemptions, metrics.
2. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged/Baseline/Restricted specifications and allowed fields per version.
3. [Kubernetes — Enforce Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/) — examples and server-side dry-run exploration.
4. [Kubernetes — Enforce Pod Security Standards by Configuring the Built-in Admission Controller](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-admission-controller/) — control-plane defaults and exemptions.
5. [Kubernetes — Apply Pod Security Standards at the Namespace Level](https://kubernetes.io/docs/tutorials/security/ns-level-pss/) — phased `warn/audit/enforce` lab.
6. [Kubernetes — Audit Annotations](https://kubernetes.io/docs/reference/labels-annotations-taints/audit-annotations/) — `pod-security.kubernetes.io/audit-violations`, `enforce-policy`, and `exempt`.
7. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit policies, event stages, backend/logging, and retention.
8. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — admission chain, PodSecurity controller, and built-in controllers.
9. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — mutating/validating webhooks and side effects.
10. [Kubernetes — Declarative Management of Kubernetes Objects](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/) — Git-managed manifests and reconciliation.
11. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — permissions to create Pods, edit Namespace metadata, and cluster-scoped resources.
12. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Pods/ReplicaSets, rollouts, and conditions.
13. [Kubernetes — ReplicaSet](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/) — Pod creation via controller.
14. [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) and [CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — scheduled/batch Pod creation.
15. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root, `allowPrivilegeEscalation`, seccomp, and Linux capabilities.
16. [Kubernetes — Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/) — runtime syscall filters and `RuntimeDefault`.
17. [Kubernetes — AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/) — AppArmor profile integration.
18. [Kubernetes — Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/) — defense-in-depth beyond admission.
19. [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) — overview of complementary security controls.
20. [Kubernetes — API Server Dry Run](https://kubernetes.io/blog/2019/01/14/apiserver-dry-run-and-kubectl-diff/) — differences between server dry-run and apply; verify version/flags.
21. [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — quotas are not PSS.
22. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — network isolation outside PSA's scope.
23. [Kubernetes — ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity and RBAC distinct from PSA.
24. [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — complementary controls.

### 38.1. Using Sources Across Different Environments

- Match the documentation version to your organization's **cluster minor version**; if the main URL shows a newer Kubernetes release, pick your version in the documentation selector.
- Check `pod-security.kubernetes.io/*-version` to identify the **pinned** policy rather than guessing solely from `kube-apiserver` version.
- Read release notes when upgrading Kubernetes/PodSecurityAdmission.
- Consult vendor/platform docs to verify control-plane config access, RBAC, audit availability, and limitations.
- Do not infer Docker/kubelet runtime settings from PSA labels: verify them separately.

### 38.2. Content Boundaries

Manifests with `registry.example.invalid` or `VERIFIED_DIGEST` are templates and cannot be deployed as-is. Python fixtures prove only the simulated logic; Kubernetes commands are presented **assuming lab permissions and namespaces** without having been executed live. This document does not certify any specific cluster or production namespace as secure.

## 39. Summary: Use `enforce` to Protect, `warn` and `audit` to Improve

Pod Security Admission is the **Pod configuration control gate** inside `kube-apiserver`. It helps block Pods with dangerous privileged settings under Pod Security Standards, yet succeeds only when paired with Namespace label governance, exception control, policy versioning, workload template evaluation, recovery readiness, and an audit pipeline.

Ten practical principles:

1. **Distinguish PSS and PSA.** PSS defines Privileged/Baseline/Restricted; PSA enforces those levels via enforce/audit/warn at admission.
2. **Only `enforce` rejects Pods for mode violations.** `warn` gives client feedback; `audit` adds API audit annotations. Both observation modes are **not** barriers.
3. **Namespaces are the configuration scope.** Labels sit on Namespace objects; effective behavior also depends on cluster defaults, exemptions, and server version.
4. **The three modes can use different levels/versions.** `enforce=baseline` paired with `warn/audit=restricted` is a safe way to measure readiness before enforcing Restricted.
5. **Do not confuse Deployment accepted with Pod accepted.** Workload templates trigger warn/audit; enforce mainly acts on actual controller Pod admission.
6. **Raising namespace policy does not fix old Pods.** Violations may surface only during rollouts, HPA scale-out, node failures, or CronJobs; test recovery before enforcing.
7. **Pin PSS versions intentionally.** `latest` can alter checks after Kubernetes upgrades; version pinning must be managed alongside rollouts and release notes.
8. **Exemptions are sensitive bypass paths.** Username/runtimeClass/namespace exemptions skip all three modes; exempting a controller opens a massive scope.
9. **Verify with evidence.** Use server dry-runs, audit annotations, controller events, `pod_security_*` metrics, live namespace labels, running Pods, and integration tests. Never report PASS from fixtures alone.
10. **PSA does not replace defense-in-depth.** Continue managing image signatures/SBOMs/CVEs, ServiceAccount/RBAC, secrets, network policies, seccomp/AppArmor/SELinux, and runtime incident response.

In **DEVSECOPS_CONTAINER_SECURITY**, the questions to answer before every policy change are: **"Which level/version does this namespace currently enforce, what will audit and warn reveal, who can exempt or downgrade the policy, can new and controller-created Pods still run, and what evidence proves both security and availability are maintained?"**
