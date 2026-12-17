# Exceptions, Exemptions, and Handling Checker Unavailability

A CI/CD pipeline can verify CVEs, SBOMs, image signatures, and provenance before deployment. Kubernetes also inspects manifests via Pod Security Admission, `ValidatingAdmissionPolicy`, or admission webhooks. Yet two situations are frequently confused:

- **The policy genuinely detects a violation:** an unsigned image, privileged Pod, wrong registry source, or vulnerabilities exceeding thresholds.
- **The checker cannot reach a verdict:** scanner connection timeout, unresponsive registry, webhook timeout, TLS certificate error, or unreachable provenance evidence store.

These two situations require **different decisions**. "Unable to scan" must never be turned into "scanned and safe," nor should an external webhook be configured in a way that paralyzes all cluster recovery operations when the webhook itself experiences an outage.

This lesson belongs to the **Deployment Controls** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, connecting container security from build, vulnerability scanning, SBOM, image verification, and registry controls through runtime workload protection. Its focus is **approved exceptions, scoped exemptions, fail-open/fail-closed choices, and resilience when security tooling is unavailable**.

> **Principle:** A valid exception is a **specific, temporary, accountable, and evidence-backed** risk acceptance decision. Missing check results caused by a technical failure are **not** an approved exception.

## Learning Objectives

After this lesson, you can:

1. Distinguish **policy violation**, **checker error**, **unknown/unverified**, **approved exception**, and **successful validation** across CI, GitOps, and Kubernetes admission gates.
2. Accurately explain admission webhook `failurePolicy: Fail/Ignore`, the difference between a **checker invocation error** and an **explicit webhook denial**, and `Deny/Warn/Audit` modes in `ValidatingAdmissionPolicy`.
3. Document an exception record scoped accurately by image digest, policy ID, workload, namespace, environment, expiration, approvers, and compensating controls.
4. Identify risks from Pod Security Admission exemptions, namespace selectors, webhook exclusions, policy edit permissions, and uncontrolled "break-glass" access.
5. Choose fail-closed vs. fail-open **according to each layer's risk profile and architecture**, avoiding both security bypasses and dependency-loop outages.
6. Design highly available checkers with metrics, logging, recovery runbooks, and rollback; separate CI/platform/security/on-call responsibilities.
7. Practice read-only audits, positive/negative Pod Security Admission tests via server-side dry-run, and offline checker simulations **without disrupting production admission**.
8. Verify the final state: expired exceptions are revoked, policies return to enforcing, and releases passed during degraded windows are re-scanned with backfilled evidence.

## 1. Where Are Deployment Control Gates Located?

```mermaid
flowchart TD
    S["Source + PR"] --> B["CI build and dependency scan"]
    B --> E["SBOM, provenance, and image signature"]
    E --> R["Registry quarantine / promotion"]
    R --> G["GitOps / release approval"]
    G --> A["Kubernetes API admission"]
    A --> W["Workload running on node"]
    W --> O["Runtime telemetry and continuous compliance"]
    X["Exception registry with owner + TTL"] -. "Scoped decision" .-> B
    X -. "Scoped decision" .-> G
    X -. "Scoped decision" .-> A
    H["Incident / recovery process"] -. "Monitoring and remediation" .-> X
```

Each gate has distinct targets and independent failure modes:

| Gate | Data to Verify | Potential Causes of Failure | Primary Owner |
| --- | --- | --- | --- |
| PR / CI | IaC/Pod YAML, SAST, dependencies, CVEs, secrets | Tool error exit, CVE feed outage, timeout, policy violation | CI team + app/security |
| Image promotion | Digest, SBOM, signature, attestation, registry ACL | Registry/signature verification service outage, wrong signer | Release/platform + supply-chain security |
| GitOps | Manifest diff, deploy permissions, exception approvals | Git unavailable, drift, missing evidence, wrong permissions | Platform + release manager |
| API admission | Pod spec, RBAC/PSA, CEL/webhook policies, image trust | Policy deny, webhook TLS/network error, policy eval error | Cluster security + platform |
| Runtime | Process activity, drift, network, filesystem | Missing sensor, telemetry disconnect, genuine alert | SOC + workload owner |

**Do not treat "scanned in CI" as "always protected at deploy time"**: image tags can change, controllers can spawn new Pods, and direct deploys can bypass CI. Anchor controls with **immutable digests + signed attestations + admission + audit**.

### 1.1 Checker Result Classification Flow

```mermaid
flowchart TD
    Q["Receive check request"] --> C{"Checker and evidence available?"}
    C -- "No" --> U["CHECK_ERROR / UNKNOWN"]
    C -- "Yes" --> P{"Policy satisfied?"}
    P -- "Yes" --> OK["PASS"]
    P -- "No" --> V["POLICY_VIOLATION"]
    V --> EX{"Valid, in-scope exception exists?"}
    EX -- "Yes" --> AE["APPROVED_EXCEPTION + compensating controls"]
    EX -- "No" --> BL["BLOCK"]
    U --> H{"Risk + recovery path?"}
    H -- "Critical security gate" --> HOLD["HOLD / no promotion"]
    H -- "Controlled non-critical step" --> DEG["DEGRADED + verification debt logged"]
```

This diagram represents an **organizational decision workflow**, not an automatic Kubernetes state machine. For webhooks, error handling depends on `failurePolicy`; for CI, the organization must explicitly program the corresponding behavior.

## 2. Five Decision States That Must Not Be Equated

| State | Meaning | Typical Production Handling |
| --- | --- | --- |
| `PASS` | Checker returned a valid result with sufficient evidence and no rule violations | Proceed with release |
| `POLICY_DENY` | Check completed and detected a violation | Block or require a valid exception |
| `CHECK_ERROR` | Checker unreachable, timeout, crash, parse failure, or unverifiable evidence signature | Hold release; investigate availability and retry under control |
| `UNKNOWN` | Incomplete result, stale/digest-mismatched evidence, insufficient information | Do not assign PASS; HOLD per policy |
| `APPROVED_EXCEPTION` | Specific violation approved under explicit conditions and not yet expired | Allow **only** the recorded target/scope with compensating controls and audit |

Further distinctions:

- A **check error** does not mean the checker returned `allowed: false`.
- A **warning** is not an exception; users may see a warning without any formal risk acceptance record.
- A **green CI job** is insufficient if the scanner used `continue-on-error` or a gate skipped a step without checking `outcome`.
- **No vulnerabilities reported** differs from **fully scanned** if the vulnerability DB or SBOM is stale.
- A **CVE exception for one digest** does not automatically exempt other violations such as privileged Pods, missing signatures, or unauthorized Secret access.

### 2.1 Minimum Test Matrix

| Case | Checker Reachable? | Policy Verdict | Valid Exception Exists? | Expected |
| --- | --- | --- | --- | --- |
| Positive | Yes | PASS | Not needed | ALLOW |
| Negative | Yes | DENY | No | DENY |
| Exception | Yes | DENY | Yes, matching scope & TTL | CONDITIONAL ALLOW + audit |
| Exception mismatch | Yes | DENY | Digest/namespace mismatch | DENY |
| Scanner down | No | Unknown | Even with an old ticket | HOLD/INCONCLUSIVE for critical gates |
| Evidence stale | Yes | Unverifiable | No | HOLD |
| Expired approval | Yes | DENY | TTL expired | DENY |
| Policy service unavailable | No | Unknown | No | Apply designed `failurePolicy`; alert/incident |

