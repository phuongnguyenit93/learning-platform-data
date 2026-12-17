# Blocking Non-Compliant Images and Configurations with Admission Policy

> **Chapter:** Integrated Exercises  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Scope:** Integrate security from image build and distribution to Kubernetes admission. Learners build a verifiable decision chain: images must come from an approved registry and be referenced by digest; signatures/provenance must be verified by an appropriate trust root; Pods must follow hardening policy; admission rejects violating requests before workloads are created; allow/deny results, exceptions, and gaps are recorded.

## Learning Objectives

After this lesson, learners can:

1. Explain where admission sits in the Kubernetes API request lifecycle and distinguish authentication/authorization, mutating admission, and validating admission.
2. Distinguish image reference/digest checks, signature/provenance/SBOM checks, and Pod configuration checks; never confuse one condition with the others.
3. Choose appropriate policy mechanisms: Pod Security Admission, ValidatingAdmissionPolicy/CEL, Kyverno, Gatekeeper/OPA, or dedicated admission webhooks.
4. Author policies to block images outside the registry allowlist, mutable tags, malformed digests, privileged Pods, privilege escalation, missing seccomp/capability hardening, `hostPath`, and host namespaces.
5. Create positive/negative tests proving the policy allows compliant workloads and rejects violating workloads for the exact expected reason.
6. Integrate image signature checks using a verifier/admission engine supporting cryptographic verification; understand why CEL validation alone cannot verify OCI signatures.
7. Design fail-open/fail-closed behavior, audit/warn/enforce policy rollout, namespace scope governance, exceptions, and admission availability.
8. Collect sufficient evidence to answer which images are allowed, which signers are trusted, which policy version applies, which requests were blocked, and who owns remediation.

**Safety conditions:** Cluster labs use only a fresh `kind` cluster created and owned by the learner; mutating commands run only against the verified lab context. `.invalid` image registries in examples are documentation-only domains, cannot be pulled, and are used solely to test admission via server-side dry-run. Never create privileged Pods, mount `hostPath`/sockets, use production credentials, apply policies to production clusters, or grant `cluster-admin` to workloads. If a dry-run command is rejected due to RBAC/API/network rather than the exact policy message, record `FAIL`/`UNKNOWN` and never declare policy `PASS`.

## 1. Where Does Admission Policy Sit in the DevSecOps Chain?

Admission is a stage of Kubernetes API request processing that runs **after authentication and authorization**, before an object is persisted in API storage. It is a critical checkpoint to block non-compliant configurations/images before controllers create workloads.

### 1.1. Simplified Request Lifecycle

~~~mermaid
flowchart TD
  U["kubectl / GitOps / controller / user"] --> A["API authentication"]
  A --> Z["Authorization: RBAC / authorizer"]
  Z --> M["Mutating admission<br/>defaults, inject approved fields"]
  M --> V["Validating admission<br/>PSA, VAP, Kyverno, Gatekeeper, webhooks"]
  V -->|Allowed| S["API storage"]
  V -->|Denied| D["Request rejected<br/>status + audit evidence"]
  S --> C["Controllers / scheduler / kubelet"]
  C --> R["Container runtime pulls image and starts workload"]
  R --> O["Runtime monitoring / FIM / audit"]
~~~

**Authentication** answers who the principal is; **authorization** answers whether the principal is allowed to submit that request; **admission** evaluates whether the object/request complies with policy. A user with RBAC `create pods` can still be rejected by admission for a privileged PodSpec. Conversely, a sound admission policy cannot save a request that bypassed authorization if the policy does not check the relevant privilege fields.

### 1.2. Mutating and Validating Admission

- **Mutating admission:** Can inject sidecars, labels, defaults, or organization-approved fields. Mutators must be protected, versioned, and audited; a compromised mutator can weaken configuration prior to validation.
- **Validating admission:** Checks the final post-mutation object and accepts or rejects it. Security properties should be verified on the mutated object.
- **Reinvocation/order:** Multiple admission plugins/webhooks have varying execution orders and reinvocation capabilities. Do not design two policies that depend on accidental ordering; test against the real cluster version.
- **Dry-run:** Server-side dry-run traverses admission and validation without persisting the object. Webhooks must declare proper dry-run support; unsafe side effects must not execute.

### 1.3. Admission Is Not a Runtime Monitor

Admission typically evaluates API object create/modify requests. It does not directly observe:

- A process writing files to the writable layer or a PVC after the container starts;
- A Node/kernel/CRI modified outside the Kubernetes API;
- An external cloud IAM policy modified without a corresponding cluster request;
- Actual network traffic when the CNI does not enforce NetworkPolicy;
- A stolen signing key or malicious code inside an image if policy checks only registry/digest.

Therefore, admission must pair with CI verification, registry controls, Kubernetes API audit, runtime monitoring, host/Node inventory, and incident response.

## 2. Threat Model: What Policy Must Block

| Threat | Example Request | Appropriate Blocking Condition | Required Evidence |
| --- | --- | --- | --- |
| Mutable image tag | `app:latest`, `app:prod` | Require digest or registry immutability policy | Request image string, release catalog |
| Unlisted registry | `attacker.invalid/evil:1` | Registry/repository allowlist | Namespace/workload owner, registry identity |
| Invalid or missing digest | `team/app@sha256:abc` | Enforce exact format/algorithm/length | Admission deny reason |
| Unsigned image | Valid digest but no signature | Signature verifier + trusted signer/issuer policy | Verify report, signer identity |
| Non-compliant provenance | Signed image from unapproved builder/source | Attestation/provenance verification | Builder identity, source commit/materials |
| Privileged Pod | `securityContext.privileged: true` | PSA Restricted or validating policy | Policy version, request audit |
| Privilege escalation | `allowPrivilegeEscalation: true` | Pod/container security policy | Denied field path |
| Overbroad Linux capabilities | Missing drop ALL, unapproved capability added | SecurityContext validation | Allowed capabilities |
| Host escape surface | `hostPath`, `hostPID`, `hostNetwork`, runtime socket | Admission deny or narrow exception | Mount path, namespace flags, owner |
| Excess workload token | ServiceAccount token automounted when unneeded | Require explicit `automountServiceAccountToken: false` | SA/RBAC review |
| Policy bypass | Namespace lacks selector label or mutator disabled | Namespace governance, protected RBAC, policy health | Namespace audit, admission config |

### 2.1. Three Separate Questions for Images

1. **Is the image reference valid per policy?** E.g., registry/repository allowlist, tag vs. digest.
2. **Which bytes are identified?** An OCI digest identifies manifest/index content; for multi-platform images, understand index digests versus platform-specific manifests.
3. **Who produced and released those bytes?** Signature, signer identity, issuer, build provenance/attestation, and trust roots.

A regex checking only `@sha256:` does not prove that digest belongs to an approved release. A digest can accurately identify a malicious image. A present signature is likewise insufficient if the signer/issuer is untrusted or the builder was compromised.

### 2.2. Three Separate Questions for Configuration

- Does the Pod enforce non-root, seccomp, dropped capabilities, no privilege escalation, and an appropriate root filesystem?
- Does the Pod open host namespaces/`hostPath`, mount runtime sockets, use overly privileged ServiceAccounts/IAM, or bypass network/data boundaries?
- Do fields mutated/defaulted after request submission still comply with policy?

A Pod with a good image can still be dangerous if configuration exposes host privileges; a Restricted Pod can still run an unverified image if image policy is not deployed.

## 3. Choosing Admission Tools for the Right Scope

| Mechanism | Appropriate Controls | Limitations / Things to Know |
| --- | --- | --- |
| Pod Security Admission (PSA) | PSS Privileged/Baseline/Restricted for Pod security fields | Does not verify image signatures, provenance, SBOM, or general RBAC/IAM/network policies |
| ValidatingAdmissionPolicy (VAP) + CEL | Native object/request validation; registry prefix, digest format, Pod fields, labels | Does not call registries or verify cryptographic signatures/attestations; requires cluster API/version support |
| Kyverno | Declarative policies, validation/mutation/generation, and `verifyImages` per features/version | Depends on controller/webhook, version, key/trust configuration, and failure behavior |
| OPA Gatekeeper | ConstraintTemplate/Constraint and Rego policies | Does not verify OCI signatures natively without integration; requires managing CRDs/controller/webhook |
| Custom admission webhook | Internal/third-party verifier integration logic | Must operate webhook TLS, HA, timeouts, `failurePolicy`, caching, supply chain, and webhook security |

**Design recommendation:** Use PSA for PSS Pod controls; VAP/CEL for straightforward native field validations; a verifier such as Kyverno `verifyImages` or an equivalent admission integration for signatures/attestations; and early CI checks so developers get feedback before deployment. Avoid having multiple policy engines check the exact same condition with conflicting messages.

### 3.1. Policy Principles

- **Deny by default for hard gates:** Block images outside trusted registries or privileged Pods unless a governed exception exists.
- **Precise scope:** Clear namespaces/workloads/clusters, resource kinds, operations, subresources, and profiles.
- **Explicit over implicit:** Require explicit declaration of critical controls rather than relying on unverified defaults.
- **Protect the policy itself:** RBAC/approvals for ClusterPolicy, VAP, bindings, webhooks, Namespace labels, and exception records.
- **Version policy:** Record version/revision, owner, test cases, release window, and rollback.
- **Intentional failure behavior:** Define whether unavailable verifiers/webhooks block or allow; sensitive production hard gates should not silently fail-open.
- **Positive and negative tests:** Prove valid objects are accepted, violating objects are rejected, and infrastructure errors are not mistaken for policy enforcement.

## 4. Image Policy: Registry, Digest, Signature, and Provenance

### 4.1. Registry and Repository Allowlists

Do not allow images from arbitrary public registries just because names look familiar. Policy can restrict:

- Governed hostnames/registries;
- Repositories/paths per team or trust domain;
- Images promoted through a protected release pipeline;
- Immutable digests and matching platform architectures;
- Specific signers/issuers/build workflows;
- SBOM/vulnerability gates and time-bounded exceptions.

Do not use vague wildcard allowlists or suffix matching that could let an attacker register a lookalike hostname. Comparing registries/repositories requires parsing image references per OCI/Docker semantics (hostname with port, namespace, tag, digest) rather than overly broad regexes.

### 4.2. Digest Pinning

Example references:

~~~text
registry.example.invalid/team/api:release-42
registry.example.invalid/team/api@sha256:0123... (64 hex characters)
~~~

Tags can change over time; a digest is a content-addressed identifier. In production manifests, use digests resolved and approved by promotion gates. For multi-architecture image indexes, define release policy covering index digests and per-platform manifest digests. Do not compare two different digest strings and conclude tampering before checking whether runtime/registry is reporting the index or platform manifest.

### 4.3. Signatures and Attestations

The verifier needs to check:

1. The verified artifact digest matches the requested image;
2. The signature is valid against the cryptographic trust root;
3. The signer identity/issuer is allowlisted, e.g., a specific workflow;
4. Keys/certificates/identities are not revoked or suspected compromised;
5. Provenance/attestation source repo, commit, builder, and materials satisfy policy;
6. When policy requires, SBOM and vulnerability results are attached to the exact digest/release.

**VAP/CEL does not automatically verify a Cosign signature** simply because an image string contains a digest. CEL validation is neither a registry client nor a cryptographic verifier. You need an admission component supporting image verification, such as Kyverno `verifyImages` or an equivalently evaluated webhook.

### 4.4. Example Kyverno verifyImages — Structural Reference

~~~yaml
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: verify-approved-training-images
spec:
  validationFailureAction: Enforce
  background: false
  webhookTimeoutSeconds: 10
  failurePolicy: Fail
  rules:
    - name: verify-image-signature
      match:
        any:
          - resources:
              kinds:
                - Pod
      verifyImages:
        - imageReferences:
            - "registry.example.invalid/team/*"
          required: true
          verifyDigest: true
          mutateDigest: true
          attestors:
            - entries:
                - keys:
                    publicKeys: |-
                      -----BEGIN PUBLIC KEY-----
                      <PUBLIC_KEY_FROM_TRUSTED_KEY_MANAGEMENT>
                      -----END PUBLIC KEY-----
~~~

This is a **structural template for reading and review**, not directly applyable as-is: the `.invalid` domain and public key placeholder do not exist. Kyverno schemas/attestor configurations vary by version; consult documentation for the installed version, test real image signatures using keys/identities from trust management, and check `initContainers`/`ephemeralContainers`/registry mirrors per policy. Never commit private signing keys into repositories or manifests.

## 5. Pod Configuration Policy: Hardening Baseline

### 5.1. Fields to Consider

| Field | Common App Baseline | Why |
| --- | --- | --- |
| `runAsNonRoot` | `true` | Restrict UID 0 |
| `runAsUser` | Non-zero UID when applicable | Avoid running as root in the container |
| `allowPrivilegeEscalation` | `false` | Curb setuid/file capability escalation |
| `privileged` | `false` | Do not grant near-host privileges |
| `capabilities.drop` | `["ALL"]`, add minimal if needed | Shrink Linux capabilities |
| `seccompProfile.type` | `RuntimeDefault` or approved profile | Shrink syscall surface |
| `readOnlyRootFilesystem` | `true` when supported by app | Curb writes to the root layer |
| `hostPath` | Prohibited for normal apps | Prevent reading/writing host files |
| `hostNetwork/hostPID/hostIPC` | Prohibited by default | Prevent sharing host namespaces |
| `automountServiceAccountToken` | `false` if app needs no API access | Reduce token exposure |
| `hostPort` | Avoid/prohibit without justification | Avoid binding ports directly on the Node |

Not every platform agent can meet the app baseline; CNI/CSI/node security agents may require exceptions. Exceptions must be narrow, owned, deployed via separate paths, and audited. Never switch an entire application namespace to Privileged just so one DaemonSet can run.

### 5.2. Pod Security Standards

PSA supports PSS levels **Privileged**, **Baseline**, and **Restricted**. Use `enforce` to reject non-compliant Pods, `warn` to warn clients, and `audit` to add audit annotations per PSA mechanics. PSA does not guarantee a Kubernetes API audit backend/SIEM is configured. It also does not verify image signers/provenance or workload IAM.

### 5.3. Inspecting Complete Container Lists

Policy must not examine only `spec.containers`; check all of:

- `initContainers`: may run before the app and hold risky privileges/mounts;
- `ephemeralContainers`: commonly used for debugging, creatable via subresources, and must be governed;
- `volumes/volumeMounts`: `hostPath`, PVC, projected Secrets, CSI;
- Pod-level `securityContext` and container-level overrides;
- `RuntimeClass`, node placement, `serviceAccountName`, token automount.

If only the main app container is checked, an init container or ephemeral debug container can become a bypass path.

## 6. Building Native Policy with ValidatingAdmissionPolicy and CEL

VAP is the native Kubernetes API for declaring validation expressions in CEL. VAP fits conditions inspectable from the object/request itself, such as registry prefixes, digest syntax, Pod `securityContext`, and volume types. It does **not** pull images, query registries, verify signatures, or check SBOMs.

### 6.1. Version and Scope Requirements

- VAP API `admissionregistration.k8s.io/v1` became stable in Kubernetes 1.30; older clusters may lack this API or require feature gates/appropriate versions.
- Policy and Binding are cluster-scoped resources; policies can be bound via namespace selectors.
- Cover `pods` and the `pods/ephemeralcontainers` subresource if protecting ephemeral container attachment requests.
- Test `CREATE`/`UPDATE`, namespace selectors, resource scopes, and interactions with other running admission policies.
- A namespace missing the selector label may escape policy coverage. Therefore, namespace creation, label addition/removal, and binding management must be protected by separate RBAC/policies.

### 6.2. Example Strict Baseline VAP

The illustrative policy below requires:

- Images originate from `registry.example.invalid` and are pinned with a SHA-256 digest;
- All regular/init/ephemeral containers have `privileged=false`, `allowPrivilegeEscalation=false`, `readOnlyRootFilesystem=true`, and drop `ALL` capabilities;
- Pod-level `runAsNonRoot=true` and seccomp `RuntimeDefault`; containers must not override to weaker settings;
- No `hostPath`, `hostNetwork`, `hostPID`, `hostIPC`, or `hostPort`;
- ServiceAccount token automount disabled.

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: container-baseline
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources:
          - pods
          - pods/ephemeralcontainers
        scope: Namespaced
  validations:
    - expression: >-
        object.spec.containers.all(c,
          c.image.startsWith("registry.example.invalid/") &&
          c.image.matches("^.+@sha256:[a-f0-9]{64}$"))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            c.image.startsWith("registry.example.invalid/") &&
            c.image.matches("^.+@sha256:[a-f0-9]{64}$")))
        &&
        (!has(object.spec.ephemeralContainers) ||
          object.spec.ephemeralContainers.all(c,
            c.image.startsWith("registry.example.invalid/") &&
            c.image.matches("^.+@sha256:[a-f0-9]{64}$")))
      message: "Every container image must use the approved registry and a full sha256 digest."
    - expression: >-
        object.spec.containers.all(c,
          has(c.securityContext) &&
          has(c.securityContext.privileged) &&
          c.securityContext.privileged == false &&
          has(c.securityContext.allowPrivilegeEscalation) &&
          c.securityContext.allowPrivilegeEscalation == false &&
          has(c.securityContext.readOnlyRootFilesystem) &&
          c.securityContext.readOnlyRootFilesystem == true &&
          has(c.securityContext.capabilities) &&
          has(c.securityContext.capabilities.drop) &&
          c.securityContext.capabilities.drop.exists(x, x == "ALL"))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            has(c.securityContext) &&
            has(c.securityContext.privileged) &&
            c.securityContext.privileged == false &&
            has(c.securityContext.allowPrivilegeEscalation) &&
            c.securityContext.allowPrivilegeEscalation == false &&
            has(c.securityContext.readOnlyRootFilesystem) &&
            c.securityContext.readOnlyRootFilesystem == true &&
            has(c.securityContext.capabilities) &&
            has(c.securityContext.capabilities.drop) &&
            c.securityContext.capabilities.drop.exists(x, x == "ALL")))
        &&
        (!has(object.spec.ephemeralContainers) ||
          object.spec.ephemeralContainers.all(c,
            has(c.securityContext) &&
            has(c.securityContext.privileged) &&
            c.securityContext.privileged == false &&
            has(c.securityContext.allowPrivilegeEscalation) &&
            c.securityContext.allowPrivilegeEscalation == false &&
            has(c.securityContext.readOnlyRootFilesystem) &&
            c.securityContext.readOnlyRootFilesystem == true &&
            has(c.securityContext.capabilities) &&
            has(c.securityContext.capabilities.drop) &&
            c.securityContext.capabilities.drop.exists(x, x == "ALL")))
      message: "All containers must be non-privileged, non-escalating, read-only and drop ALL capabilities."
    - expression: >-
        has(object.spec.securityContext) &&
        has(object.spec.securityContext.runAsNonRoot) &&
        object.spec.securityContext.runAsNonRoot == true &&
        has(object.spec.securityContext.seccompProfile) &&
        object.spec.securityContext.seccompProfile.type == "RuntimeDefault" &&
        (!has(object.spec.securityContext.runAsUser) ||
          object.spec.securityContext.runAsUser > 0)
      message: "Pod securityContext must set runAsNonRoot and seccomp RuntimeDefault; runAsUser must be non-zero."
    - expression: >-
        object.spec.containers.all(c,
          (!has(c.securityContext) ||
            !has(c.securityContext.runAsNonRoot) ||
            c.securityContext.runAsNonRoot == true) &&
          (!has(c.securityContext) ||
            !has(c.securityContext.runAsUser) ||
            c.securityContext.runAsUser > 0) &&
          (!has(c.securityContext) ||
            !has(c.securityContext.seccompProfile) ||
            c.securityContext.seccompProfile.type == "RuntimeDefault"))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            (!has(c.securityContext) ||
              !has(c.securityContext.runAsNonRoot) ||
              c.securityContext.runAsNonRoot == true) &&
            (!has(c.securityContext) ||
              !has(c.securityContext.runAsUser) ||
              c.securityContext.runAsUser > 0) &&
            (!has(c.securityContext) ||
              !has(c.securityContext.seccompProfile) ||
              c.securityContext.seccompProfile.type == "RuntimeDefault")))
        &&
        (!has(object.spec.ephemeralContainers) ||
          object.spec.ephemeralContainers.all(c,
            (!has(c.securityContext) ||
              !has(c.securityContext.runAsNonRoot) ||
              c.securityContext.runAsNonRoot == true) &&
            (!has(c.securityContext) ||
              !has(c.securityContext.runAsUser) ||
              c.securityContext.runAsUser > 0) &&
            (!has(c.securityContext) ||
              !has(c.securityContext.seccompProfile) ||
              c.securityContext.seccompProfile.type == "RuntimeDefault")))
      message: "A container must not override the Pod non-root or seccomp requirements."
    - expression: >-
        !has(object.spec.volumes) ||
        object.spec.volumes.all(v, !has(v.hostPath))
      message: "hostPath volumes are not allowed in this application profile."
    - expression: >-
        (!has(object.spec.hostNetwork) || object.spec.hostNetwork == false) &&
        (!has(object.spec.hostPID) || object.spec.hostPID == false) &&
        (!has(object.spec.hostIPC) || object.spec.hostIPC == false) &&
        (!has(object.spec.shareProcessNamespace) ||
          object.spec.shareProcessNamespace == false)
      message: "Host namespaces and shared process namespace are not allowed."
    - expression: >-
        has(object.spec.automountServiceAccountToken) &&
        object.spec.automountServiceAccountToken == false
      message: "Set automountServiceAccountToken to false unless a separately approved policy is used."
    - expression: >-
        object.spec.containers.all(c,
          !has(c.ports) ||
          c.ports.all(p, !has(p.hostPort) || p.hostPort == 0))
      message: "hostPort is not allowed in this application profile."
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: container-baseline
spec:
  policyName: container-baseline
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.invalid/admission: enforce
~~~