## 3. Kubernetes Mechanisms: Fail-Open, Fail-Closed, Warn, and Audit

### 3.1 Admission Webhook `failurePolicy`

Dynamic webhooks are configured via `ValidatingWebhookConfiguration` or `MutatingWebhookConfiguration`. On a webhook:

- `failurePolicy: Fail`: if the API server **encounters an error calling or processing the webhook**, the corresponding admission request is rejected.
- `failurePolicy: Ignore`: if the webhook **errors**, the API server ignores the result from that webhook and continues through remaining checks; this does **not** bypass all policies or RBAC permissions.
- The current default in the webhook API is `Fail` when omitted.
- `timeoutSeconds` bounds wait time between **1–30 seconds**, defaulting to **10 seconds**. Timeouts are handled according to `failurePolicy`.

Crucial point: a webhook returning a valid `AdmissionReview` with **`allowed: false`** is an **explicit rejection**. `failurePolicy: Ignore` **does not turn that valid rejection into an acceptance**. `Ignore` applies only to errors/timeouts/invalid responses and failures covered by the failure policy.

| Webhook | Result | `Fail` | `Ignore` |
| --- | --- | --- | --- |
| Reachable | `allowed: true` | Continue to other policies | Continue to other policies |
| Reachable | `allowed: false` | DENY | **DENY** |
| Timeout/TLS/network error | No valid verdict | DENY | Skip failed webhook, continue admission |
| HTTP error or invalid response | No valid verdict | DENY | Skip failed webhook, continue admission |

**Never set every validating webhook to `Ignore` just so "the cluster can always deploy"**: for image signatures, SA restrictions, or host-access policies, doing so opens a dangerous deployment window whenever the checker disconnects.

### 3.2 Mutating and Validating Webhooks Serve Different Purposes

- **Mutating webhooks** modify objects (adding defaults/sidecars/labels). In many scenarios, Kubernetes recommends letting mutating webhooks fail open and using a **validating** layer to check final state, avoiding outages over non-critical mutations. This is architectural guidance—**do not apply it blindly** if the mutation itself is a mandatory security control.
- **Validating webhooks** inspect and allow/deny. For core security constraints, fail-closed is typically chosen alongside high availability and dependency-free design.
- If a mutation supplies a field required for workload safety, a validating policy must ensure the final object **is rejected** whenever that field is missing, including when the mutator times out.

Example: webhook A adds an owner label, and webhook B verifies the mandatory label. When A is down, a workload lacking the label must not be accepted if the label is a mandatory control; B must catch and reject it.

### 3.3 ValidatingAdmissionPolicy (CEL, In-Process)

`ValidatingAdmissionPolicy` evaluates CEL policies inside the control plane without an external HTTP webhook per request. Keep two concepts separate:

1. `spec.failurePolicy: Fail/Ignore`: how **evaluation/policy/parameter errors** are handled.
2. `ValidatingAdmissionPolicyBinding.spec.validationActions`: `Deny` (block violations), `Warn` (return HTTP Warning), `Audit` (annotate in audit events).

For example, a binding with `validationActions: [Warn, Audit]` **does not block** an expression returning false; a binding with `[Deny, Audit]` blocks when validation returns false. Do not combine `Deny` and `Warn` in the same binding, as the API disallows that combination. When evaluation hits an **error** under `failurePolicy: Fail`, binding actions govern the effect; `failurePolicy: Ignore` ignores errors, **not** valid false results.

If the policy references `paramRef`, `parameterNotFoundAction` must be configured properly: `Allow` may treat missing parameters as passing, whereas `Deny` combined with `failurePolicy: Fail` can block. Missing configuration objects should not default to allow if the policy enforces core safety rules.

### 3.4 PSA Exemptions Are Not `failurePolicy`

**Pod Security Admission (PSA)** supports `privileged`, `baseline`, and `restricted` levels and namespace labels `enforce/warn/audit`. Additionally, the API server can be configured with **exemptions** (e.g., by authenticated username, `RuntimeClassName`, or namespace). Requests matching an exemption bypass **enforce, warn, and audit** in PSA alike. This is a stronger system-level exemption than simply seeing a warning.

Notably, most Pods are created by controllers; exempting an **end-user** does not necessarily exempt Pods created by the Deployment controller. Do not assume user-based exemptions automatically apply to workload controllers.

## 4. How Do Exceptions, Exemptions, Skipping Checkers, and Break-Glass Differ?

| Mechanism | Proper Purpose | Risk if Misused |
| --- | --- | --- |
| **Policy exception** | Accept an analyzed violation with explicit scope/TTL | Expands to other digests/namespaces or never gets revoked |
| **Exemption** | Exclude a group of objects from a specific policy for systemic reasons | Reduces audit/enforcement across wide areas, especially PSA static exemptions |
| **Warn/Audit-only** | Observe violations during policy rollout prior to enforcement | Mistaken for blocking while only logging |
| **Ignore on error** | Reduce blast radius when a non-critical checker is unavailable | Loss of protection during outages or induced timeouts |
| **Break-glass** | Emergency recovery with approval/monitoring/TTL and rollback | Operators manually editing cluster-wide policies without evidence |
| **Disable scanner** | Not a legitimate resolution for violations or timeouts | Green CI while artifacts were never verified |
| **Compensating control** | Limit impact while an exception is active | Easily becomes a paper promise without an owner and tests |

### 4.1 How Narrow Should an Exception Boundary Be?

A mature exception can simultaneously bind:

- A single **Rule ID**: e.g., `CVE-HIGH-REVIEW`, not exempting all policies.
- **Artifact immutable digest**: e.g., SHA-256 digest of the scanned image, not arbitrary `latest` tags.
- **Namespace/environment**: `staging` does not automatically open `production`.
- **Workload**: specific Deployment/Job name and ServiceAccount.
- **Time window**: `notBefore` and `expiresAt` in UTC, never "until further notice."
- **Approvers** distinct from the requester, implementer, and risk owner.
- **Compensating controls**: egress allowlist, minimal API permissions, node/namespace isolation, heightened monitoring, restricted data access.
- **Revocation plan**: code fix, image swap, policy update, access revocation, or rollback.

Never collapse these constraints into a single `security-exempt=true` label that workload owners can edit themselves. An easy-to-write overly broad label turns a bounded exception into unlimited exemption power.

### 4.2 Sample Exception Record — Governance Data, NOT a Kubernetes CRD