**Scope of example:** This is a strict baseline for application Pods that may need adjustment per Kubernetes version and real requirements. A real app may need a ServiceAccount token or writable volume; instead of quietly loosening the policy, design a dedicated profile/narrow exception with an owner. This policy does not yet check signatures, provenance, vulnerabilities, RBAC, cloud IAM, NetworkPolicy/CNI, or Node attestation.

### 6.3. Reading CEL Expressions and Avoiding False Assumptions

- `all(c, ...)` checks every container in the list. Regular containers, init containers, and ephemeral containers are evaluated separately.
- `has(...)` distinguishes present fields from absent fields. For example, the policy intentionally requires explicit `false` for `privileged`/`allowPrivilegeEscalation` instead of trusting defaults.
- `matches(...)` uses RE2 regular expressions. Registry prefix and digest format are syntax checks, not cryptographic digest verification.
- `failurePolicy: Fail` causes evaluation errors to fail closed. Check cost, version compatibility, and API availability; a policy bug can affect requests.
- `validationActions: [Deny]` causes validation failures to reject requests. `Warn`/`Audit` can be used during evaluation phases if cluster support and rollout plans call for them.
- Namespace selectors match only labeled namespaces. Control who can create namespaces, edit/delete labels, or edit bindings.

**Note on CEL:** This example is for learning and review on a specific Kubernetes version, not a guarantee across every API release. Before using, test policy compilation/admission on the exact target cluster version, especially regarding optional fields, subresources, CEL cost limits, and new PodSpec fields.

## 7. Policy Rollout: Observe First, Enforce After

A new policy can block valid workloads if selectors, defaults, `initContainers`, sidecars, or exceptions are not yet understood. Never jump a complex policy from zero to Enforce across all of production without inventory and testing.

### 7.1. Rollout Phases

| Phase | Operation | Promotion Criteria |
| --- | --- | --- |
| 0 — Design | Threat model, owner, policy scope, non-waivable controls, test cases | Policy owner and rollback defined |
| 1 — Unit/CI | Test manifests with CEL/Conftest/Kyverno CLI as appropriate | Positive/negative tests pass |
| 2 — Audit/Warn | Collect findings on real workloads without blocking or only warning per engine support | False positives triaged; exceptions have owners |
| 3 — Canary Enforce | Enforce on canary namespace/group; watch denies/latency/API errors | No unexpected blockers; rollback tested |
| 4 — Broad Enforce | Expand by workload group/profile | Coverage, support, and incident response ready |
| 5 — Continuous Review | Versions, regressions, CVEs, namespace labels, exception expiry | Owner periodically confirms policy still fits |

PSA supports label modes `enforce`/`warn`/`audit`; VAP uses Binding `validationActions`; Kyverno/Gatekeeper have version-specific modes and semantics. Do not assume modes from one engine map one-to-one to another.

### 7.2. Fail-Open or Fail-Closed?

- **Fail-closed** fits hard gates such as prohibiting privileged Pods, requiring verified signers for sensitive workloads, or rejecting untrusted registries. If the policy engine cannot evaluate, requests are blocked.
- **Fail-open** may be considered for non-critical checks where a webhook outage poses a higher availability risk, provided compensating controls and bounded scope exist.
- **Timeouts/availability:** Webhooks or verifiers require HA, TLS, resource limits, reasonable timeouts, protected caches, and health monitoring. A verifier calling an external registry per request introduces dependency/latency risks.
- **Emergency path:** Break-glass access must be short-lived, audited, owned, and post-reviewed; never disable all admission or drop cluster-wide signature checks just because one release failed.

In VAP, `failurePolicy: Fail` handles evaluation errors per API semantics. In admission webhooks, `failurePolicy` and timeouts sit in webhook configuration. Kyverno has its own policy/webhook settings. Read documentation for your exact version rather than copying fields across engines.

### 7.3. Namespace Scope Is a Security Boundary

A Binding with `namespaceSelector` applies only to namespaces matching the labels. Protect:

1. Who can `create` a Namespace and attach labels at creation;
2. Who can `patch/update` Namespace labels;
3. Who can edit VAP/Binding/ClusterPolicy/ConstraintTemplate/Webhook objects;
4. Whether new namespaces get policy by default or have a gap window before labeling;
5. How a namespace whose labels change while workloads are running is detected.

A safe design controls Namespace creation via platform automation/Admission, limits namespace creation rights to the platform, and enforces policies protecting security-governing labels. Never let tenants delete labels to evade a Binding.

### 7.4. Mutating Webhooks Must Not "Fix Up" a Violation to Bypass

Mutation can automatically add seccomp/defaults or inject an approved sidecar. However, if an image comes from an external registry or fails signature checks, a mutator must not rewrite the image name/label to hide the error. Validating policies must inspect the final post-mutation object and reject security downgrades. Every mutation requires versioning, ownership, and audit records.

## 8. Signature Policy: Separating Syntax Checks from Signature Verification

### 8.1. Verification Layers

| Layer | Question | Mechanism |
| --- | --- | --- |
| Reference syntax | Valid registry/path/digest format? | VAP/CEL, Kyverno validation, OPA |
| Registry authorization | Who can pull/push/promote? | Registry ACL, workload identity, cloud IAM |
| Content identity | Which bytes are requested? | OCI digest and manifest/index resolution |
| Cryptographic signature | Signed by which trusted identity? | Cosign/Sigstore or suitable verifier |
| Build provenance | Do source/builder/materials meet policy? | Attestation verifier and trusted builder policy |
| Vulnerability/SBOM | Components/CVEs and policy exceptions? | SBOM scanner, digest-bound vulnerability gate |
| Runtime correspondence | Which image does the Pod/container actually run? | PodSpec, status `imageID`, runtime/Node evidence |

### 8.2. Example Build-to-Admission Workflow

~~~mermaid
flowchart LR
  G["Reviewed Git commit"] --> B["Isolated CI builder"]
  B --> S["SBOM + vulnerability scan"]
  B --> P["Build provenance"]
  S --> I["Immutable OCI digest"]
  P --> I
  I --> R["Protected registry"]
  R --> K["Sign / attest with approved identity"]
  K --> V["Admission verifier"]
  V -->|Verified| A["Pod configuration validation"]
  V -->|Denied| X["Reject request + audit"]
  A -->|Pass| D["Create workload"]
  A -->|Fail| X
~~~

A release pipeline should emit a release record binding source commit, builder identity, image digest, signature/attestation, SBOM/scan decision, and approval. The admission verifier checks the image reference against the release trust policy; Pod validation checks configuration. If any component lacks evidence, handle it under the hard gate/exception policy instead of assuming pass.

### 8.3. Keyless and Key-Based Verification

With key-based signing, protecting private keys, rotation/revocation, and signing permissions are central. With keyless signing, the verifier must check issuer/certificate identity, OIDC subject/workflow claims, transparency/verification bundles for the system used, and trust roots. Never trust "a signature exists" when the identity is not in the allowlist.

### 8.4. Admission `verifyImages` Must Also Be Tested for Failure Modes

- Image digest has no signature;
- Valid signature but unapproved signer/issuer;
- Valid signature for digest A while the Pod requests digest B;
- Provenance lists an unapproved builder or unapproved source branch;
- Registry unavailable/timeout;
- Verifier controller unavailable or webhook certificate expired;
- `initContainer`/`ephemeralContainer`/reference from a registry mirror;
- Exception whose scope/TTL has expired.

For each case, define deny/warn/audit per policy, ensure logs capture digest/identity without leaking credentials, and identify who investigates.

## 9. Exceptions and Dedicated Profiles for Workloads Needing Special Privileges

Not every container can use one single Pod profile. Platform CNI/CSI/Node agents sometimes need host mounts/capabilities; an app might need a token to call the Kubernetes API. That never justifies a cluster-wide exception.

### 9.1. Exception Record

~~~yaml
exception_id: ADMISSION-EXC-TRAINING-008
workload: approved-node-agent
namespace: platform-agents
owner: platform-security-team
policy: disallow-hostpath
requested_deviation:
  field: spec.volumes[].hostPath
  allowed_path: /var/log/containers
  readOnly: true
justification: collect-container-logs
compensating_controls:
  - signed-pinned-image
  - dedicated-service-account
  - platform-managed-namespace
  - node-pool-restriction
  - audit-and-runtime-monitoring
approval:
  security_reviewer: approved-reviewer
  platform_owner: approved-owner
ticket: SEC-TRAINING-008
expires_at: "2027-01-15T00:00:00Z"
~~~

This is a reference record, not an active policy exception CRD. Check the path, host data read permissions, token exposure, Node placement, and data sensitivity. Even a read-only mount can expose data; it does not eliminate all risk.

### 9.2. Exception Rules

- Specific workload/namespace/field/path; never use wildcards.
- Owner, independent security reviewer, technical justification, and business necessity.
- Explicit TTL, auto-expiring where tools support it; re-review when image/SA/node/policy changes.
- Compensating controls with test evidence and named owners.
- Exit plan, ticket, audit, and tracking of how often the exception is used.
- Never override non-waivable controls or incident containment.

### 9.3. Do Not Create "Shadow Policies" Outside Git

If someone directly patches a Binding/ClusterPolicy to push a release through, policy state has drifted. Protect admission objects with RBAC, GitOps-protected repositories, independent approvals, and auditing. Monitor policy engine/controller health and alert when a policy/binding/webhook is deleted or changed in mode, scope, or failure behavior.

## 10. Evidence and Denial Messages Must Be Actionable

A useful denial record should include:

~~~json
{
  "event_type": "admission_denied",
  "cluster": "training-cluster",
  "namespace": "payments",
  "kind": "Pod",
  "name": "api",
  "request_uid": "synthetic-request-008",
  "policy": "container-baseline",
  "policy_version": "git-commit-abc123",
  "rule": "image-digest-and-security-context",
  "denied_field": "spec.containers[0].image",
  "reason": "image_not_from_approved_registry_or_not_digest_pinned",
  "principal": "system:serviceaccount:payments:release-controller",
  "time": "2026-12-14T08:00:00Z",
  "decision": "DENY"
}
~~~

This is a synthetic schema. Kubernetes API audits, admission responses, PSA audit annotations, and policy engine reports have differing formats. Correlate by `auditID`/request UID, object/namespace, principal, digest, policy version, and timestamp. Never place raw Secrets, tokens, kubeconfigs, or full environment variables in logs.

### 10.1. Distinguish Policy Denials from System Errors

| Result | Classification |
| --- | --- |
| Denial message matches exact rule/policy | Policy blocked the request as intended |
| RBAC 403 prior to admission | Authorization failure; does not prove admission ran |
| API unavailable/timeout | Infrastructure/availability failure; policy result UNKNOWN |
| CEL evaluation error | Policy evaluation error; handle per `failurePolicy` |
| Webhook timeout/unavailable | Webhook failure; handle per `failurePolicy` and incident plan |
| `ImagePullBackOff` after Pod creation | Runtime pull failure, not an admission denial |
| Pod Running | Request was accepted; does not prove image/runtime safety |