```yaml
# SAMPLE ticket/GitOps record: do not kubectl apply.
exceptionId: SEC-2026-042
policyId: CVE-HIGH-REVIEW
scope:
  cluster: staging-cluster
  namespace: invoice-staging
  workloadKind: Deployment
  workloadName: invoice-api
  imageDigest: "sha256:<verified-digest>"
reason: "Library has no patch yet; affected function is unused"
riskOwner: "application-security-owner"
requestedBy: "invoice-team"
approvedBy:
  - "security-reviewer"
  - "platform-release-approver"
validFrom: "2026-12-14T00:00:00Z"
expiresAt: "2026-12-18T00:00:00Z"
compensatingControls:
  - "Block egress outside approved destinations"
  - "Reduce ServiceAccount permissions; no cloud admin role attached"
  - "Monitor anomalies by image digest and namespace"
evidence:
  findingId: "CVE-EXAMPLE-ONLY"
  scannerReportDigest: "sha256:<report-digest>"
  ticketUrl: "https://tickets.example.invalid/SEC-2026-042"
rollback: "Roll back to previous digest if compensating controls fail"
```

Illustrative dates and digests must be replaced with real values through the approval workflow. A ticket is a **record**; it does not automatically take effect in Kyverno, Gatekeeper, VAP, or CI. To enforce it, the platform must wire up the right policy controller, protect edit access to records, verify signatures/approvals, and automatically revoke upon expiration.

### 4.3 Deciding Which Risks Can Receive an Exception

| Violation | Recommended Rule | Why |
| --- | --- | --- |
| Image from untrusted registry, wrong signer, or missing required provenance | **Block**, exception only after strict security escalation if an alternative verification mechanism exists | Origin and integrity cannot be established |
| Active secret/credential leaked in image/logs | **Block + rotate/revoke**, not just a ticket | Data may already be exposed and still valid |
| Privileged Pod / `hostPath` / host namespaces | **Block** per PSA/policy; system workloads need scoped, reviewed exemptions | Risk of host escape or privilege escalation |
| High CVE that is unreachable, with proof and compensating controls | Possible **short-term exception** scoped by digest/policy/owner | Risk is assessed and controlled |
| An optional metric missing due to sensor lag | Possible degraded mode with monitoring and recheck | Core security constraints remain intact |
| Scanner/KMS/signature verification unavailable | **HOLD** for critical verification gates | Insufficient evidence for release decisions |

No table replaces your organization's threat model and risk acceptance policy.

## 5. Exception Granting, Control, and Revocation Workflow

### 5.1 Lifecycle

```mermaid
flowchart TD
    A["Exception request ticket"] --> B["Verify policy finding and image digest"]
    B --> C["Risk assessment + compensating controls"]
    C --> D{"Owner and security approved?"}
    D -- "No" --> R["REJECT"]
    D -- "Yes" --> E["Record scope + TTL + audit"]
    E --> F["Conditional release"]
    F --> G["Monitor + rescan + track remediation"]
    G --> H{"Expired or conditions changed?"}
    H -- "Yes" --> I["Revoke exception, re-enforce policy"]
    H -- "No" --> G
    I --> J["Verify no residual exemption + close ticket"]
```

Requesters must not self-approve their own exceptions. For permissions to modify exemptions/webhook configurations and GitOps bypasses, apply separation of duties, Just-in-Time access, approval logging, and audit trails.

### 5.2 Required Evidence Package

1. Artifact digest, source commit, builder/provenance, scanner report, and policy version.
2. Impact analysis across data, host, cloud IAM, and network; why patching or rollback is not yet feasible.
3. Exact exception scope, authorized identities, and verified compensating controls.
4. Approval/acceptance details including approvers, timestamps, effective/expiration dates, and ticket.
5. Admission or CI logs recording `APPROVED_EXCEPTION` and linkage to the digest/ticket.
6. Positive/negative tests: the exempted artifact in scope is allowed; out-of-scope, expired, or uncompensated artifacts are blocked.
7. Revocation evidence: exception object/record expired or removed, policy back to enforcing, workload remediated.

### 5.3 Dangerous Exceptions to Avoid

- Exceptions across all of `kube-system` or all controllers without resource/identity limits.
- Exempting all of `system:serviceaccounts` or broad-privilege CI bot accounts.
- Relying on a label that developers can add themselves to bypass image signers/policies.
- Setting `failurePolicy: Ignore` permanently without compensating checks.
- Auto-renewing without review, vulnerability rechecks, or credential revocation.
- Manually editing `ValidatingWebhookConfiguration`, `ValidatingAdmissionPolicyBinding`, or PSA exemptions in production via ad-hoc commands without change records.

## 6. Designing Controls Across Different Policy Mechanisms

| Mechanism | Exception Scope / Configuration | Key Characteristics to Remember |
| --- | --- | --- |
| Pod Security Admission | Namespace labels `enforce/warn/audit`; static exemptions by username, RuntimeClass, or namespace | Static exemptions skip all three behaviors and need cluster-admin access; they are not auto-expiring tickets |
| ValidatingAdmissionPolicy | `matchConstraints`, `matchResources` in bindings, CEL/parameters, `validationActions` | Scope bindings by namespace/resource; protect labels/parameters and binding edit permissions |
| Validating webhook | `rules`, `namespaceSelector`, `objectSelector`, `matchConditions`, `failurePolicy` | Selectors can create bypasses if labels are user-controlled; timeout/availability is a separate risk |
| Kyverno | `PolicyException` or rule-specific exclusions depending on version/policy type | Check API group/version, exception-enabling flags, allowed namespaces, and RBAC |
| Gatekeeper/OPA | Constraint/match/exclusion and exception mechanism per installed version | Monitor policy templates, constraint edits, exemption config, and audit |
| CI/GitOps | Approval workflows, evidence attestations, artifact allowlists | Do not let developers with gate-edit rights self-approve exceptions |

**Kyverno example:** `PolicyException` in newer versions may not be enabled by default; CRD types, policy reference fields, and compensating behavior depend on version. Read documentation for your installed Kyverno version and manage exceptions in a dedicated RBAC-protected namespace rather than copying an incompatible CRD sample into the cluster.

**For PSA:** users may mistakenly think `pod-security.kubernetes.io/warn=restricted` blocks Pods; in fact, warn does not block. Meanwhile, an exemption configured on the admission plugin can prevent requests from being **warned or audited** by PSA at all; telemetry from other layers is needed to compensate.

## 7. Choosing Fail-Closed vs. Fail-Open by Layer

### 7.1 When Is Fail-Closed Needed?

For controls protecting integrity, identity, and roots of trust, the rule is typically **no promotion or deployment without valid evidence**:

- Mandatory organizational image signature/provenance checks.
- Blocking images from untrusted registries.
- Blocking privileged/`hostPath` Pods or non-compliant workload identities.
- Secret leak detection or core data-exfiltration prevention policies.
- KMS/cryptographic verification failures where trust keys cannot be verified.

Fail-closed at admission can impact new/restarting workloads; invest in HA and recovery paths rather than simply setting `Fail` and neglecting the dependency.

### 7.2 When Is Controlled Fail-Open Acceptable?

Some **mutating webhooks** only attach supplemental metadata or a non-mandatory telemetry tag; they can use `Ignore` if another validating policy verifies critical final state and outage alerts exist. For non-critical observability steps, CI can record a `DEGRADED` state and open a recheck ticket.

Mandatory conditions when choosing fail-open:

1. An explicit inventory of **residual risk while the checker is down**.
2. Independent compensating policies/controls that remain enforced.
3. Alerting and outage SLOs; never silently turn "checker down" into PASS.
4. A way to trace workloads/artifacts deployed during the degraded window for **revalidation**.
5. Clear ownership and a procedure to restore normal operation.

### 7.3 Sample Decision Matrix

| Layer | Failure | Recommended Default Handling | Notes |
| --- | --- | --- | --- |
| CI image signature | Signer/trust verification unavailable | HOLD | Do not use unverified artifacts to resolve outages |
| CI vulnerability DB | DB stale; scan inconclusive | HOLD or temporary policy-governed risk report | Avoid claiming "0 CVEs" |
| Non-critical CI lint | Tool formatting error warning | DEGRADED with ticket/timebox if permitted | Never merge with security gates |
| Tag-adding mutating webhook | Timeout | May Ignore if final state is validated | Requires alerting and missing-tag controls |
| Image-trust validating webhook | Timeout | Fail + HA/recovery | Protects trust-critical environments |
| PSA Restricted | Violating Pod | DENY | Do not resolve by disabling PSA |
| VAP `[Deny]` | Validation false | DENY | `failurePolicy` does not alter valid false results |
| GitOps admission outage | Cannot apply new releases | HOLD + keep existing workloads running | Follow recovery runbook before relaxing policies |

## 8. Separating Decision Authority from Execution Authority

For exceptions, at least four roles should be distinct:

| Role | Responsibilities / Tasks | Should Not Do Alone |
| --- | --- | --- |
| Workload owner | Describe purpose, remediation status, image/workload scope | Modify exception controllers or cluster-wide policies |
| Security/risk owner | Assess CVE, host/identity risk, accept compensating controls | Deploy by bypassing approval/ops |
| Platform/on-call | Configure admission, HA, recovery tests, apply approved exceptions | Accept all risks on behalf of data owners |
| Release manager/CI owner | Protect gates, pin tooling, manage promotion, report evidence | Treat failed scanner exit status as success |
| Audit/compliance | Verify scope, TTL, logs, exception revocation | Silently alter policies |

**Break-glass** is a dedicated emergency flow with JIT/MFA identity, severity-tiered approval, monitoring, and post-review. It is not using a shared `cluster-admin` account to add wildcard selectors, set `failurePolicy: Ignore`, or permanently disable scanners.

## 9. Ensuring Availability of Admission Checkers

A validating webhook with `failurePolicy: Fail` and a single replica is a **single point of failure** for API requests within that policy's scope. Security must therefore go hand in hand with operational reliability:

### 9.1 Causes of Checker Unavailability

| Failure Group | Common Symptoms | Check Before Concluding |
| --- | --- | --- |
| No backend Pod/EndpointSlice | API reports service unreachable or no endpoints | Deployment replicas, readiness, Service selector, and EndpointSlice |
| API server → webhook connection error | Timeout or connection refused | Path from **API server to webhook service**, firewall, CNI, DNS, and network policy |
| Wrong TLS/CA or expired cert | x509 / handshake / hostname mismatch | CA bundle, service DNS SANs, certificate expiry, and rotation |
| Slow webhook processing | Rising p95/p99 latency, hitting `timeoutSeconds` | CPU/memory, dependency latency, request fan-out, queueing |
| Policy engine crash | Pod OOMKilled/CrashLoopBackOff | Resource sizing, liveness/readiness, and checker logs |
| External dependency down | Scanner fails calling external registry/KMS/API | Circuit breaker, trusted cache, bounded retries |
| Admission deadlock | Policy blocks the checker's own Pods when checker is down | Bootstrap, selectors, minimal dependencies, recovery channel |
| API server/etcd outage | All API operations fail, not just webhooks | Managed control plane status, provider incidents |

**Note:** `kubectl exec` from a Pod reaching the Service **does not prove the API server can reach it**; the network path from the API server (especially a managed control plane) to the webhook may differ from Pod workload paths.

### 9.2 Reliability Checklist for Validating Webhooks

- At least two replicas across availability zones where topology and product support it; readiness probes accurately reflect serving capacity.
- `PodDisruptionBudget` and rolling updates with appropriate `maxUnavailable`; prevent node maintenance from taking the checker offline.
- `Service`/EndpointSlices point accurately to ready Pods; certificates/CA bundles have owners and automated rotation.
- `timeoutSeconds` is short enough not to stall admission latency indefinitely, yet not so tight that normal load times out.
- Checker logic runs fast without recursive API server calls or long external dependency chains.
- Critical policies are isolated from non-critical webhooks; narrow `rules` and selectors to limit blast radius.
- Dashboards track errors, failures, admission latency, webhook availability, denied requests, and fail-open rates.
- Recovery playbooks are **rehearsed in staging** with approved intervention paths when the webhook cannot self-start.

### 9.3 Avoid Dependency Loops

A webhook blocking **all Pod CREATEs**—including the policy controller's own Pods—can create a deadlock: backend dies → new backend cannot be created → webhook stays dead. Kubernetes recommends strategies to reduce dependencies, such as using `ValidatingAdmissionPolicy` for simple checks, avoiding webhooks acting on other webhooks, and properly scoping interdependent platform components.

Do not indiscriminately exempt all of `kube-system` or every `security-system` workload without a threat model. Design the **minimal scope needed for bootstrap/recovery**, protect deployment rights for those components, and monitor them with an independent policy. Never allow a team to label its own namespace as "outside policy."

## 10. Webhook and VAP Configuration Examples: What Must Be Reviewed?

### 10.1 Key Webhook Excerpt — NOT an Applicable Manifest

```yaml
# Illustrates key fields of a webhook only.
# Do not apply this excerpt to a cluster.
webhooks:
  - name: verify-image.security.example.com
    admissionReviewVersions: ["v1"]
    sideEffects: None
    matchPolicy: Equivalent
    failurePolicy: Fail
    timeoutSeconds: 3
    rules:
      - operations: ["CREATE"]
        apiGroups: [""]
        apiVersions: ["v1"]
        resources: ["pods"]
        scope: "Namespaced"
    namespaceSelector:
      matchLabels:
        security.example.com/image-policy: "enforced"
    clientConfig:
      service:
        name: image-trust-webhook
        namespace: policy-system
        path: /validate
        port: 443
      caBundle: "<PKI_MANAGED_CA_BUNDLE>"
```

A real `ValidatingWebhookConfiguration` needs full `apiVersion`, `kind`, `metadata`, a valid CA bundle, matching service DNS certificates, backing Service/Endpoints, and complete RBAC/networking. **Never copy an incomplete manifest or placeholder CA into a cluster.**

Audit checklist:

1. Does `failurePolicy` match the risk level? Are HA and recovery paths in place for `Fail`?
2. Is `timeoutSeconds` reasonable, with metrics proving no timeouts under peak load?
3. Does `namespaceSelector` cover production namespaces? Who is allowed to change the `security.example.com/image-policy` label?
4. If `objectSelector` is used: can users create Pods/labels to evade matching?
5. Do `rules` cover `UPDATE` or needed controller paths? Are controller-created Pod `CREATE`s enforced?
6. Does `clientConfig` target the right service/URL, and are certificates rotated?
7. Does `sideEffects` support safe dry-run (`None`/`NoneOnDryRun`)?
8. Does the admission controller have a dependency loop with its own Pods or helper controllers?

### 10.2 Example VAP Scoped to Opt-In Namespaces

**Example for platform admins to read/review; do not deploy in this lab.** The rule requires Pods to carry an owner label; it creates no automatic exception approval mechanism. When active, a Pod missing the owner label must be rejected in protected namespaces:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-pod-owner-label
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: "has(object.metadata.labels) && 'security.example.com/owner' in object.metadata.labels"
      message: "Pod must carry security.example.com/owner label"
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: owner-label-binding
spec:
  policyName: require-pod-owner-label
  validationActions: [Deny, Audit]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/policy-scope: "enabled"
```

**Scope warning:** the binding applies only when the namespace matches the label; if workload owners can delete or edit namespace labels, they can create coverage gaps. Protect `update namespaces` permissions and edit rights on `ValidatingAdmissionPolicy(Binding)`. For production, extend policies to controller templates if you want invalid Deployment/Job specs caught upon controller updates while keeping Pod `CREATE` admission as the final enforcement layer.

To test VAP for real, platform admins must approve resource names, Kubernetes version, API feature support, rollback plans, and positive/negative staging results. Do not grant regular developers permission to install or disable cluster-scoped policies.

## 11. CI/CD Integration: Checker Errors Must Never Turn Pipelines Green

### 11.1 GitHub Actions Pattern with a Status-Checking Gate Step

The following example **illustrates CI structure**, assuming the repository has a tested `ci/verify-release.sh` script that **returns exit code 0 only when evidence is complete and policies pass**. Without that script, the workflow will not run; production pipelines must pin third-party actions by commit SHA and use scoped dedicated credentials.

```yaml
name: Release security gate
on:
  workflow_dispatch:
jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout approved source
        uses: actions/checkout@v4 # Production: pin full commit SHA
      - name: Run trusted supply-chain checks
        id: scanner
        continue-on-error: true
        run: |
          set -euo pipefail
          ./ci/verify-release.sh "${IMAGE_DIGEST:?}"  # verify signature/SBOM/CVE
        env:
          IMAGE_DIGEST: ${{ vars.IMAGE_DIGEST }}
      - name: Enforce gate even when scanner fails
        if: always()
        env:
          SCAN_OUTCOME: ${{ steps.scanner.outcome }}
        run: |
          set -euo pipefail
          if [ "$SCAN_OUTCOME" != success ]; then
            echo "HOLD: scanner failed, denied or did not run" >&2
            exit 1
          fi
          echo "PASS: validated evidence available"
```

In GitHub Actions, `continue-on-error: true` can cause a step's `conclusion` to be `success` even when the command failed. Therefore, the gate step must inspect **`steps.scanner.outcome`**, which reflects the status prior to applying `continue-on-error`, instead of trusting a "green" pipeline. Ensure promotion/deploy jobs **depend** on the gate job succeeding; never push production images before the gate completes.

This is a pattern to prevent error masking, **not a complete production verifier**. The verification script must distinguish:

- check succeeded and policy passed;
- check succeeded but policy violated;
- tool unavailable/timeout/API error;
- missing or digest-mismatched evidence;
- approved, in-scope, unexpired exception.

Release publishers should not hold single-account control over editing the gate script, policy bundle, trust roots, image signer, and exception approvals.

### 11.2 Preventing TOCTOU and Exception Replay

TOCTOU (*time-of-check to time-of-use*) happens when an image is scanned at digest A, yet the Deployment uses digest B (for instance, a tag was overwritten). Likewise, an exception for image A must not apply to B even if both share the same tag.

The pipeline should:

1. Produce an immutable image digest and bind SBOM/attestations to the subject digest.
2. Scan and evaluate policies against that exact digest.
3. Store signed or audited approvals/exceptions bound to digest, namespace, and workload.
4. Promote that exact verified digest through the registry.
5. Verify at admission that the deployed image genuinely resolves to the verified digest/trust root.
6. Reconcile workloads via GitOps; detect out-of-band changes or expired exceptions.

If signing or registry services are unavailable, never fall back to deploying the `latest` tag or skipping signature verification.

## 12. When Checkers Are Unavailable: Operational Runbook

### 12.1 Detection and Classification

Capture **scope** (CI scan, registry, admission webhook, VAP, policy engine, or managed API server), blast radius (single namespace or cluster-wide), start time, request IDs, error rate, and error type:

- `POLICY_DENY`: request rejected with a clear policy reason.
- `CHECK_ERROR`: timeout, TLS, DNS, connection error, HTTP 5xx, or parse error.
- `RBAC_DENY`: caller lacks permissions; not a checker outage.
- `DRY_RUN_UNSUPPORTED`: a webhook declares side effects incompatible with dry-run.
- `API_UNAVAILABLE`: Kubernetes API unreachable, distinct from a webhook outage.

**Never record a failed `kubectl apply` as "fail-closed webhook working"** if the error actually came from RBAC, another admission plugin, or networking.

### 12.2 Seven-Step Response Process

1. **Preserve necessary protections:** halt new promotions/deploys for critical supply-chain gates; do not delete or scale down production workloads just to "test."
2. **Assess blast radius:** which namespaces, resource kinds, and operations match the webhook/policy? Are existing workloads still serving or impacted by restarts/reconciliation?
3. **Diagnose root cause:** controller Pod health, Service/EndpointSlice, TLS CA, API server → webhook networking, CPU/latency, provider incidents.
4. **Prioritize restoring the checker service:** renew certificates, scale/restart per runbook, resolve dependency loops via approved procedures, restore registry/dependencies.
5. **If recovery is blocked:** incident commander + security owner evaluate options, compensating controls, TTL, scope, and break-glass channels. **Do not flip `failurePolicy` to `Ignore` cluster-wide on your own.**
6. **Restore admission and validate:** run positive/negative tests, measure latency, verify policy coverage, check labels/exemptions/role permissions, and test CI gates.
7. **Revalidate and revoke:** inventory all artifacts/workloads created during the degraded window; rescan, remediate violations, revoke exceptions, conduct postmortem, and update SLOs/runbooks.

### 12.3 Recovery Options Without Creating Lasting Bypasses

When restoring a checker that is blocking its own Deployment, prefer **pre-designed recovery channels**, such as trusted controller manifests in a controlled bootstrap area or a tightly scoped, security-reviewed exclusion policy. Only if standard recovery plans fail should an approved, monitored, rollback-defined exception/break-glass flow be executed.

Record exception changes in GitOps/tickets, prevent unauthorized scope expansion, notify owners, and verify **actual return to enforcing mode** after the incident. Never rely on "fixed it by hand, everything runs now" to conclude the system is secure.

### 12.4 What Not to Do Under Outage Pressure

- Do not delete entire `ValidatingWebhookConfiguration` objects or switch all webhooks to `Ignore`.
- Do not grant permanent `cluster-admin` to CI bots to self-remediate.
- Do not downgrade a namespace policy from `restricted` to `privileged` just to let one Deployment spawn Pods.
- Do not allow unverified images by skipping checkers without a risk owner and evidence.
- Do not delete audit logs, tickets, policy exception records, or forensic evidence just to finish a deployment.
- Do not run chaos tests by scaling production webhooks to 0 or breaking CA bundles in a shared cluster.

## 13. Auditing Admission State with Read-Only Commands

The commands below are **read-only** and should only be run in clusters where you are authorized. Do not retrieve Secret values, raw kubeconfigs, or certificate private keys:

```bash
kubectl config current-context
kubectl auth can-i list validatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i list mutatingwebhookconfigurations.admissionregistration.k8s.io
kubectl auth can-i list validatingadmissionpolicies.admissionregistration.k8s.io

kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
```

If permissions are lacking or the API does not support a resource type, **record `UNKNOWN/INCONCLUSIVE`**; do not claim all policies are disabled or absent.

### 13.1 Inventorying Webhook Settings with jq (When Permitted and jq Is Available)

```bash
# Do not dump Secrets; inspect webhook configuration fields only.
kubectl get validatingwebhookconfigurations -o json |
  jq -r '
    .items[]? |
    .metadata.name as $config |
    .webhooks[]? |
    [
      $config,
      .name,
      (.failurePolicy // "Fail"),
      (.timeoutSeconds // 10 | tostring),
      (.clientConfig.service.namespace // "-"),
      (.clientConfig.service.name // "external-URL-or-unspecified")
    ] | @tsv
  '
```

`failurePolicy: Ignore` is a signal to review **based on the webhook's role**, not an automatic finding of a vulnerability: a mutating webhook may be safely designed as `Ignore` paired with final validation; a trust-critical validating webhook needs compensating controls reviewed.

### 13.2 Cross-Checking Namespaces and Controller Health

```bash
# Namespace metadata shows enforce/warn/audit intent applied via labels.
kubectl get namespaces --show-labels

# Observe only the policy controller namespace published by your organization.
# Replace <policy-namespace> with a real namespace you have read access to.
kubectl get deployments -n <policy-namespace>
kubectl get pods -n <policy-namespace> -o wide
kubectl get services,endpointslices -n <policy-namespace>
```

Absence of a namespace PSA label does not prove default PSA is disabled, as the cluster may configure default policies in the admission controller config. Static PSA exemptions and certain webhook exclusions may only be visible to cluster admins; when full visibility is unavailable, request audit evidence from the platform team.

### 13.3 Sample Evidence Log

| Field | Non-Sensitive Example |
| --- | --- |
| Context / cluster | staging-cluster |
| Policy engine | validating admission + PSA |
| Webhook name | verify-image.security.example.com |
| Failure policy | Fail |
| Timeout | 3 s |
| Availability | 2/2 ready (observed at check time) |
| Target scope | namespaces with policy label |
| Exception count | 1, expires 2026-12-18 UTC |
| Positive/negative tests | PASS/PASS or INCONCLUSIVE with reason |
| Owner / evidence location | platform-security / approved report store |

Do not mark availability as `PASS` solely because two Pods are running; inspect webhook error metrics, response latencies, and actual API tests.

## 14. Lab A — Positive/Negative Pod Security Admission Verification Without Creating Real Pods

**Objective:** distinguish valid requests, policy violations, and ambiguous admission errors using `server-side dry-run`. This exercise **creates no running Pods**, requires no PSA exemptions, and does not impair webhook availability.

### 14.1 Prerequisites and Safe Scope

- A **test** cluster with Kubernetes Pod Security Admission, permission to create your own namespace, and `kubectl` in a Bash shell.
- The `busybox:1.36.1` image is only referenced in Pod manifests; dry-run does not pull images.
- Do not use production tokens, registry credentials, Secrets, or PVCs.
- If the cluster has custom webhooks incompatible with server-side dry-run, record **INCONCLUSIVE**; do not disable webhooks for the lab.

Check context and create a new namespace:

```bash
set -euo pipefail
kubectl config current-context

NS="deployment-exception-lab"
if kubectl get namespace "$NS" >/dev/null 2>&1; then
  printf '%s\n' "STOP: namespace $NS already exists; no overwrite" >&2
  exit 1
fi

kubectl create namespace "$NS"
kubectl label namespace "$NS" \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite
kubectl get namespace "$NS" --show-labels
```

**Use this name only if you just created it successfully and know it belongs to the lab.** If the cluster forbids creating namespaces, request a dedicated one from the platform team; do not test directly in shared namespaces.

### 14.2 Positive Test: Pod Accepted by PSA Itself

In your **learner lab directory**, create `safe-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-safe-demo
  labels:
    app: admission-safe-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

```bash
kubectl create --dry-run=server \
  -n "$NS" -f safe-pod.yaml -o yaml
```

**Expected:** the API server accepts the dry-run and returns the projected object. No real Pod is created, and this does not yet prove scheduling, image pull, or runtime success. If rejected by an image allowlist policy, another webhook, missing RBAC, or dry-run-incompatible side effects, record that specific cause; do **not** conclude PSA is broken.

### 14.3 Negative Test: Pod Declaring `hostPID: true`

Create `bad-hostpid.yaml`, differing only by enabling host PID and adding a fake exception ticket annotation with no exemption authority:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: admission-hostpid-denied
  annotations:
    security.example.com/exception-ticket: "DEMO-NOT-APPROVED"
spec:
  hostPID: true
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

```bash
if kubectl create --dry-run=server \
     -n "$NS" -f bad-hostpid.yaml \
     > psa-result.txt 2>&1; then
  printf '%s\n' 'FAIL: hostPID Pod accepted in restricted namespace' >&2
  exit 1
elif grep -q 'violates PodSecurity' psa-result.txt &&
     grep -Eq 'host namespaces|hostPID' psa-result.txt; then
  printf '%s\n' 'PASS: PodSecurity denied hostPID'
else
  printf '%s\n' 'INCONCLUSIVE: failure not proven to be PodSecurity' >&2
  cat psa-result.txt >&2
  exit 1
fi
```

**Takeaway:** an annotation containing the word "exception" **does not** by itself grant PSA bypass rights. If the rejection comes from another webhook, YAML error, RBAC, or timeout, the test case does not prove PSA behavior; mark it `INCONCLUSIVE`, not PASS.

### 14.4 Cleaning Up Lab Scope

```bash
# Only if you created the namespace and no one else's resources remain:
kubectl delete namespace deployment-exception-lab
```

If using an organization-assigned shared namespace, clean up per platform team procedures and **do not delete the namespace**. Never run `kubectl delete namespaces --all`, and do not modify PSA default policies or static exemptions in the lab.

### 14.5 Expectations Matrix

| Case | Test Input | Expected | Must **Not** Be Inferred |
| --- | --- | --- | --- |
| Positive | Non-root/Restricted Pod | ALLOW dry-run | Image was scanned or Pod definitely runs |
| Negative | Pod `hostPID: true` | DENY with PodSecurity message | Image signer webhook is working |
| Fake ticket metadata | Annotation `DEMO-NOT-APPROVED` | **Still DENY** | Annotations are a valid exemption mechanism |
| API/RBAC/webhook error | No valid admission verdict received | INCONCLUSIVE | Presence/absence of vulnerabilities |

## 15. Lab B — Simulating Fail-Closed in CI Without Touching a Cluster

This lab uses only **Bash on a test workstation**—no network, registry, or Kubernetes needed. It creates a local script in a learner-owned directory and simulates checker states. No real exceptions are created and no real policies are bypassed.

### 15.1 State Decision Script

Create a new local lab directory and save `gate-sim.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

state="${1:?usage: gate-sim.sh STATE}"

case "$state" in
  PASS)
    printf '%s\n' 'ALLOW: verified policy evidence'
    exit 0
    ;;
  POLICY_DENY)
    printf '%s\n' 'DENY: policy violation'
    exit 42
    ;;
  CHECK_ERROR|TIMEOUT|MISSING_EVIDENCE|UNKNOWN)
    printf '%s\n' 'HOLD: checker did not provide trustworthy verdict'
    exit 75
    ;;
  APPROVED_EXCEPTION)
    # A status string is not an approval. Must verify ticket, scope, TTL,
    # digest, signer, and compensating controls via a trusted exception service.
    printf '%s\n' 'HOLD: exception record has not been verified'
    exit 75
    ;;
  *)
    printf 'ERROR: invalid checker state: %s\n' "$state" >&2
    exit 64
    ;;
esac
```

**Note:** this script is a **decision gate simulation**, not a scanner, and does not verify real signatures. In production pipelines, states must originate from trusted tools/verifiers with evidence bound to the exact artifact digest; never accept a `PASS` parameter supplied directly by a deployer.

### 15.2 Testing Both Allowed and Blocked Branches

In the same directory:

```bash
set -euo pipefail

for test_case in \
  "PASS:0" \
  "POLICY_DENY:42" \
  "CHECK_ERROR:75" \
  "TIMEOUT:75" \
  "MISSING_EVIDENCE:75" \
  "UNKNOWN:75" \
  "APPROVED_EXCEPTION:75"; do
  state="${test_case%:*}"
  expected="${test_case#*:}"

  if bash gate-sim.sh "$state"; then
    actual=0
  else
    actual=$?
  fi

  if [ "$actual" -ne "$expected" ]; then
    printf 'FAIL: %s returned %s instead of %s\n' \
      "$state" "$actual" "$expected" >&2
    exit 1
  fi
  printf 'PASS: %-20s expected-exit=%s\n' "$state" "$expected"
done
```

**Expected result:** only `PASS` exits with code 0. Violations return 42, while checker unavailability/missing evidence or an **unverified** `"APPROVED_EXCEPTION"` string returns 75. This avoids a very common design flaw: treating a technical scanner failure as a policy pass.

### 15.3 What Must Be Added to Support Real Exceptions?

Before allowing `APPROVED_EXCEPTION` to exit 0, a trusted verification step must check:

- The ticket exists in the approval system with proper signatures/audit history.
- `policyId`, `imageDigest`, cluster, namespace, workload, and environment **match exactly**.
- `now_utc < expiresAt` and `now_utc >= validFrom`; never trust timestamps provided solely by the deployer.
- Approvers have risk-acceptance authority and are distinct from the requester; deploy accounts cannot modify approval records.
- Compensating controls are applied and verified (for example, `NetworkPolicy` actually enforcing).
- Outcomes are logged with an audit correlation ID; revalidation triggers when the ticket expires or scope changes.

**Do not modify the sample script to make `APPROVED_EXCEPTION` exit 0 unconditionally**: doing so turns a status name into a self-exemption tool. This lesson teaches how to design the verification layer rather than encouraging bypasses.

## 16. Lab C — Tabletop Exercise for Checker Unavailability

Do not scale webhooks to 0, delete Services, break CAs, or disrupt API server networking in production. This exercise uses **scenario tables**, mock logs, and checklists; it can be run during a review session across platform, app, security, and on-call teams.

### 16.1 Simulated Scenario

At 10:15 UTC, CI observes timeouts calling the signer verification API, while the cluster also reports `failed calling webhook` on Pod creation in the `payments` namespace. A critical application wants to roll out an emergency patch.

| Question | Valid Investigation | Must Not Be Assumed |
| --- | --- | --- |
| Which checker failed? | CI signer and validating webhook are separate components; inspect each independently | "One shared error so disable both" |
| Is the image trustworthy? | Check digest, previously verified signature, expiration/trust root | "The tag is still in the registry so the image is safe" |
| Did the webhook return `allowed: false` or time out? | Cross-check error messages, API audit logs, webhook metrics | "Any kubectl error means the policy denied properly" |
| What is the current impact? | Map rules/`namespaceSelector`, ReplicaSet events, Service health | "The whole cluster is dead" if only one type of Pod CREATE is blocked |
| Is break-glass recovery needed? | Review outage severity, SLA, rollback, recovery path, owner | "Switch Fail to Ignore immediately" |
| Is there a valid exception? | Ticket, digest, scope, approvers, TTL, controls | "I messaged in chat so it's exempted" |
| When services recover? | Recheck artifacts/deployments from the degraded window, revoke exceptions | "Webhook is Ready so close the incident" |

### 16.2 Decisions That Must Be Recorded

1. **Severity** and impact by cluster/namespace/API operation.
2. **Why HOLD or degraded was chosen** per layer; what risk is lost if controls are relaxed.
3. **Owner** restoring the signer and owner restoring the webhook, plus provider escalation path if a managed control plane is involved.
4. **Emergency release conditions**: only artifacts/digests verified via an approved independent channel, with no out-of-scope tokens/Secrets.
5. **Exception rollback deadline** and person accountable for restoring `failurePolicy`/selectors/policies.
6. **Incident closure evidence**: positive/negative tests, audit logs, metrics, and list of revalidated workloads.

### 16.3 Example Role Assignment During an Incident

| Role | Action |
| --- | --- |
| Incident commander | Prioritize recovery, coordinate teams, maintain timeline |
| Platform on-call | Inspect admission service/TLS/EndpointSlice and remediate via runbook |
| Security approver | Evaluate exceptions, minimal scope, and compensating controls |
| Release owner | Halt/pause pipelines on missing evidence, confirm patch digest |
| SOC | Monitor egress, privileged workloads, signer/registry, and policy mutations |
| Audit/compliance | Verify records, TTLs, revalidation results, and postmortem |

## 17. Regression Testing After an Outage or Exception Change

Test **at least** the following cases:

| Test ID | Input / Condition | Expected Result |
| --- | --- | --- |
| `POL-ALLOW` | Workload with compliant image, SA, Pod spec | ALLOW |
| `POL-DENY` | Non-compliant workload (e.g., `hostPID`, unsigned image) | DENY with the right policy reason |
| `EX-SCOPED` | Approved violation, matching digest/namespace/TTL | Conditional allow + audit |
| `EX-MISMATCH` | Same ticket, different digest or environment | DENY |
| `EX-EXPIRED` | Expired exception | DENY; controller no longer applies exception |
| `EX-OWNER` | Standard deployer tries to edit exception/namespace bypass label | RBAC/admission DENY |
| `CHECK-DOWN` | Scanner unavailable (simulated only in lab/staging) | HOLD per policy or controlled degraded mode; alert |
| `CHECK-RECOVER` | Checker operational again | Policy denial takes effect again; revalidation backlog processed |
| `WEBHOOK-TIMEOUT` | Timeout in **planned staging** | Matches approved `failurePolicy` without losing recovery path |
| `GITOPS-DRIFT` | Policy modified outside GitOps | Drift/audit detected and restored per procedure |

Record **error codes, timestamps, identity, image digest, policy version, namespace, correlation ID, and post-recovery state snapshots**. Never copy secret values, tokens, or private keys into test reports.

Where fault-injecting a webhook is impossible due to availability impact, test in an equivalent staging cluster and verify design via policy review; document coverage limits rather than claiming production outage testing was performed.

## 18. Required Metrics and Alerts

| Signal | Monitoring Suggestion | Purpose |
| --- | --- | --- |
| Admission webhook call errors | Error rate by webhook and API operation | Detect checker outages |
| Admission duration p95/p99 | Compare against `timeoutSeconds` and API SLOs | Detect timeout risk |
| Deny rate by policy | Real violations vs. checker errors | Distinguish attacks/misconfigurations from downtime |
| Fail-open request count | Requests bypassing a failed webhook (if telemetry exists) | Measure reduced-protection window |
| Certificate expiry | Time remaining until expiration | Proactively rotate CA/certs |
| Webhook replicas/ready endpoints | Whether HA capacity is met | Detect availability gaps |
| CI scan outcome/error | Separate PASS, policy deny, scanner error, unknown | Catch pipelines masking errors |
| Evidence age | CVE DB/SBOM/provenance recency | Avoid verdicts on stale data |
| Active/expired exceptions | Count by policy, namespace, owner | Revoke and reduce exception debt |
| Policy/config mutations | Who modified webhooks/VAP/PSA labels/exception CRDs | Detect out-of-process bypasses |

Metric names and export mechanisms vary by Kubernetes version, provider, and policy engine; choose metrics actually emitted by your system. Never treat "missing metric" as a valid zero value.

### Principle-Based Alert Threshold Recommendations

- Critical checker produces no verdicts within a short window: page on-call and **hold promotion**.
- Webhook timeouts rising continuously: investigate latency/availability before hitting API outage thresholds.
- Production namespace changed from `enforce` to `warn/audit`: high-priority security alert.
- Exception nearing expiration or expired while still active: block new releases and file a remediation task.
- Image mismatching attestation digest or stale policy bundle detected: supply-chain alert.

Do not apply a single rigid percentage across all workloads; base SLOs on admission request volume, policy criticality, and disruption tolerance.


## 19. Operational Scenarios and Decision Making

| Scenario | What Not to Do | Evidence-Backed Handling |
| --- | --- | --- |
| Unpatched high CVE, scanner completed normally | Disable all CVE gates or exempt by `latest` tag | Assess reachability, approve by digest/CVE/namespace/TTL, and rescan |
| Scanner unavailable | Treat result as "0 CVEs" | HOLD; restore scanner and re-run with evidence |
| Webhook `x509` TLS error | Set the whole cluster to `failurePolicy: Ignore` | Restore CA/SANs and Service, then run positive/negative admission tests |
| System Pod needs host networking | Exempt PSA for the entire app namespace | Isolate platform workloads, apply ultra-narrow exemption and compensating controls |
| Exception expired while workload still runs | Renew indefinitely | Revoke, fix image/manifest, reconcile, and revalidate |

## 20. Release and Exception-Handling Checklist

- [ ] Separate `PASS`, `POLICY_DENY`, `CHECK_ERROR`, `UNKNOWN`, and `APPROVED_EXCEPTION`; never use error results as pass evidence.
- [ ] Every rule/policy has a clear owner, risk level, and enforcement mode.
- [ ] Exceptions include ticket, cluster/namespace/workload, immutable image digest, UTC TTL, independent approvers, and compensating controls.
- [ ] No indefinite wildcard exemptions or developer-editable bypass labels exist.
- [ ] Webhook `failurePolicy` is distinguished from `allowed: false`, and from VAP `validationActions`.
- [ ] PSA static exemptions, namespace selectors, policy bindings, and policy edit permissions are audited.
- [ ] Core validating webhooks have HA, sensible timeouts, cert rotation, metrics, and recovery paths.
- [ ] CI scanner errors do not turn pipelines green; promotion depends on gate success.
- [ ] Positive/negative tests confirm exact causes; RBAC/network/side-effect errors are logged as `INCONCLUSIVE`.
- [ ] Break-glass JIT has approvers, minimal scope, audit logging, expiration, and rollback.
- [ ] Post-outage: revalidate artifacts/workloads from the degraded window, revoke exceptions, and confirm enforcement recovered.
- [ ] Audit evidence contains no Secrets, tokens, private keys, or unnecessary customer data.

## 21. Self-Check Questions

1. How does `POLICY_DENY` differ from `CHECK_ERROR` in a CI release gate?
2. Does `failurePolicy: Ignore` override a valid `AdmissionReview` with `allowed: false`?
3. How do webhook timeouts affect API availability and latency?
4. How do VAP binding `validationActions` (`Deny/Warn/Audit`) differ from `failurePolicy`?
5. Why is a PSA static exemption riskier than a digest-scoped CVE exception?
6. What are the risks of granting an exception by the `latest` tag?
7. If the scanner loses connectivity, does an old CVE exception prove a new image is safe?
8. Why might the API server fail to reach a webhook even when another Pod can reach the Service?
9. With GitHub Actions `continue-on-error`, should a gate check `outcome` or `conclusion`?
10. What evidence proves a policy has returned to enforcing, beyond just the webhook Pod being Ready?
11. Who revokes expired exceptions and revalidates artifacts after an outage?

## References

- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): `failurePolicy`, `timeoutSeconds`, and webhook errors.
- [Kubernetes — Admission Webhook Good Practices](https://kubernetes.io/docs/concepts/cluster-administration/admission-webhooks-good-practices/): HA, avoiding dependency loops, fail-open with final validation.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL, `Deny/Warn/Audit`, and policy parameters.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce/warn/audit` and static exemptions.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted.
- [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit evidence.
- [Kyverno — Policy Exceptions](https://kyverno.io/docs/guides/exceptions/): scope and compensating controls.
- [GitHub Actions — Contexts reference](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts): `steps.outcome` and `steps.conclusion`.

**Key Takeaway:** An exception is a **scoped, time-bound, approved** risk decision—not a way to turn checker errors into PASS. `failurePolicy: Ignore` handles only webhook invocation errors and never reverses `allowed: false`. Deployment gates require HA, recovery paths, ALLOW/DENY/ERROR testing, and post-outage revalidation; never induce failures or disable production webhooks for practice exercises.