### 10.2. Monitor the Policy Engine Itself

Monitor webhook/controller availability, certificates, latency, timeout/error rates, rejected requests, cache freshness, policy synchronization, exception expiries, and covered namespace counts. A policy is considered active only when positive/negative test evidence exists and coverage sources are healthy.

## 11. Remediation Workflow After an Admission Denial

1. **Read the exact rule and field:** capture deny reason, namespace, resource, principal, image reference, and policy version.
2. **Verify the change request:** is there a release ticket/PR/approval? Is it a stale request from a controller or debug process?
3. **Verify the image:** resolve digest, registry owner, signer/issuer, provenance, SBOM/CVE, and release record.
4. **Fix at the source:** update Dockerfile/build pipeline/manifest in Git; do not merely patch a local Pod or swap tags arbitrarily.
5. **Run CI tests:** policy unit tests, image verification, vulnerability gate, manifest render, and positive/negative tests.
6. **Promote artifact:** publish digest, sign/attest under trust policy, protect registry ACLs.
7. **Deploy via GitOps/CI:** use immutable references and approved policy versions.
8. **Verify live state:** PodSpec, `imageID`, service account, Node placement, runtime telemetry, readiness, and data/network controls.
9. **Document:** archive deny evidence, root cause, any exception, and regression test.

If a request is rejected by a hard gate, do not edit the policy to "let it through" simply for a release deadline. If the policy itself is wrong, review policy code, test, approve, and release a new version via governance.

## 12. Lab A — kind: Block Non-Allowlisted Images and Non-Compliant Pod Configs with VAP

**Objective:** Stand up a local cluster with ValidatingAdmissionPolicy and Binding. Verify a compliant Pod via server-side dry-run, reject mutable tags or unlisted registries, reject privileged/`hostPath` Pods, and demonstrate how unprotected namespace selectors create coverage gaps. **Do not create dangerous Pods or pull `.invalid` images.**

**Prerequisites:** Docker/engine supporting `kind`, `kind`, `kubectl`, Bash/WSL, and `jq`; Kubernetes server version 1.30+ for VAP v1. All actions run solely on the dedicated `kind` cluster. If the version is older, stop the lab and record `NOT_EXECUTED`; never switch contexts to another cluster.

### Step 1. Create the Cluster and Check the API

~~~bash
set -euo pipefail
LAB_CLUSTER="admission-integrated-lab"
CTX="kind-$LAB_CLUSTER"
LAB_DIR="$(mktemp -d /tmp/admission-lab.XXXXXX)"
cd "$LAB_DIR"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: this kind cluster already exists; do not overwrite" >&2
  exit 1
fi

kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide

SERVER_MINOR="$(
  kubectl --context "$CTX" version -o json |
  jq -r '.serverVersion.minor' | tr -cd '0-9'
)"
if [ "$SERVER_MINOR" -lt 30 ]; then
  echo "STOP: ValidatingAdmissionPolicy v1 requires Kubernetes 1.30+" >&2
  exit 1
fi

kubectl --context "$CTX" api-resources \
  --api-group=admissionregistration.k8s.io |
  grep -i validatingadmission
~~~

If the API resource is absent, stop and check cluster version/features. Do not continue with an unsupported policy resource.

### Step 2. Create a Namespace with Lab-Protected Scope

~~~bash
cat > namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: admission-enforced
  labels:
    owner: admission-integrated-lab
    security.example.invalid/admission: enforce
YAML

kubectl --context "$CTX" apply -f namespace.yaml
kubectl --context "$CTX" get namespace admission-enforced --show-labels
~~~

Label `security.example.invalid/admission` is the Binding selector in this exercise. In production, never let tenants remove/edit this label; enforce Namespace-protection policies, controlled namespace creation rights, and auditing.

### Step 3. Create Native Policy for Images and Configuration

~~~bash
cat > policy.yaml <<'YAML'
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: integrated-container-guard
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
        scope: Namespaced
  validations:
    - expression: >-
        object.spec.containers.all(c,
          c.image.startsWith("registry.example.invalid/") &&
          c.image.matches("^.+@sha256:[a-f0-9]{64}$"))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            c.image.startsWith("registry.example.invalid/") &&
            c.image.matches("^.+@sha256:[a-f0-9]{64}$")))
      message: "Images must come from the approved registry and use a full sha256 digest."
    - expression: >-
        has(object.spec.securityContext) &&
        has(object.spec.securityContext.runAsNonRoot) &&
        object.spec.securityContext.runAsNonRoot == true &&
        has(object.spec.securityContext.seccompProfile) &&
        object.spec.securityContext.seccompProfile.type == "RuntimeDefault" &&
        has(object.spec.automountServiceAccountToken) &&
        object.spec.automountServiceAccountToken == false
      message: "Pod must use non-root, seccomp RuntimeDefault and disable token automount."
    - expression: >-
        object.spec.containers.all(c,
          has(c.securityContext) &&
          c.securityContext.privileged == false &&
          c.securityContext.allowPrivilegeEscalation == false &&
          c.securityContext.readOnlyRootFilesystem == true &&
          has(c.securityContext.capabilities) &&
          c.securityContext.capabilities.drop.exists(x, x == "ALL"))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            has(c.securityContext) &&
            c.securityContext.privileged == false &&
            c.securityContext.allowPrivilegeEscalation == false &&
            c.securityContext.readOnlyRootFilesystem == true &&
            has(c.securityContext.capabilities) &&
            c.securityContext.capabilities.drop.exists(x, x == "ALL")))
      message: "All containers must be non-privileged, non-escalating, read-only and drop ALL capabilities."
    - expression: >-
        !has(object.spec.volumes) ||
        object.spec.volumes.all(v, !has(v.hostPath))
      message: "hostPath volumes are not allowed."
    - expression: >-
        (!has(object.spec.hostNetwork) || object.spec.hostNetwork == false) &&
        (!has(object.spec.hostPID) || object.spec.hostPID == false) &&
        (!has(object.spec.hostIPC) || object.spec.hostIPC == false)
      message: "Host network, PID and IPC namespaces are not allowed."
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: integrated-container-guard
spec:
  policyName: integrated-container-guard
  validationActions:
    - Deny
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.invalid/admission: enforce
YAML

kubectl --context "$CTX" apply -f policy.yaml
kubectl --context "$CTX" get validatingadmissionpolicy integrated-container-guard
kubectl --context "$CTX" get validatingadmissionpolicybinding integrated-container-guard
~~~

This policy is only a lab baseline and does not replace PSA or a signature verifier. It checks image references and selected Pod fields; it does not verify cryptographic signatures, provenance, SBOMs, RBAC/IAM, CNI enforcement, or Node integrity.

### Step 4. Create a Compliant Pod Solely for Server-Side Dry-Run

~~~bash
cat > good.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: allowed-training-pod
  namespace: admission-enforced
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
      image: registry.example.invalid/team/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

kubectl --context "$CTX" create --dry-run=server -f good.yaml
echo "PASS: compliant Pod request accepted by admission"
~~~

The image is a synthetic reference with a dummy digest. Server-side dry-run neither persists the Pod nor pulls the image; it evaluates policy/admission on the request. Never apply this manifest as a verified production image.

### Step 5. Negative Test: Unapproved Image

~~~bash
cat > bad-image.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: denied-image
  namespace: admission-enforced
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: docker.io/library/busybox:latest
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

if output="$(kubectl --context "$CTX" create --dry-run=server \
    -f bad-image.yaml 2>&1)"; then
  echo "FAIL: unapproved image unexpectedly accepted" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Fq \
      'approved registry and use a full sha256 digest'; then
    echo "PASS: admission rejected an unapproved mutable image reference"
  else
    echo "FAIL: denial reason was not the intended image policy" >&2
    exit 1
  fi
fi
~~~

### Step 6. Negative Test: Privileged Configuration and hostPath

~~~bash
cat > bad-security.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: denied-security
  namespace: admission-enforced
spec:
  automountServiceAccountToken: true
  hostNetwork: true
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: true
        readOnlyRootFilesystem: false
        capabilities:
          add: ["SYS_ADMIN"]
  volumes:
    - name: host-files
      hostPath:
        path: /var/log
        type: Directory
YAML

if output="$(kubectl --context "$CTX" create --dry-run=server \
    -f bad-security.yaml 2>&1)"; then
  echo "FAIL: insecure Pod unexpectedly accepted" >&2
  exit 1
else
  printf '%s\n' "$output"
  for expected in \
    'disable token automount' \
    'non-privileged, non-escalating' \
    'hostPath volumes are not allowed' \
    'Host network, PID and IPC'; do
    printf '%s\n' "$output" | grep -Fq "$expected" || {
      echo "FAIL: expected policy reason not found: $expected" >&2
      exit 1
    }
  done
  echo "PASS: admission rejected the Pod for the intended hardening violations"
fi
~~~

**Do not run** `kubectl apply` with the violating manifest. An RBAC error, API timeout, or CEL evaluation error is not proof that the policy rejected the exact violation.

### Step 7. Verify `initContainer` Is Also Evaluated

~~~bash
cat > bad-init.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: denied-init-image
  namespace: admission-enforced
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: setup
      image: docker.io/library/busybox:latest
      command: ["sh", "-c", "echo setup"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

if output="$(kubectl --context "$CTX" create --dry-run=server \
    -f bad-init.yaml 2>&1)"; then
  echo "FAIL: unapproved initContainer image unexpectedly accepted" >&2
  exit 1
else
  printf '%s\n' "$output" | grep -Fq \
    'approved registry and use a full sha256 digest'
  echo "PASS: initContainer image is included in the admission decision"
fi
~~~

### Step 8. Prove Namespace Selector Is Part of the Trust Boundary

A namespace not matching the label will not be covered by the Binding. Run this test using dry-run only in the lab cluster; it demonstrates why namespace creation/labels must be governed.

~~~bash
kubectl --context "$CTX" create namespace admission-unmatched

# Create a manifest with an explicit target namespace so behavior does not
# depend on how kubectl handles -n versus metadata.namespace.
sed 's/namespace: admission-enforced/namespace: admission-unmatched/' \
  bad-security.yaml > bad-security-unmatched.yaml

# Misconfigured request is only dry-run, never creating a Pod.
kubectl --context "$CTX" create --dry-run=server \
  -f bad-security-unmatched.yaml

# Now apply the platform-managed label and retry.
kubectl --context "$CTX" label namespace admission-unmatched \
  security.example.invalid/admission=enforce

if output="$(kubectl --context "$CTX" create --dry-run=server \
    -f bad-security-unmatched.yaml 2>&1)"; then
  echo "FAIL: labeled namespace did not enforce policy" >&2
  exit 1
else
  printf '%s\n' "$output"
  printf '%s\n' "$output" | grep -Fq 'hostPath volumes are not allowed'
  echo "PASS: Binding now matches and rejects the invalid Pod"
fi
~~~

If the first command was rejected for reasons outside policy scope, record clearly. In production, never allow users to create unlabeled namespaces or remove labels to bypass enforcement.

### Step 9. Confirm No Violating Pod Was Stored

~~~bash
kubectl --context "$CTX" -n admission-enforced get pods
kubectl --context "$CTX" -n admission-unmatched get pods
~~~

Because the Pod requests used server-side dry-run, none of those Pods were persisted. If an object with a matching name appears, stop and investigate rather than proceeding with broad cleanup.

### Step 10. Clean Up the Exact Cluster

~~~bash
kind delete cluster --name admission-integrated-lab

printf 'Scratch: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/namespace.yaml" "$LAB_DIR/policy.yaml" \
  "$LAB_DIR/good.yaml" "$LAB_DIR/bad-image.yaml" \
  "$LAB_DIR/bad-security.yaml" "$LAB_DIR/bad-security-unmatched.yaml" "$LAB_DIR/bad-init.yaml"
cd /tmp
rmdir "$LAB_DIR"
~~~

Never run `kubectl delete pods --all -A`, `kind delete clusters`, or `docker system prune`. Delete only the `kind` cluster and scratch directory created by the lab.

**Lab A PASS:** VAP API runs on the expected version; valid Pod passes dry-run; unapproved tag/registry is blocked; violating `privileged`/`hostPath`/`hostNetwork`/automount are blocked; `initContainer` images are evaluated; namespace selector coverage is demonstrated; no violating Pods created.

## 13. Lab B — Pre-Admission CI Gate with Conftest/Rego

**Objective:** Run policy-as-code before manifests reach the API server. This lab illustrates the same intent protecting image registry/digest and Pod hardening, testing a compliant manifest (pass) and a violating manifest (deny). CI preflight gives developers early feedback, though cluster admission remains the final enforcement point.

**Prerequisites:** Bash/Linux/WSL, Conftest supporting Rego v1, and a local scratch directory. Kubernetes is not required; only synthetic YAML files are tested. If Conftest is not installed or policy parsing fails, record `NOT_EXECUTED`/`FAIL` instead of claiming `PASS`.

### Step 1. Create Scratch Directory and Policy

~~~bash
set -euo pipefail
command -v conftest
conftest --version
LAB_DIR="$(mktemp -d /tmp/admission-conftest.XXXXXX)"
cd "$LAB_DIR"
mkdir -p policy

cat > policy/container.rego <<'REGO'
package main

import rego.v1

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  not startswith(c.image, "registry.example.invalid/")
  msg := sprintf("image registry is not approved: %s", [c.image])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  not regex.match("^.+@sha256:[a-f0-9]{64}$", c.image)
  msg := sprintf("image must be pinned by full sha256 digest: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  sc := object.get(c, "securityContext", {})
  object.get(sc, "privileged", null) != false
  msg := sprintf("privileged must be explicitly false: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  sc := object.get(c, "securityContext", {})
  object.get(sc, "allowPrivilegeEscalation", null) != false
  msg := sprintf("allowPrivilegeEscalation must be explicitly false: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  sc := object.get(c, "securityContext", {})
  caps := object.get(sc, "capabilities", {})
  drop := object.get(caps, "drop", [])
  not ("ALL" in drop)
  msg := sprintf("capabilities must drop ALL: %s", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some v in object.get(input.spec, "volumes", [])
  object.get(v, "hostPath", null) != null
  msg := sprintf("hostPath is not allowed: %s", [v.name])
}
REGO
~~~

This is a training policy for regular containers; production must expand to `initContainers`/`ephemeralContainers`, Pod-level `securityContext`, host namespaces, SA/RBAC, `RuntimeClass`, and all permitted API types. It does not verify signatures/provenance/SBOMs.

### Step 2. Create Passing and Failing Manifests

~~~bash
cat > good.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: ci-policy-good
spec:
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
YAML

cat > bad.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: ci-policy-bad
spec:
  containers:
    - name: app
      image: docker.io/library/busybox:latest
      securityContext:
        privileged: true
        allowPrivilegeEscalation: true
  volumes:
    - name: host
      hostPath:
        path: /var/log
        type: Directory
YAML
~~~

### Step 3. Run Positive and Negative Tests

~~~bash
conftest test --policy policy good.yaml
echo "PASS: approved manifest passed CI policy"

if conftest test --policy policy bad.yaml > bad-output.txt 2>&1; then
  echo "FAIL: invalid manifest unexpectedly passed" >&2
  exit 1
else
  cat bad-output.txt
  for expected in \
    "image registry is not approved" \
    "image must be pinned by full sha256 digest" \
    "privileged must be explicitly false" \
    "allowPrivilegeEscalation must be explicitly false" \
    "capabilities must drop ALL" \
    "hostPath is not allowed"; do
    grep -Fq "$expected" bad-output.txt || {
      echo "FAIL: missing expected rule: $expected" >&2
      exit 1
    }
  done
  echo "PASS: all intended CI policy denials were reported"
fi
~~~

If Conftest reports a parse/import error, do not treat it as a policy denial. Record the version and error, fix the policy, and re-run. This policy uses Rego v1; older Conftest/OPA versions may not parse the syntax.

### Step 4. Distinguish CI from Admission

| Question | CI Conftest | Kubernetes Admission |
| --- | --- | --- |
| When does it run? | Pre-deploy, inside the pipeline | When the API receives a request |
| Manifest source | File/rendered chart from build | Object after API processing/mutation |
| Blocks manual `kubectl`/GitOps? | No if requests bypass CI | Yes if policy scope covers it |
| Verifies image signatures? | Only with added verifier integration | Only when admission component supports verification |
| Runtime file/process drift? | No | No |
| Evidence | CI run, commit, policy version | Admission decision, audit principal/request |

**Lab B PASS:** Good manifest passes; bad manifest fails with all six expected reasons; learner explains why a CI gate does not replace admission or runtime detection.

### Step 5. Cleanup

~~~bash
rm -f "$LAB_DIR/good.yaml" "$LAB_DIR/bad.yaml" \
  "$LAB_DIR/bad-output.txt" "$LAB_DIR/policy/container.rego"
rmdir "$LAB_DIR/policy"
cd /tmp
rmdir "$LAB_DIR"
~~~

## 14. Lab C — Sign and Verify an Image in a Test Registry

**Objective:** Create a minimal image in a dedicated test registry, sign the exact digest with a test key, verify with the public key, and understand what is required to enforce the same policy in an admission verifier. This lab uses no production keys or production registries; if you do not own a test registry, review the steps and mark `NOT_EXECUTED`.

### 14.1. Preflight and Constraints

Requires Docker, Cosign, a registry client such as `crane` (or equivalent digest resolution tool), a test registry with push/pull rights, and a scratch directory. Confirm the account/registry belongs to the lab; never use production tags/repositories.

~~~bash
set -euo pipefail
command -v docker
command -v cosign
command -v crane
docker context show
docker version
cosign version

LAB_DIR="$(mktemp -d /tmp/cosign-admission-lab.XXXXXX)"
cd "$LAB_DIR"

TEST_REGISTRY="<TEST_REGISTRY_HOST>"
TEST_REPOSITORY="<TEAM>/admission-lab"
TEST_IMAGE="$TEST_REGISTRY/$TEST_REPOSITORY:training-1"
~~~

If the registry is not owner-provisioned or the Docker context points to a non-lab daemon, stop. Replace placeholders with a real learner-managed test registry; never send credentials into lesson files/tickets.

### 14.2. Build a Minimal Training Image

~~~bash
cat > Dockerfile <<'DOCKER'
FROM busybox:1.36
LABEL org.opencontainers.image.title="admission-policy-training"
LABEL org.opencontainers.image.description="Synthetic image for signature verification practice"
USER 10001:10001
CMD ["sh", "-c", "sleep 3600"]
DOCKER

docker build -t "$TEST_IMAGE" .
docker push "$TEST_IMAGE"

TEST_DIGEST="$(crane digest "$TEST_IMAGE")"
printf 'Pushed image digest: %s\n' "$TEST_DIGEST"
case "$TEST_DIGEST" in
  sha256:????????????????????????????????????????????????????????????????)
    echo "PASS: registry returned a sha256 digest"
    ;;
  *)
    echo "FAIL: unexpected digest format" >&2
    exit 1
    ;;
esac
~~~

This is a training base tag; in production, pin the base image by digest and verify source/provenance. A valid digest format proves only string shape, not artifact approval.

### 14.3. Generate a Test Signing Key and Sign the Exact Digest

~~~bash
umask 077
cosign generate-key-pair

# Key pair is for lab use only. Keep the private key in a restricted scratch dir.
cosign sign --key cosign.key "$TEST_IMAGE@$TEST_DIGEST"

# Verify using the public key and the exact pushed digest.
cosign verify --key cosign.pub "$TEST_IMAGE@$TEST_DIGEST" \
  > verification.json
jq -e 'length > 0' verification.json >/dev/null
echo "PASS: signature verified for the pushed digest"
~~~

Cosign may prompt for a private key passphrase. Never echo, paste, or log passphrases into shell history. For keyless signing, replace this flow with an org-approved OIDC issuer/subject identity and verify certificate/verification bundles per trust policy.

### 14.4. Negative Tests

**Wrong public key test:** Generate a second key pair in a separate temp directory and verify the signed image with the wrong public key. Before checking the signature, verify the registry still returns the digest to rule out pull/availability errors.

~~~bash
crane digest "$TEST_IMAGE" | grep -F "$TEST_DIGEST"

mkdir wrong-key
cd wrong-key
umask 077
cosign generate-key-pair
WRONG_PUBLIC_KEY="$PWD/cosign.pub"
cd ..

if output="$(cosign verify --key "$WRONG_PUBLIC_KEY" \
    "$TEST_IMAGE@$TEST_DIGEST" 2>&1)"; then
  echo "FAIL: image verified with an unrelated key" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" |
      grep -Eiq 'no matching signatures|signature verification failed|no signatures found'; then
    echo "PASS: wrong key was rejected by signature verification"
  else
    echo "UNKNOWN: inspect output for registry or transparency-log errors" >&2
    exit 1
  fi
fi
~~~

**Different digest test:** Build/push a second image with modified contents/labels and verify it using the lab's public key without signing the second digest. Confirm the registry returns the digest before classifying verification failure.

~~~bash
cat > Dockerfile.changed <<'DOCKER'
FROM busybox:1.36
LABEL org.opencontainers.image.title="different-training-image"
USER 10001:10001
CMD ["sh", "-c", "echo changed && sleep 3600"]
DOCKER

docker build -f Dockerfile.changed -t "$TEST_REGISTRY/$TEST_REPOSITORY:training-2" .
docker push "$TEST_REGISTRY/$TEST_REPOSITORY:training-2"
UNSIGNED_DIGEST="$(crane digest "$TEST_REGISTRY/$TEST_REPOSITORY:training-2")"
printf 'Unsigned test digest: %s\n' "$UNSIGNED_DIGEST"

if output="$(cosign verify --key cosign.pub \
    "$TEST_REGISTRY/$TEST_REPOSITORY@$UNSIGNED_DIGEST" 2>&1)"; then
  echo "FAIL: unsigned digest unexpectedly verified" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" |
      grep -Eiq 'no matching signatures|signature verification failed|no signatures found'; then
    echo "PASS: different unsigned digest has no accepted signature"
  else
    echo "UNKNOWN: inspect output for registry or transparency-log errors" >&2
    exit 1
  fi
fi
~~~

If output indicates registry 404, DNS/TLS timeout, or transparency-log outage, do not count the negative signature test as `PASS`. Restore the dependency and re-run; infrastructure failures do not prove invalid signatures.

### 14.5. Connecting the Verifier to Admission

Cosign CLI results prove the key/digest pair in the test registry. To enforce in-cluster, the admission verifier must run the same trust policy: repository allowlist, required signature, digest verification, signer identity/issuer, provenance claims, and failure behavior. The Kyverno `verifyImages` example in Section 4.4 is a starting point; keys/attestors must come from trusted key management and be tested against the exact Kyverno version.

| Case | Expected Decision |
| --- | --- |
| Digest signed by allowlisted key/identity | Allow if all other hard gates pass |
| Digest without signature | Deny |
| Signature from another key | Deny |
| Approved signer but wrong provenance builder/source | Deny if provenance is required |
| Registry timeout | Fail closed for hard gates or policy-bounded exception |
| Digest revoked/quarantined | Deny even if PodSpec still references an old tag |

**Never conclude an image is safe solely because verification succeeded.** Continue checking SBOM/CVEs, build source, runtime config, IAM, node trust, and monitoring.

### 14.6. Cleanup

- Delete/revoke test registry credentials per owner guidance.
- Securely delete private test keys once unneeded; keep the public key and verification output if needed as training evidence.
- Delete test artifacts/tags per registry retention policy; never delete production repositories.
- Remove the scratch directory only after verifying the exact lab path.

~~~bash
rm -f "$LAB_DIR/cosign.key" "$LAB_DIR/cosign.pub" \
  "$LAB_DIR/Dockerfile" "$LAB_DIR/Dockerfile.changed" \
  "$LAB_DIR/verification.json" "$LAB_DIR/wrong-key-result.txt" \
  "$LAB_DIR/unsigned-result.txt" \
  "$LAB_DIR/wrong-key/cosign.key" "$LAB_DIR/wrong-key/cosign.pub"
rmdir "$LAB_DIR/wrong-key"
cd /tmp
rmdir "$LAB_DIR"
~~~

Deleting local files does not replace revoking/destroying keys in a secret manager if keys were imported elsewhere. Test images/tags in the registry must be cleaned up by the owner per retention policy; never delete production repositories.

**Lab C PASS:** Image signed and verified with test key on the exact digest; wrong key and different digest fail verification; learner distinguishes signatures from provenance/SBOM and states that admission verifiers must enforce the same trust identity.

## 15. Integrated Gate Chain from Commit to Runtime

An effective admission policy is part of a release contract, not an isolated YAML inside the cluster. The control chain should link evidence via **release ID and immutable digest**.

### 15.1. Pre-Build Gate

- Source repository/branch/PR has owner, review, and branch protection.
- CI runners are isolated; untrusted PRs never receive signing keys, production tokens, or registry publisher credentials.
- Dependencies/base images are pinned and sourced per policy.
- Dockerfiles contain no secrets in `ARG`/`ENV`/layers; build contexts carry no local credentials.
- Build provenance records source commit, builder identity, materials, and workflow.

### 15.2. Post-Build Gate

- Image pushed to an approved registry.
- Resolve immutable OCI digest; never promote by tag alone.
- Generate SBOM and vulnerability scan bound to the exact digest.
- Verify signature/attestation with approved trust identity.
- Write a release record containing commit, digest, platform, signer, provenance, SBOM, scan result, and approval.
- Artifacts failing hard gates are quarantined and never promoted to production repositories.

### 15.3. Pre-API Admission Gate

- CI renders Helm/Kustomize manifests with exact versions/values.
- Static policy tests check registry/digest, Pod hardening, SA, mounts, namespace, `RuntimeClass`, and resources.
- CI uses server-side dry-run on test clusters when needed to catch policy/admission conflicts.
- Policy engine verifies signatures/provenance if required in production.
- Promoters cannot edit policy or grant exceptions to their own releases.

### 15.4. At-Admission Gate

Admission checks the final post-mutation object:

1. Image reference is allowlisted and digest-pinned.
2. When required by policy, cryptographic verifier confirms signer/attestation.
3. Pod fields satisfy the profile: non-root, seccomp, capabilities, non-privileged, mounts/host namespaces.
4. SA, namespace, node placement, and exception scope are valid per policy.
5. Request falls under an active policy binding; namespaces cannot drop enforcement labels themselves.

### 15.5. Post-Admission Gate

- Pod is scheduled onto the intended Node pool; `RuntimeClass`/handler actually exists.
- Kubelet/runtime reports `imageID` matching release digest/platform.
- Workload identity/RBAC/IAM holds only required permissions.
- NetworkPolicy is enforced by the CNI; volume/storage access matches scope.
- Runtime/FIM/process/network monitoring and API audit have healthy heartbeats.
- Readiness, smoke tests, SLOs, and data integrity pass.

**An admission allow does not equal a full chain PASS.** It only states the request met the validation rules enforced at that moment. Runtime trust and business correctness must be verified separately.

## 16. Lab D — Read-Only Audit of an Authorized Cluster

**Objective:** Inspect a workload and admission coverage using existing read permissions, determine whether policy covers the namespace, whether the PodSpec pins digests/hardening, and which evidence remains missing. Do not create/edit/delete resources, read Secrets, or exec into Pods.

**Prerequisites:** Kubernetes context/namespace/Pod authorized by the platform owner; `kubectl` and `jq`. If cluster-scoped read access is unavailable, record `NOT_VERIFIED`; do not request `cluster-admin` just to complete the lab.

### Step 1. Verify Context and Permissions

~~~bash
kubectl config current-context
NS="APPROVED_NAMESPACE"
POD="APPROVED_POD"

kubectl auth can-i get pods -n "$NS"
kubectl auth can-i get deployments -n "$NS"
kubectl auth can-i get namespaces
kubectl auth can-i list validatingadmissionpolicies --api-group=admissionregistration.k8s.io
kubectl auth can-i list validatingadmissionpolicybindings --api-group=admissionregistration.k8s.io
kubectl auth can-i list networkpolicies -n "$NS"
kubectl auth can-i get pods/log -n "$NS"
kubectl auth can-i get secrets -n "$NS"
~~~

A `no` response for `get secrets` is an appropriate least-privilege outcome. Never borrow another person's token or switch contexts to evade RBAC.

### Step 2. Inspect Namespace Labels and Admission Bindings If Permitted

~~~bash
kubectl get namespace "$NS" --show-labels
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
~~~

If lacking permission to list policy resources, explicitly note the unobservable scope and ask the platform owner for policy version/binding evidence. A namespace label is only part of the selector; verify who can modify labels and whether policies match the exact namespace/resource/operation.

### Step 3. Read Filtered Pod Security Fields

~~~bash
kubectl get pod "$POD" -n "$NS" -o json |
  jq '{
    name: .metadata.name,
    namespace: .metadata.namespace,
    uid: .metadata.uid,
    ownerReferences: .metadata.ownerReferences,
    node: .spec.nodeName,
    serviceAccount: .spec.serviceAccountName,
    automountServiceAccountToken: .spec.automountServiceAccountToken,
    podSecurityContext: .spec.securityContext,
    containers: [
      .spec.containers[] |
      {name, image, securityContext, volumeMounts}
    ],
    initContainers: [
      .spec.initContainers[]? |
      {name, image, securityContext, volumeMounts}
    ],
    runtimeImageIDs: [
      .status.containerStatuses[]? |
      {name, imageID, ready, restartCount}
    ]
  }'
~~~

Do not print `env`/`envFrom`, Secret values, tokens, or raw command arguments that could contain credentials. Image paths/SA/Node and mount metadata can still be sensitive; store them in authorized evidence channels. Runtime `imageID` must be reconciled against release records; it does not prove a signature by itself.

### Step 4. Bounded Conclusion Table

| Question | Required Evidence | Allowed Outcomes |
| --- | --- | --- |
| Does the namespace match the policy selector? | Namespace labels + Binding selector | `MATCH` / `NO MATCH` / `UNKNOWN` |
| Which policies apply to Pod CREATE/UPDATE? | VAP/Binding or engine policies, version, operations | `VERIFIED` / `NOT VERIFIED` |
| Does the image have a valid registry/digest? | PodSpec image + release catalog | `PASS` / `FAIL` / `UNKNOWN` |
| Are image signature/provenance valid? | Verifier report from trust root | `VERIFIED` / `NOT VERIFIED` / `UNKNOWN` |
| Does `securityContext` comply? | Post-admission PodSpec | `MATCH` / `DRIFT` / `UNKNOWN` |
| Which image is the Pod actually running? | ContainerStatus `imageID` and platform mapping | `OBSERVED`; correlate |
| Is the Node pool trusted? | Cloud image/launch template/Node inventory | `VERIFIED` / `UNKNOWN` |
| Does runtime monitoring have coverage? | Sensor/collector heartbeat and logs | `HEALTHY` / `DEGRADED` / `UNKNOWN` |

**Lab D PASS:** Learner produces an evidence and coverage-gap table without mutating the cluster or reading confidential data; does not infer active admission solely from a label or a Ready Pod.

## 17. Pre-Enforcement Policy Test Matrix

Every policy needs tests for valid cases, violations, and dependency failures. A single test showing "privileged Pod is blocked" is insufficient to prove image policies or namespace coverage work.

### 17.1. Image Reference and Trust

| Case | Input | Result |
| --- | --- | --- |
| Approved registry + full digest | Allowlisted repo, full-length sha256 | Allow if signature/provenance gate passes |
| Approved registry + mutable tag | `:latest` or `:release` | Deny if policy requires digest |
| Unlisted registry | Arbitrary registry | Deny |
| Malformed digest | Missing/incomplete SHA-256 | Deny |
| Digested image without signature | Has digest, unsigned | Deny if signature required |
| Signature from wrong signer | Valid signature but unallowlisted identity | Deny |
| Provenance with wrong builder/source | Unapproved builder/source | Deny if provenance required |
| Missing or stale SBOM/scan | Lacks evidence per release policy | Deny/Review per hard gate |
| Non-compliant `initContainer`/`ephemeralContainer` | One container list holds violating image | Deny |
| Registry unavailable | Unable to resolve/verify | Fail per policy, never silently allow |

### 17.2. Pod Configuration

| Case | Input | Result |
| --- | --- | --- |
| Non-root + seccomp + drop ALL | Compliant Pod/container fields | Allow |
| Privileged | `privileged: true` | Deny |
| Privilege escalation | `allowPrivilegeEscalation: true` or missing explicit field per policy | Deny |
| Root identity | `runAsNonRoot: false` or `runAsUser: 0` | Deny |
| Unconfined seccomp | Pod/container override | Deny |
| Writable rootfs | `readOnlyRootFilesystem: false` | Deny if profile requires |
| `hostPath` | `hostPath` volume | Deny or narrow exception |
| `hostNetwork`/`hostPID`/`hostIPC` | Host namespace `true` | Deny or platform exception |
| `hostPort` | Non-zero `hostPort` | Deny if policy requires |
| SA token automount | `automountServiceAccountToken: true`/omitted | Deny if profile requires explicit false |
| Node placement bypass | Unapproved `nodeName`/toleration/label | Deny if policy enforces placement controls |

### 17.3. Engine, Namespace, and Failure Behavior

- Policy does not match namespace: include tests catching coverage gaps and label controls.
- Policy engine/webhook unavailable: test fail-open/closed per policy.
- CEL evaluation error/cost limit: must raise a finding, never pretend policy passes.
- Mutating webhook adds sidecar: validating policy still evaluates the post-mutation sidecar.
- Policy/binding deleted or mode changed: audit alert and recovery path.
- Exception expired: requests return to the hard gate; old bypass stops working.
- Policy rollback: version/approval/rollback tested without disabling all admission.

### 17.4. Periodic Testing

Re-run regression tests on Kubernetes upgrades, PSA/PSS version changes, policy engine updates, admission webhook/CA rotations, registry migrations, signer/issuer changes, or new Pod schema fields. Tie test results to policy versions and releases.

## 18. Runbook: Handling Admission Denials and Policy Violations

### 18.1. Triage Before Acting

| Finding | Meaning | Typical Owner |
| --- | --- | --- |
| Image registry/tag/digest non-compliant | Release reference violates policy | App owner + supply-chain team |
| Invalid signature/issuer | Artifact trust check failed | Security/CI signing owner |
| Provenance/SBOM/CVE gate fail | Build origin or component risk failed | DevSecOps/AppSec |
| Pod privileged/`hostPath`/APE violation | Pod hardening violates policy | Platform + workload owner |
| Namespace selector mismatch | Coverage gap or un-onboarded namespace | Platform governance |
| VAP CEL evaluation error | Policy expression/schema/version issue | Kubernetes platform/policy owner |
| Webhook timeout/unavailable | Admission dependency lost availability | Platform SRE + Security |
| Exception expired | Bypass expired while request still needs it | Workload owner + risk owner |
| Admission object edited/deleted | Possible policy tampering | Security incident response |

### 18.2. Investigation Procedure

1. Record cluster, namespace, resource kind/name, operation, principal, timestamp, audit ID/request UID, and policy version.
2. Capture the full deny reason; distinguish policy violations from RBAC 403, API timeouts, CEL errors, or unavailable webhooks.
3. Inspect change request/PR/release ticket, image digest, registry, signer/issuer, and provenance.
4. Inspect post-mutation Pod template, `container`/`initContainer`/`ephemeralContainer`, volumes, SA, and Node placement.
5. Check exception records/expiries; never accept self-asserted annotations as approval.
6. If signs of source/signer/Node compromise appear, open an incident and preserve evidence before reconciling/deleting resources.
7. Fix at the source in Git/CI/registry or policy code under change control; never hot-patch production to bypass gates.
8. Re-run positive/negative tests, server-side dry-run in test environments, and promotion pipelines.
9. Post-rollout, verify live PodSpec/`imageID`/Node/runtime, readiness, data/network behavior, and monitoring coverage.
10. Document root cause, residual risk, policy regression test, and owner follow-up.

### 18.3. Never Remediate in Ways That Break Trust

- Never switch a policy from Enforce to Audit simply because a release was blocked.
- Never widen a registry allowlist to wildcards to let unknown images pass.
- Never strip signature requirements during verifier timeouts without formal decisions/exceptions.
- Never allow an app to run privileged or mount `hostPath` just to bypass Pod policy.
- Never self-assign namespace labels to evade policy selectors.
- Never fall back to mutable image tags or re-sign with a suspected compromised key.
- Never put production credentials in PR jobs or test registries.

### 18.4. Recovering the Policy Engine

If an admission webhook/controller fails:

1. Check deployment replicas, readiness, service endpoints, TLS certificates/CA bundles, DNS, networking, and API server logs.
2. Check timeout/error metrics, controller queues, cache/registry connectivity, and version compatibility.
3. Preserve appropriate hard gates; if availability suffers, the incident commander/risk owner uses scoped, time-bound, audited break-glass procedures.
4. Never delete entire `ValidatingWebhookConfiguration`/Binding/`ClusterPolicy` objects as a "quick recovery".
5. After recovery, run synthetic positive/negative tests and inspect backlogs/rejected requests.

## 19. Common Admission Policy Implementation Pitfalls

### 19.1. Checking Only Image Tags or Registries

Registry allowlists and digest syntax do not verify signers, provenance, CVEs, or sources. Use a dedicated verifier for signatures/attestations and digest-bound scan gates.

### 19.2. Checking Only Regular Containers

Init containers can run code before the app; ephemeral containers can open debug paths. Policies must examine all relevant container lists and subresources.

### 19.3. Ignoring Mutation

Mutating webhooks can inject sidecars, volumes, env vars, or `securityContext`. Validation must inspect the final object; never assume raw Git files equal API-admitted objects.

### 19.4. Using Namespace Selectors Without Protecting Labels

Tenants could create unmatched namespaces or delete labels. Govern namespace creation/label updates via RBAC, admission, and auditing.

### 19.5. CEL Expressions Equating Absent Fields with Explicit `false`

If policy requires explicit declarations, use proper presence checks. Understand API defaults, pointer/optional semantics, and container-level overrides; test against the real server version.

### 19.6. Unintended Fail-Open

Webhook timeouts can let requests slip through if `failurePolicy` permits. Choose behavior by criticality, HA, timeouts, and dependency availability; test webhook outages too.

### 19.7. Fail-Closed Without an Availability Plan

Fail-closed protects hard gates, but prolonged verifier/registry outages can block all deploys. Ensure HA, controlled caching, SLOs, emergency workflows, and accurate policy scope rather than relaxing gates by default.

### 19.8. Not Testing Rollbacks and Upgrades

A policy may compile on one cluster version and fail on another. Every upgrade requires policy regression testing, API compatibility checks, admission latency review, and tested rollbacks.

### 19.9. Treating Admission Allow as Proof of Runtime Safety

Admission does not monitor post-start files/processes, Node compromises, PVC tampering, or CNI enforcement. Supplement with runtime/host/storage monitoring and incident response.

### 19.10. Failing to Protect Policy Objects

Users could edit VAP/Binding/ClusterPolicy/Webhooks, disable enforcement, or add exceptions. Separate app deployment rights from admission governance rights, version policies in Git, and audit every change.

## 20. Policy Change Governance and Separation of Duties

### 20.1. Policies Have Owners and Lifecycles

| Attribute | Must Record |
| --- | --- |
| Policy ID/version | Name, version, or Git commit |
| Scope | API groups/resources/subresources, namespaces, operations |
| Intent | Threats and controls enforced |
| Owner | Accountable platform/security team |
| Dependencies | API version, verifier, registry, certificates, network |
| Failure behavior | Deny/Warn/Audit and timeout semantics |
| Exceptions | Owner, reason, scope, expiry, compensating controls |
| Tests | Positive, negative, evaluation error, outage, and bypass tests |
| Rollout | Audit/warn/canary/enforce and change windows |
| Rollback | Previous version, approval, and verification steps |
| Evidence | Deny records, policy sync, latency, coverage |

### 20.2. Separation of Duties

- Developers can author manifests in assigned namespaces but cannot modify cluster-wide policies.
- CI release identities can publish artifacts within repository scope but cannot modify admission trust roots.
- Signing identities are separately protected and never exposed to untrusted pull-request jobs.
- Platform teams manage VAP/Bindings/webhooks/PSA labels; every change has review/audit.
- Security/supply-chain teams govern trust policies, signer allowlists, and incident response.
- Risk owners approve residual exceptions without turning failing technical checks into "verified".

### 20.3. Protecting the Policy Supply Chain

Policy code is also software: review source, pin tool versions, scan dependencies, protect CI, sign release artifacts, test policy bundles, promote across environments, and audit deployments. A compromised policy repo can turn admission into an attacker-enabling mechanism.

## 21. End-to-End Acceptance Checklist

| Group | PASS Condition | Evidence |
| --- | --- | --- |
| Source/build | Protected commit, builder identity, and build provenance | CI run, source approval, attestation |
| Image identity | Immutable OCI digest and clear platform mapping | Registry manifest/index digest |
| Signature | Signer/issuer matches trust policy | Verifier output/trust root |
| Provenance | Builder/source/materials meet requirements | Attestation verification |
| SBOM/CVE | Digest-bound SBOM, scan, and owned/TTL exceptions | Scan report and release record |
| Registry | Push/pull/retag/delete authorization separated | Registry IAM/audit |
| CI manifest gate | Positive/negative policy tests | Conftest/OPA report |
| Admission scope | Accurate resource/operation/subresource/namespace | VAP Binding/engine config |
| Image policy | Registry allowlist, digest pinning, and signature gate | Admission test results |
| Pod policy | Privileged/APE/`hostPath`/host namespaces blocked | Deny tests with exact reasons |
| Container coverage | `containers`/`initContainers`/`ephemeralContainers` evaluated | Policy test matrix |
| Namespace labels | Tenants cannot bypass selectors | RBAC/admission/audit tests |
| Exceptions | Clear scope/owner/TTL/compensating controls | Approved exception record |
| Failure behavior | Timeout/evaluation errors tested | Fail-open/closed test |
| Policy health | Controller/webhook/certs/latency healthy | Metrics/alerts/heartbeat |
| Audit | Actor/request/policy decision evidenced | API audit/admission events |
| Runtime | `imageID`/PodSpec/Node placement reconciled | Pod status/runtime evidence |
| Identity | SA/RBAC/cloud IAM least privilege | Authorization review |
| Network/storage | CNI/CSI actually enforce and match scope | Connectivity/storage tests |
| Monitoring | Runtime/FIM/host sensors and log pipeline healthy | Coverage report |
| Availability | Canary, SLO, rollback, and break-glass tested | Change record/rollback evidence |
| Privacy | Logs leak no raw tokens/secrets | Redaction tests |
| Recovery | Verified image/node sources and credential rotation plan | Runbooks/drills |

**GO only when mandatory hard gates pass and evidence is trustworthy.** A checklist filled with PASS by word-of-mouth or a Ready Pod does not prove policies enforce properly.

## 22. Integrated Scenario Exercise — Release Rejected by Admission

### 22.1. Simulated Context

A development team prepares to release a payment API service. CI built the image, generated an SBOM, and the scanner reported zero Critical CVEs per the current database. The image was pushed to an internal registry and referenced by a release tag in the manifest. When GitOps creates the Deployment, admission rejects the request.

~~~text
Release: payments-api-training-42
Namespace: payments-prod
Desired image: registry.company.invalid/payments/api:release-42
CI result: build PASS, SBOM attached, scan PASS
Signature: present, signer identity not yet verified
Provenance: builder identity missing from release record
PodSpec:
  runAsNonRoot: true
  allowPrivilegeEscalation: true
  capabilities.add: ["NET_ADMIN"]
  hostPath: absent
  automountServiceAccountToken: true
Admission:
  - image reference must be digest-pinned
  - signer identity must be approved
  - allowPrivilegeEscalation must be false
  - capabilities must drop ALL
  - token automount must be false unless approved
GitOps:
  reconciliation reports OutOfSync
~~~

### 22.2. Tasks

1. Separate known facts (build, SBOM, scan) from unknowns (signer identity, provenance, digest immutability).
2. Identify each rejecting admission rule and its violating field.
3. Explain why a scan PASS does not make a mutable image tag valid.
4. Identify who owns resolving the digest, verifying signer/provenance, and fixing Pod `securityContext`.
5. Propose changes in source/CI/manifests and pre-promotion tests.
6. Determine when an exception is needed versus when it must be NO-GO.
7. Propose post-rollout evidence proving the Pod actually runs the exact digest and policies remain enforced.

### 22.3. Guided Answers

- Build PASS/SBOM/scan PASS are build/component-layer evidence; they do not replace signer identity, provenance, or admission configuration.
- The release tag can be retagged; resolve the digest and record it in the release record. Never accept a digest merely for matching SHA-256 syntax; map it to an approved artifact.
- Signature presence is not enough: the verifier must check signer/issuer and trust roots; provenance requires builder/source/materials.
- `allowPrivilegeEscalation: true`, `NET_ADMIN`, and `automountServiceAccountToken: true` violate the baseline; the app owner must confirm whether capabilities/tokens are truly needed rather than requesting automatic exceptions.
- CI updates the manifest to an immutable digest and compliant `securityContext`, runs Conftest/VAP/Kyverno tests, and promotes via GitOps.
- If the API needs a token, create a scoped SA/RBAC and dedicated owned exception/profile; if it calls only external services, do not mount the Kubernetes API token.
- Post-deploy, verify Pod UID/`imageID`/Node, policy decision/audit, ServiceAccount/RBAC, egress, readiness, runtime monitoring, and SLOs.

### 22.4. Sample Decision Record

~~~text
CASE: PAYMENTS-ADMISSION-42
DECISION: NO_GO_PENDING_REMEDIATION
KNOWN:
  CI build completed
  SBOM and scanner output exist
  admission denied mutable image reference and Pod security fields
UNKNOWN:
  trusted signer identity
  builder provenance
  approved immutable digest
  need for NET_ADMIN and Kubernetes API token
OWNERS:
  Supply-chain: digest/signature/provenance
  App team: capability/token necessity and PodSpec
  Platform: admission policy/version/namespace scope
  Security: exception review and residual risk
NEXT:
  resolve/pin digest
  verify signer and provenance
  remove unnecessary capabilities/token
  run positive/negative CI and admission tests
  promote with reviewed GitOps change
POST-DEPLOY:
  correlate Pod imageID, release digest, audit and runtime evidence
~~~

**Scenario PASS criteria:** Learner does not weaken policies to push the release through; clearly separates build/scan/signature/provenance/Pod config; assigns proper owners; includes positive/negative tests and post-deploy verification.

## 23. Self-Assessment Questions

1. Where does admission sit in the Kubernetes API request lifecycle?
2. What is the difference between authentication, authorization, and validating admission?
3. How can a mutating webhook modify a Pod object, and at what stage must validating policies inspect it?
4. Why is server-side dry-run useful when testing admission?
5. Through which container types can a policy matching only regular containers be bypassed?
6. What does digest pinning solve, and what does it not solve?
7. Why does a registry allowlist not prove an image was signed by a trusted publisher?
8. Does VAP/CEL automatically verify Cosign signatures? Why or why not?
9. Which claims must be checked during signature/provenance verification?
10. Do SBOMs and vulnerability scans replace signatures/provenance?
11. Why does Pod Security Admission not replace image verification?
12. Which Pod security fields are commonly used to reduce privilege?
13. Why must both Pod-level and container-level `securityContext` be checked?
14. What risks can `hostPath` introduce?
15. How can a namespace selector in a VAP Binding create a coverage gap?
16. Who should hold permission to modify ValidatingAdmissionPolicy/Binding or Kyverno ClusterPolicy?
17. When is fail-closed appropriate, and what must be prepared to avoid prolonged outages?
18. When can a policy violation be handled via an exception?
19. Why does admission allow not prove the runtime filesystem remains unmodified?
20. After an admission denial, should policy or source/manifest be fixed first?
21. If an image has a valid signature from an unallowlisted signer identity, what is the decision?
22. Is a webhook timeout counted as a successful policy denial?
23. Why does Pod Ready not prove `imageID` matches an approved release digest?
24. In Lab A, why might a namespace lacking the selector label not be governed by the Binding?
25. In Lab B, does a Conftest pass block a user sending direct `kubectl` API requests?
26. In Lab C, why confirm the second digest exists before attributing verification failure to the signature?
27. Which evidence must be collected after rolling out a new policy?
28. Why should signing private keys not be stored in CI variables or repositories?

### 23.1. Suggested Answers

1. After authentication/authorization and during the admission phase before object persistence.
2. Authentication verifies principal identity; authorization decides permissions; admission evaluates the request/object against policy.
3. Mutators can inject sidecars/defaults/labels/fields; validating admission must inspect the post-mutation object and test ordering/reinvocation.
4. It traverses API validation/admission without persisting the object, making it suitable for positive/negative tests without creating workloads.
5. `initContainers` and `ephemeralContainers`; subresources creating ephemeral containers must also be governed.
6. Digest identifies OCI content; it does not prove signer, provenance, zero vulnerabilities, or runtime/node trust.
7. A registry may allow multiple publishers to push/retag; signer identity, trust roots, and registry access audits are needed.
8. No; CEL inspects object data and does not perform cryptographic verification or contact registries.
9. Digest, signer/issuer, trust root, source repo/commit, builder identity, materials, and policy-required predicate claims.
10. No; SBOMs/scans describe components/vulnerabilities, whereas signatures/provenance verify origin and integrity.
11. PSA enforces only Pod Security Standards; it does not inspect OCI signers, SBOMs, CI provenance, or general IAM/network controls.
12. `runAsNonRoot`, `allowPrivilegeEscalation`, `privileged`, capabilities, seccomp, `readOnlyRootFilesystem`, host namespaces/mounts.
13. Container-level fields can override Pod-level defaults; init/ephemeral containers can also introduce bypass paths.
14. Reading/writing host files, container runtime sockets, credentials/config, or impacting the Node.
15. Namespaces not matching the label selector escape binding; namespace creation and labels must be protected.
16. Platform/security policy owners under RBAC and separation of duties; app developers do not self-administer cluster-wide trust.
17. Critical hard gates require fail-closed; prepare HA, timeouts, secure caching, SLOs, canaries, rollbacks, and audited break-glass paths.
18. Only when policy allows, with narrow scope, independent owner/reviewer, justification, TTL, compensating controls, and an exit plan.
19. Admission does not monitor processes/filesystems/volumes/hosts after container start; runtime/FIM/host telemetry are required.
20. Fix source/build/manifest or artifact to meet policy; modify policy only when the policy itself is flawed, via review/testing/approval.
21. Deny/NO-GO; mathematical signature validity is insufficient when the identity is untrusted.
22. No; that is an infrastructure failure, handled per `failurePolicy` and the availability plan.
23. Ready is an operational status; Pod `imageID`/platform manifests must be correlated with release digests and verifier reports.
24. Binding selectors match only labeled namespaces; without a match, the policy is not applied.
25. No; users can bypass CI and call the API directly; admission must enforce in-cluster.
26. If the digest does not exist or the registry times out, verification failure does not prove a signature mismatch; rule out pull/availability errors first.
27. Policy version, positive/negative test results, binding scope, denied request evidence, PodSpec/`imageID`/Node, audit/runtime health.
28. Key compromise lets attackers sign forged artifacts; use key management, short-lived identities, isolation, and rotation.

## 24. References

### Kubernetes Admission and Pod Security

- [Kubernetes — Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission stages and controllers.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): VAP/CEL API, Binding, `failurePolicy`, and `validationActions`.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Privileged, Baseline, Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): namespace enforce/warn/audit labels.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, capabilities, seccomp, privilege escalation.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/ClusterRole and policy governance permissions.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API request identity/action evidence.

### Image Supply Chain and Policy Engines

- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifests, indexes, and digests.
- [Sigstore Cosign — Verification](https://docs.sigstore.dev/cosign/verifying/verify/): verifying signatures and identities.
- [Sigstore Cosign — Signing](https://docs.sigstore.dev/cosign/signing/signing_with_containers/): signing OCI container images.
- [SLSA Specification](https://slsa.dev/spec/): build provenance and supply-chain security.
- [Kyverno — Verify Images](https://kyverno.io/docs/policy-types/cluster-policy/verify-images/): verifying image signatures/attestations during admission.
- [OPA — Rego Policy Language](https://www.openpolicyagent.org/docs/policy-language): policy-as-code.
- [Conftest Documentation](https://www.conftest.dev/): checking manifests prior to deployment.
- [kind Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): local Kubernetes cluster for labs.

### Security Engineering and Operations

- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image, registry, orchestrator, container, and host risks.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): secure build/release practices.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): incident handling and recovery.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Kubernetes hardening.

**Practical application:** Cross-check Kubernetes, Kyverno, Cosign, OPA, Conftest, CRI, registry, CNI/CSI, and cloud provider versions before deployment. Policy samples in this lesson are designed for learning and review; run validation on the exact cluster version, and test webhook availability, admission scope, and rollbacks before production. Never treat unexecuted commands as proof that infrastructure is compliant.

---

**Core takeaway:** An admission policy is a **request checkpoint before workload creation**, not proof that the entire runtime is secure. A complete DevSecOps chain must verify **registry/digest, signature and provenance via the right verifier, SBOM/vulnerability gates, post-mutation Pod configuration, namespace scope, and policy health**. Positive/negative tests must prove valid requests are accepted and violating requests are blocked for the right reason; RBAC errors, timeouts, or policy evaluation errors never count as `PASS`. Post-admission, continue verifying `imageID`, Node/identity/network/storage, runtime monitoring, and readiness. Protecting policy objects, signing keys, namespace labels, and exceptions is just as critical as protecting workloads. Promote only when hard gates have evidence and recovery/rollback paths are proven.
