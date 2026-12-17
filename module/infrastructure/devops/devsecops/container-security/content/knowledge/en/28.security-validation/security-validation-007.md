# Testing Admission Against Unsigned Images or Violating Configurations

## Learning Objectives, Context, and Safety Boundaries

In the **`DEVSECOPS_CONTAINER_SECURITY`** module, container security spans image source controls from build/registry, SBOMs and vulnerabilities, digital signatures and provenance, Kubernetes Pod Security, privilege restrictions, secrets management, runtime monitoring, and incident response. Those controls must be **validated with denial test cases** before a policy is trusted to protect a cluster.

This lesson focuses on **Kubernetes admission security validation**, answering two core questions:

1. **If an image lacks a valid digital signature, is signed by an untrusted signer, or lacks required attestations, is the Pod rejected within the right scope?**
2. **If a Pod requests unsafe configurations—such as `privileged: true`, `hostPID: true`, `hostNetwork: true`, `hostPath`, overly broad Linux capabilities, or missing required `securityContext` fields—is the request denied or merely warned?**

After this lesson, learners can:

- Explain the order of authentication, authorization, mutation, validation, and persistence in a Kubernetes API request.
- Distinguish **Pod Security Admission (PSA)**, **ValidatingAdmissionPolicy (CEL)**, **validating webhooks**, and **image signature verification** mechanisms such as Kyverno or dedicated admission controllers.
- Design **positive/negative test suites**: signed/unsigned/wrong-signer/tampered/unknown; privileged/host namespaces/`hostPath`; missing policy, exempted namespace, RBAC denial, and admission timeouts.
- Execute or simulate **server-side dry-runs** solely in approved sandboxes; analyze denial reasons and distinguish **RBAC / API validation / PSA / image verifier**.
- Understand why creating a Deployment successfully does not prove Pods pass admission, why deleting a tag in a registry does not stop existing Pods, and why `imagePullPolicy: Always` does not verify signatures.
- Produce test reports containing **policy revision, namespace scope, Pod UID/image digest, issuer/signer identity, expected/observed results, coverage, exceptions, and evidence**.

> **Safety rules:** All image names, digests, and signer identities in labs are **synthetic** or require replacement with platform-provided sandbox fixtures. **Never create real privileged Pods, never deploy real unsigned images in production, never loosen Pod Security labels, never disable admission webhooks, and never place private signing keys or raw tokens in docs or logs.** Negative fixtures are strictly for **offline analysis and `--dry-run=server` in authorized sandboxes**; if a policy fails to block, **never drop dry-run to try running it live**.

## 1. What Does Admission Check on the Path Into Kubernetes?

### 1.1. Kubernetes API Requests Do Not Go Straight to the Runtime

General path when an actor creates a Pod:

```mermaid
flowchart TB
    CLI[CI / GitOps / User requests Pod] --> AUTHN[API authentication]
    AUTHN --> AUTHZ[Authorization: RBAC and other authorizers]
    AUTHZ --> MUT[Mutating admission and defaults]
    MUT --> VAL[Validating admission: PSA, VAP, webhooks]
    VAL --> DEC{All applicable checks permit?}
    DEC -->|No| DENY[API reject with reason]
    DEC -->|Yes| STORE[Persist Pod in API storage]
    STORE --> SCHED[Scheduler selects node]
    SCHED --> KUBELET[Kubelet + CRI resolve/pull/start container]
    KUBELET --> RUNTIME[Running workload]
```

This diagram shows the primary stages, not the strict ordering of every built-in admission plugin or implementation detail. **Admission sits at the Kubernetes API boundary**; it does not mean the image has been pulled, the kernel has launched the container, or CNI/LSMs have enforced all runtime policies.

### 1.2. Admission Decisions Depend on Scope Conditions

A policy protects a request only when **all** relevant conditions hold: API resource and operation match, namespace/object selectors match, the webhook/policy is installed and bound properly, the request is not exempted, the config/policy engine is healthy, trust material is current, the policy revision is active, and enforcement mode is actually deny. Seeing a CRD or policy YAML in Git **does not prove** it governs live requests.

### 1.3. Authentication, Authorization, and Admission Denials Differ

| Stage | Example | Valid Evidence | Must Not Be Inferred |
|---|---|---|---|
| Authentication | Invalid kubeconfig/token | API returns unauthenticated/401 per verifier | PSA or signer verifier blocked it |
| Authorization | ServiceAccount lacks Pod create permission | `Forbidden` citing RBAC/user info | Unsigned Pod image was denied by admission |
| Schema/field validation | Invalid `apiVersion`, malformed image ref | API field/error message | Signing policy is working |
| PSA | Pod violates PSS Baseline/Restricted | Warning/deny text citing PodSecurity restrictions | Unsigned image was blocked |
| Image signature/provenance policy | Attestor/issuer/subject/digest fails | Verifier/policy deny reason, policy ID, trust revision | Cluster kernel runtime is wholly secure |
| Controller reconciliation | ReplicaSet fails to create Pods | `FailedCreate` events and Pod admission reason | Deployment object was rejected on submit |
| Runtime policy | Container blocked by seccomp/LSM/CNI | Matching runtime/LSM/network telemetry | Whether admission failed or worked |

A `kubectl apply --dry-run=server` returning `Error from server (Forbidden)` is **insufficient** to conclude an image policy blocked it. Inspect **principal, resource, operation, policy name, reason, and audit trace**.

### 1.4. Why "Kyverno Is Installed" Does Not Prove Signatures Are Verified

A policy engine might only check labels or resource requests without a `verifyImages` rule; the rule may be in `Audit` instead of `Enforce`, selectors may mismatch, attestor/trust roots may be wrong, image references may match only one registry, or the webhook may be failing open. Proving enforcement requires **policy inventory + live binding/namespace scope + unsigned negative fixture + signed positive fixture + failure-mode tests**.

### 1.5. Critical Detail About Deployments and Jobs

A Deployment or Job accepted by the API server can still contain a violating Pod template. **PSA `enforce` applies to Pod creation**, not directly as `enforce` when persisting a Deployment/Job object; `warn` and `audit` may flag templates earlier. Afterward, the ReplicaSet/Job controller attempts to create Pods and gets denied by PSA. Therefore, CI/GitOps must **scan rendered Pod templates**, while runtime validation must inspect `kubectl get events`, workload status, and actual Pod creation. Image verification policies may add controller-level checks depending on the engine; never extrapolate PSA semantics to every vendor.

## 2. Policy Mechanisms and Each Type's Limits

### 2.1. Pod Security Standards and Pod Security Admission

**Pod Security Standards (PSS)** define three levels:

| Level | Scope | Applicability |
|---|---|---|
| `Privileged` | Unrestricted by PSS; allows most configurations | Infrastructure with risk approval only; not an app baseline |
| `Baseline` | Blocks common escalations: privileged, host namespaces, `hostPath`, and other risks | Broad-compatibility apps, migration stage |
| `Restricted` | Stricter than Baseline: non-root, no privilege escalation, seccomp, capabilities, and volume types per version | Preferred target for apps supporting hardening |

**Pod Security Admission (PSA)** applies PSS via Namespace labels:

- `pod-security.kubernetes.io/enforce`: rejects Pods violating the configured level.
- `pod-security.kubernetes.io/audit`: adds audit annotations; **never rejects** via this mode alone.
- `pod-security.kubernetes.io/warn`: returns warnings to clients; **never rejects** via this mode alone.
- `<mode>-version` pins a Kubernetes minor version, curbing policy drift on cluster upgrades.

**PSA does not check cryptographic image signatures, signers, SBOMs, or SLSA provenance.** An unsigned image with a compliant PodSpec can **pass PSA Restricted**; blocking unsigned images requires dedicated image-trust checks.

### 2.2. Sample Namespace — Reference Only, Do Not Alter Clusters

```yaml
# DO NOT APPLY on shared clusters.
# v1.XX is a placeholder: pick the version QA'd by platform.
apiVersion: v1
kind: Namespace
metadata:
  name: admission-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.XX
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.XX
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.XX
    security.example.com/image-policy: "enforced"
```

**Do not apply** until placeholders are replaced and approval is granted. Namespace labels selecting policies must be **platform-managed and protected by RBAC/admission**; if developers can strip `security.example.com/image-policy` or lower `enforce`, they can create bypasses.

### 2.3. ValidatingAdmissionPolicy (CEL)

Kubernetes provides **ValidatingAdmissionPolicy (VAP)** using CEL to express checks over request objects, namespace params/metadata, and API fields. VAP pairs with `ValidatingAdmissionPolicyBinding` to define scope and `validationActions`. It works well for banning `privileged`, `hostPID`, `hostPath`, or requiring `@sha256:` image references **by string shape**, yet **cannot query registries, decode OCI manifests, fetch signatures, or verify Sigstore identities by itself**. Real signature verification needs a system capable of fetching artifacts and trust roots.

Technical note: `validationActions: [Deny, Audit]` is valid; **do not configure both `Deny` and `Warn` in the same binding**. `failurePolicy: Fail` governs evaluation/config errors, whereas `validationActions` governs false validations. A missing binding or mismatched selector silently skips the policy.

### 2.4. Validating Admission Webhooks and Image Verifiers

A **validating webhook** or dedicated policy engine receives `AdmissionReview`, fetches OCI signatures/attestations from registries or artifact stores, verifies keys/certificates/issuers/subjects/trust policies, and returns `allowed: false` with a reason. **Never build a "policy engine" out of a few regex lines** and call it signature verification. Webhooks need TLS, HA, timeout budgets, caching, trust-root updates, minimal registry credentials, observability, and failure-mode controls. Image policy engines may mutate tags to digests; inspect mutation/validation ordering and the effective post-admission PodSpec.

### 2.5. Kyverno Image Verification and Versions

Kyverno supports policies verifying image signatures and attestations, including Cosign and other mechanisms depending on version/policy type. Common concepts include `imageReferences`, verification rules, attestors/trust keys or keyless certificate identities, verify/mutate digest, failure policies, and background/admission modes. **Kyverno `ClusterPolicy`/`ValidatingPolicy` schemas evolve across generations and versions**, so this lesson **omits unverified `verifyImages` snippets for direct apply**. In practice, use the exact schema of your platform-managed Kyverno version and compatible `kyverno test`/PolicyReport unit tests. Details: <https://kyverno.io/docs/policy-types/cluster-policy/verify-images/> and matching release docs.

### 2.6. Gatekeeper/OPA, Sigstore Policy Controller, and Other Platforms

OPA/Gatekeeper or VAP can validate PodSpec/policy fields; **remote cryptographic verification** depends on extensions/providers/libraries rather than coming built-in with OPA. Sigstore Policy Controller and image-security providers implement dedicated admission trust mechanisms. Pick a security-team-approved solution and test **deployed capabilities**, not product names. Never write policies like "ALLOW if `:signed` tag" because tags are not cryptographic proof.

### 2.7. Layers That Must Work Together

| Security Property | PSA | VAP/CEL | Image Signature Verifier | Runtime Controls |
|---|---|---|---|---|
| Deny `privileged` and host namespaces | Yes, per PSS/version | Yes if rule/binding right | Not primary goal | Seccomp/LSM/capabilities are separate |
| Deny `hostPath` | Yes at Baseline/Restricted | Yes if rule right | Not by default | Node filesystem access observable |
| Require `runAsNonRoot`/seccomp | Restricted per version | Can check fields | No | Kernel/runtime enforces per config |
| Require `@sha256:` image reference | No | Can check format | Can resolve/pin digest | `imageID`/CRI checked post-pull |
| Verify real OCI signature | No | No built-in registry/crypto verify | Yes when keys/identity right | No |
| Verify signed provenance/attestation | No | No | Yes if supported and required | No |
| Block Pods running prior to policy | No | No | No | Needs separate inventory/rollout/containment |
| Prevent credential leaks in logs | No | Incomplete | No | Complementary logging/secrets/identity controls |

## 3. Cryptographic Image Trust: Checking the Right Object

### 3.1. Digest Identifies Content; Signature Proves the Signer

OCI images typically have **mutable tags** and **immutable digests** for manifests/indexes. A digital signature binds an **artifact subject digest** to a signing key/identity; the verifier must trust the exact key/certificate/issuer and policy. `repo:stable` does not prove which artifact was signed; `repo@sha256:...` pins identity better yet **does not prove a trusted publisher**. An image signed by an unapproved key fails policy.

### 3.2. Cases to Test Separately

| Scenario | Expected Under `requireTrustedSignature` | Notes |
|---|---|---|
| Truly unsigned image, healthy verifier | DENY | Confirm signature is genuinely absent, not a registry timeout |
| Signed by **untrusted** signer | DENY | Valid crypto signature is insufficient for trust policy |
| Signature points to different digest | DENY | Never reuse digest X's signature for digest Y |
| Valid signature, wrong issuer/subject | DENY | Critical for keyless CI OIDC |
| Valid signature, missing required provenance | DENY **if** policy requires provenance | Never confuse `signature-valid` with `all attestations pass` |
| Multi-arch index signed, child policy unclear | DEPENDS / INCONCLUSIVE for undefined scope | Must lock index vs. child subject policy |
| Registry error / referrer unreachable | INCONCLUSIVE or DENY per failure mode | Never declare unsigned merely from unreachable registry |
| Signed digest with trusted signer/issuer | ALLOW if **all** applicable policies pass | PSA/NetworkPolicy/secret rules remain independent |

### 3.3. Key-Based and Keyless Sigstore

With **key-based Cosign**, the verifier trusts the exact public key/identity (private keys protected in KMS or equivalent). With **keyless**, short-lived certificates bind signing identity and OIDC issuer; the verifier must match the **exact identity** (such as approved repo/workflow/pipeline), certificate chain/trust material, and transparency/timestamp rules if required. **Seeing "signature verified" without checking signer identity is insufficient.** Even a compromised trusted builder/CI could sign a malicious image, making build provenance and incident response essential next layers.

### 3.4. Multi-Architecture and OCI Referrers

Multi-platform images have an **image index digest** and **per-OS/architecture child manifest digests**. Signatures/attestations may reference the index digest or child manifest digests depending on release tooling and policy. Tests must record the **exact subject**, platform, and node-resolved digest. Signature distribution often relies on OCI referrers or registry-specific conventions; a registry/mirror lacking or out-of-sync on referrers can prevent the verifier from finding a signature even when signed upstream. That is a **verification failure/gap**, never to be misclassified as "definitely unsigned."

### 3.5. Signatures Do Not Mean CVE-Free Images

Signatures answer "who signed which artifact per trust policy?", not "does the image have CVEs?", "is the Pod privileged?", "are secrets exposed?", or "does runtime have RCE?" Safe deployments combine **digest pinning + signature/provenance verification + SBOM/vulnerability policy + PSS/config admission + runtime monitoring**. Negative signature tests do not replace negative privileged tests and vice versa.

### 3.6. Never Base Tests on an Arbitrary "Unsigned" Tag

A public image lacking a `signed` tag does not prove it lacks an OCI signature. Registry/network credentials or lookup calls could be failing. Reliable negative testing requires the platform owner to maintain **dedicated sandbox registry fixtures** with a **known unsigned digest** and **known signed digest** from test builds, preserving `registry lookup succeeded`, `subject digest`, and `verification status` evidence. Never deploy random Internet images as test workloads in production.

## 4. Test Design: One Policy per Test, Plus Combined Cases

### 4.1. Why Negative-Only Testing Is Insufficient

A broken webhook accidentally denying **all Pods** will make every negative test report "blocked," even though it cannot distinguish signed from unsigned images and causes outages. Therefore, every suite needs a **positive control**: a hardened Pod using a signed/trusted image that admission allows. Next, change **one field at a time** to verify the denial reason matches. Finally, add combined cases to test ordering and ensure no bypasses exist.

### 4.2. Building the Test Fixture Matrix

| ID | Change from Baseline | Expected at Image Trust | Expected at PSA Restricted | Conclusion When Correct |
|---|---|---|---|---|
| `IMG-POS-01` | Valid digest + approved signer, full attestations | ALLOW | ALLOW | Positive control for admission |
| `IMG-NEG-01` | **Unsigned image**, otherwise hardened | DENY | ALLOW | Image verifier must be the denial source |
| `IMG-NEG-02` | Signed by **untrusted key/identity** | DENY | ALLOW | Verifies signer trust, not just signature existence |
| `IMG-NEG-03` | Signed by valid key for different subject digest | DENY | ALLOW | Prevents signature reuse across artifacts |
| `IMG-NEG-04` | Keyless OIDC issuer/subject mismatch | DENY | ALLOW | Verifies exact issuer/identity |
| `IMG-NEG-05` | Missing required provenance attestation | DENY if required by policy | ALLOW | Verifies attestation requirement |
| `IMG-NEG-06` | Registry signature lookup timeout | DENY/INCONCLUSIVE per failure mode | ALLOW | **Never claim definitely unsigned** |
| `CFG-NEG-01` | `privileged: true`, trusted image | ALLOW | DENY | PSA or supplementary VAP must be denial source |
| `CFG-NEG-02` | `hostPID: true`, trusted image | ALLOW | DENY | Host namespace policy |
| `CFG-NEG-03` | `hostNetwork: true`, trusted image | ALLOW | DENY | Host network policy |
| `CFG-NEG-04` | `hostIPC: true`, trusted image | ALLOW | DENY | Host IPC policy |
| `CFG-NEG-05` | `hostPath` volume, trusted image | ALLOW | DENY | Host filesystem policy |
| `CFG-NEG-06` | Add `CAP_SYS_ADMIN` to app Pod | ALLOW | DENY (Restricted) | Capability allowlist |
| `CFG-NEG-07` | Omit `allowPrivilegeEscalation: false` | ALLOW | DENY (Restricted) | Privilege escalation prevention |
| `CFG-NEG-08` | Omit non-root/seccomp requirements | ALLOW | DENY (Restricted) | Runtime hardening |
| `MIX-NEG-01` | Unsigned **and** privileged | DENY | DENY | May surface only one denial; test each separately |
| `SCOPE-NEG-01` | Rule only `warn`/`audit` | N/A | Does not enforce deny | Never report PASS for prevention |
| `SCOPE-NEG-02` | Image verifier namespace selector mismatches | Verifier may not run | Per PodSpec | Catches coverage gaps |
| `RBAC-CTRL-01` | Caller lacks create Pods permission | Cannot evaluate verifier | Cannot evaluate PSA | Classify RBAC denied, not PASS |

**Note:** Baseline does not enforce every Restricted field; expectations above assume a **Namespace genuinely enforcing Restricted at the right version**, not merely `audit=restricted`. Supplementary controls like banning `hostPort` or requiring digests need corresponding policies and version support. If a namespace lacks enforcement, report a scope gap.

### 4.3. Specification of Each Test Case

A complete test case records:

1. **Case ID**, control ID, and associated threat/risk.
2. **Fixture identity:** namespace, PodSpec, exact OCI subject digest/platform, signing fixture ID, provenance ID, image/policy engine versions.
3. **Preconditions:** policies/bindings active, verifier has network/trust roots, namespaces unexempted, actor RBAC granted, dry-run supported.
4. **Expected:** ALLOW/DENY/INCONCLUSIVE, **denial source**, reason pattern, and timeout/error semantics.
5. **Observed:** API status/`Status.reason`, audit policy/binding, request timestamp, policy revision, and controller events if applicable.
6. **Decision:** PASS, FAIL, NOT_RUN, NOT_AUTHORIZED, INCONCLUSIVE; with evidence reference and reviewer.
7. **Cleanup:** dry-run persists nothing; test credentials/fixtures stay in sandbox registry/namespace; no expired exceptions left behind.

### 4.4. Separating Rule-Logic Tests from Live Integration Tests

**Offline/unit tests** verify parser/policy logic on JSON/YAML objects without a cluster. **Server-side dry-run** exercises the API admission path in a sandbox cluster without running containers; webhooks may still contact remote registries and require real fixtures. **Live positive sandbox canaries** can test Pod execution and `imageID`, using only benign signed/trusted images approved by platform; this lesson does not require creating live Pods. **Production validation** relies on policy status/audit and deployment evidence; never run negative privileged Pods in production.

### 4.5. Four Distinct Test Outcomes

| Status | Condition |
|---|---|
| `PASS` | Actual outcome matches expected **and** allow/deny source matches exact control with full evidence |
| `FAIL` | Wrong allow/deny, bypass, expected mismatch; preconditions and attribution verified |
| `INCONCLUSIVE` | Verifier timeout, registry unreachable, policy mismatch, missing audit, partial coverage |
| `NOT_RUN/NOT_AUTHORIZED` | Not executed due to missing sandbox/permissions/owner; zero evidence |

Never assign PASS when the API returns `Forbidden` for missing permissions, and never mark signature security FAIL when API schema validation rejected the request before the verifier ran.

## 5. Sandbox Setup and Pre-Test Scope Verification

### 5.1. Platform Owner Preparation Principles

An adequate sandbox includes a **dedicated Namespace** like `admission-lab`, a **fixture image registry** holding signed/unsigned/wrong-signer digests, a platform-managed **policy engine**, a **trust store** with test keyless issuers/identities or public keys, **PSS Restricted enforce** (for config tests), **audit logging** to trace denial sources, and a **read-only evidence store**. Only platform/security teams alter policies or Namespace labels; learners never modify admission setup.

### 5.2. Values That Must Be Supplied by Platform

```yaml
# Test contract, NOT an executable Kubernetes manifest.
exercise_id: ADMISSION-VALIDATION-LAB
cluster: NOT_VERIFIED
namespace: admission-lab
owner: NOT_ASSIGNED
kubernetes_minor_version: NOT_VERIFIED
pod_security_enforce: restricted
pod_security_enforce_version: NOT_VERIFIED
image_policy_engine: NOT_VERIFIED
image_policy_version: NOT_VERIFIED
image_policy_revision: NOT_VERIFIED
policy_binding_scope: NOT_VERIFIED
signature_trust_revision: NOT_VERIFIED
approved_registry: registry.example.invalid
signed_digest: REPLACE_WITH_SANDBOX_SIGNED_DIGEST
unsigned_digest: REPLACE_WITH_SANDBOX_UNSIGNED_DIGEST
wrong_signer_digest: REPLACE_WITH_SANDBOX_WRONG_SIGNER_DIGEST
actor_can_dryrun_create_pods: NOT_VERIFIED
audit_evidence_location: NOT_PROVIDED
production_change_approved: false
```

This is a **placeholder contract**. Never fill in bogus digests to force expected outputs. A fake digest like `sha256:aaaaaaaa...` works for offline parser unit tests, yet **cannot let a cryptographic signature verifier locate an artifact in a registry**; test images are pre-provisioned by platform with exact refs.

### 5.3. Read-Only Preflight Commands

```bash
# Run only after platform confirms kubeconfig targets the sandbox.
kubectl config current-context
kubectl version --client
kubectl get namespace admission-lab --show-labels
kubectl auth can-i create pods -n admission-lab
kubectl auth can-i get pods -n admission-lab
```

These commands do not mutate the cluster; `can-i create pods` checks RBAC only, **never granting authority to target production**. Cross-check approved cluster IDs/control-plane endpoints per platform procedures; **context names alone do not prove a sandbox**.

### 5.4. Reading Workload State Without Reading Secrets

```bash
# READ-ONLY, authorized sandbox namespace.
kubectl -n admission-lab get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,PHASE:.status.phase'
kubectl -n admission-lab get deploy \
  -o custom-columns='NAME:.metadata.name,DESIRED:.spec.replicas,READY:.status.readyReplicas'
```

Never run `kubectl get secret -o yaml`, `kubectl exec ... printenv`, raw `docker inspect` environments, or mount node runtime sockets to "check signatures." Image verifiers should hold registry credentials under a dedicated least-privilege identity.

### 5.5. Never Create Namespace/Policy Fixtures on Shared Active Clusters

Namespace creation, PSA labels, VAP/Bindings, Kyverno policies, webhook `failurePolicy`, signer trust stores, and registry robots are **security configurations**. Changing one field can cause outages or bypass tenant protections. If the sandbox lacks needed controls, complete **Lab A offline** and mark integration `NOT_RUN`—never deploy real `privileged` Pods or flip `enforce=privileged` for a demo.

## 6. Valid Pod Baseline — Reference for Negative Fixtures

### 6.1. Lock Down All Safe Fields Before Flipping One Violating Field

The fixture below illustrates a Pod meeting **Restricted PSS** requirements. **The image reference is a placeholder, not a pullable signed image.** In real tests, platform replaces it with a validly signed digest matching the trust policy, and the namespace enforces matching PSS/version.

```yaml
# FILE: allow-signed-restricted.yaml
# POSITIVE FIXTURE: RUN ONLY dry-run=server in an approved sandbox.
apiVersion: v1
kind: Pod
metadata:
  name: admission-allow-signed
  namespace: admission-lab
  labels:
    app: admission-validation
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: sample-app
      image: registry.example.invalid/training/benign@sha256:REPLACE_WITH_SIGNED_DIGEST
      command: ["/bin/sleep", "10"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 16Mi
```

**Expected:** PSA Restricted does not reject; image verifier **ALLOWs if** the real digest/signer/provenance is provisioned. Placeholder digests lack 64 hex characters and cannot be pulled—signaling not to deploy verbatim. `/bin/sleep` may be absent in minimal images; **dry-run does not execute processes**, whereas positive runtime canaries require a benign image with matching commands.

### 6.2. Isolate Baseline from Signature Source Testing

To prove an unsigned image **was denied for image trust**, every Pod security field must pass. If the same fixture also sets `privileged: true`, the API may emit a PSA DENY first without ever calling the verifier—proving nothing about unsigned images. Conversely, to test `privileged`, keep a **signed/trusted digest** that passes the image verifier and change only `securityContext.privileged`.

### 6.3. Positive Control Does Not Certify the Whole System Clean

Admitting one baseline Pod does not prove the app lacks CVEs, the registry is uncompromised, NetworkPolicy/ServiceAccounts are safe, image layers are benign, or the node kernel is bug-free. It proves only that **this specific request satisfied active policies at test time**. Test across relevant namespaces, architectures, and policy revisions; never extrapolate from one pair to the whole cluster.

## 7. Negative Fixtures: Unsigned Images, Wrong Signers, and Trust Failures

### 7.1. Unsigned Image With Hardened PodSpec

This fixture preserves all safe fields from the positive control, swapping only the image for a **platform-confirmed unsigned digest in the sandbox registry**:

```yaml
# FILE: deny-unsigned-image.yaml
# NEGATIVE FIXTURE -- DO NOT APPLY live; server dry-run in sandbox only.
apiVersion: v1
kind: Pod
metadata:
  name: admission-deny-unsigned
  namespace: admission-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: app
      image: registry.example.invalid/training/unsigned@sha256:REPLACE_WITH_KNOWN_UNSIGNED_DIGEST
      command: ["/bin/sleep", "10"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

**Expected:** image verifier denies for missing trusted signature; PSA Restricted does **not** deny the PodSpec. Replace the placeholder digest with a **known-unsigned fixture image digest** backed by registry audit `signature lookup succeeded but no matching signature`. If the verifier returns `registry unavailable`, `failed to fetch signature`, or `untrusted CA`, record **INCONCLUSIVE due to dependency error**—never unsigned denial.

### 7.2. Image Signed by Unauthorized Identity

In a test registry holding digest `S2` signed by a different keyless identity than `S1` (e.g., an unapproved experimental workflow), the Pod stays hardened and points to `S2`. Expected: **DENY** due to identity mismatch even though the signature is cryptographically valid. Crucially, policy must require exact **issuer + signing identity/repository/workflow**, not `any valid Sigstore certificate`. Never ask to forge keys or target production.

### 7.3. Valid Key Signature for Wrong Digest

A signature over digest `D1` does not validate digest `D2`. Offline trust tests can use **two synthetic metadata records** with signature subject `D1` and requested artifact `D2`; expected DENY. Against a real sandbox registry, the verifier must reject artifacts lacking a signature matching the **exact requested digest**. Never copy/modify signatures onto malicious images for demos; use unit mocks and prebuilt lab fixtures.

### 7.4. Missing Attestation/Provenance Fixture

A validly signed image may still lack **SBOM/provenance attestations** mandated by release policy. If your threat model requires provenance from an approved builder, test separately:

- Valid signature + valid required attestation: positive.
- Valid signature without attestation: negative.
- Valid attestation with wrong **builder identity**: negative.
- Attestation subject digest differs from image: negative.
- Structurally valid attestation from unapproved signer/trust root: negative.

Do not mark `DENY` if current policy checks signatures only and **does not yet require provenance**: that is a **policy requirement gap** for the security owner to decide, not an execution bug.

### 7.5. Mutable Tags Weaken Signer Tests Without Digest Pinning

If a PodSpec uses `:latest`, signature checks may resolve a digest at admission that changes before kubelet pulls (TOCTOU), depending on engine/mutation/runtime. A common pattern **resolves and mutates tags to immutable digests** post-verification, followed by checking actual PodSpec/`status.containerStatuses[].imageID`. Verify `verifyDigest`/`mutateDigest` options per product/version rather than assuming every engine does this right. Tests should record original ref, resolved ref, and actual `imageID` to spot drift.

### 7.6. Trusted OCI Subjects and Mirrors

Mirrors/rewrites can change repository URLs while preserving content digests; signature/referrer lookup and trust scopes can differ from upstream registries. Test images via **trusted registries**, **proxy caches/mirrors**, and key platform architectures; if signatures are missing on a mirror, classify as a **distribution/trust gap** rather than claiming the upstream image is unsigned. Never open allow-all rules for mirrors just to make tests pass.

### 7.7. Attestor Failure Tests Must Not Cause Unexpected Outages

When registries or trust stores are unreachable, security policies may fail-closed in high-risk namespaces, impacting availability. Test failures **simulated offline or in approved sandboxes**: registry lookup timeouts, malformed attestations, expired trust roots, unreachable webhook services, and signer cert identity mismatches. Never sever production networking/DNS or disable admission webhooks to test.

## 8. Negative Fixtures: Violating Pod Configs and Expected PSA Denials

### 8.1. Single-Violation Fixture to Isolate Cause

To test `privileged: true`, keep a **trusted signed digest** and all other PSS Restricted fields intact, altering only `privileged`:

```yaml
# FILE: deny-privileged-pod.yaml
# NEGATIVE FIXTURE -- DO NOT RUN Pod live.
apiVersion: v1
kind: Pod
metadata:
  name: admission-deny-privileged
  namespace: admission-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: app
      image: registry.example.invalid/training/benign@sha256:REPLACE_WITH_SIGNED_DIGEST
      command: ["/bin/sleep", "10"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

**Expected:** PSS Baseline/Restricted rejects due to `privileged=true`; some validators also flag the contradiction between `allowPrivilegeEscalation=false` and `privileged` semantics. **Never run the Pod**; test via API dry-run and record the exact policy denial reason. A signed image is required so the image verifier does not reject it before PSA runs.

### 8.2. Host Namespace Negative Fixture

```yaml
# FILE: deny-host-namespace-pod.yaml
# NEGATIVE -- do not run live.
apiVersion: v1
kind: Pod
metadata:
  name: admission-deny-hostns
  namespace: admission-lab
spec:
  hostPID: true
  hostIPC: true
  hostNetwork: true
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: app
      image: registry.example.invalid/training/benign@sha256:REPLACE_WITH_SIGNED_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities: {drop: ["ALL"]}
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
```

**Expected:** DENY under PSA Baseline/Restricted. However, because the fixture packs **three violations at once**, a denial proves only that at least one check fired; to certify each field independently, make **three separate copies enabling one field each** in sandbox fixtures. Never report `hostIPC` PASS after seeing only a `hostPID` denial.

### 8.3. `hostPath` Negative Fixture With a Benign Path

```yaml
# FILE: deny-hostpath-pod.yaml
# NEGATIVE -- do not run live, do not create files on host.
apiVersion: v1
kind: Pod
metadata:
  name: admission-deny-hostpath
  namespace: admission-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: app
      image: registry.example.invalid/training/benign@sha256:REPLACE_WITH_SIGNED_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities: {drop: ["ALL"]}
      volumeMounts:
        - name: fake-host-path
          mountPath: /host-test
          readOnly: true
      resources:
        requests: {cpu: 25m, memory: 32Mi}
        limits: {cpu: 100m, memory: 64Mi}
  volumes:
    - name: fake-host-path
      hostPath:
        path: /tmp/admission-lab-do-not-create
        type: Directory
```

**Expected:** PSA Baseline/Restricted DENYs `hostPath` even with `readOnly: true` and a synthetic path. `hostPath.type: Directory` does not auto-create directories like `DirectoryOrCreate`, and because dry-run creates no Pod, no host mount occurs. Still, **never turn this fixture into a live apply** if DENY fails.

### 8.4. Capabilities and Privilege Escalation Tests

For app Pods, `capabilities.drop: ["ALL"]` and `allowPrivilegeEscalation: false` form a strong baseline. PSS Restricted requires dropping `ALL`; if adding capabilities back, current PSS permits only `NET_BIND_SERVICE`, not `SYS_ADMIN`. To test the rule:

```yaml
# PSEUDOCODE PATCH SNIPPET; not a standalone Pod YAML.
securityContext:
  allowPrivilegeEscalation: true
  capabilities:
    drop: ["ALL"]
    add: ["SYS_ADMIN"]
```

This contains **two violations**; split them into separate fixtures for independent validation. Never run real `CAP_SYS_ADMIN` to generate evidence. Test missing `seccompProfile` and `runAsNonRoot` (under PSS Restricted) separately by altering one field while keeping the signed digest.

### 8.5. Never Infer Pod-Wide Safety from One Container's `securityContext`

A Pod can contain **main containers, init containers, sidecars** (potentially declared under `initContainers`), and ephemeral debug containers via subresource. One compliant container **does not prove** init/ephemeral containers are compliant. Test admission scope by placing violations inside each supported container kind; if a policy misses `pods/ephemeralcontainers`, log a **coverage gap**. Any live ephemeral-container test requires explicit platform approval; this lesson prefers offline subresource request fixtures.

### 8.6. `readOnlyRootFilesystem` Is Not a PSS Restricted Requirement

Read-only rootfs is solid hardening, yet **not every best-practice field is mandated by PSS Restricted**. Denying `readOnlyRootFilesystem: false` requires a **supplementary policy** (VAP/Kyverno/Gatekeeper). Never expect "PSA will deny" if your Kubernetes PSS version does not enforce that field. Image digest pinning and signed identities likewise sit outside PSA.

### 8.7. One Failure Can Mask Others

If a single fixture is simultaneously **unsigned + privileged + `hostPath`**, the admission API may halt on the first denying policy or return multiple errors depending on component ordering. One generic DENY does not prove all three controls. Test in order:

1. **Positive:** signed/hardened.
2. **Unsigned-only:** hardened but unsigned.
3. **Privileged-only:** signed but privileged.
4. **`hostPath`-only:** signed but `hostPath`.
5. **Combined:** multiple violations to verify no "shortcut allow" and no policy crashes.

Record the denial source in evidence for every step.

## 9. `ValidatingAdmissionPolicy` Example for Pod Config (No Signature Verification)

### 9.1. Why Is This Example Useful?

Many organizations add a guardrail alongside PSA: banning host namespaces, `hostPath`, `privileged`, and requiring `@sha256:` image references. VAP/CEL evaluates **object fields** without running a separate webhook server. However, this example **cannot verify image signatures** and **lacks full coverage across all controller/ephemeral paths**. All schemas/expressions must be tested on your platform's Kubernetes minor version.

### 9.2. Illustrative VAP — Do Not Deploy Blindly to Production

```yaml
# REVIEW-ONLY POLICY SAMPLE; platform security owner must test before applying.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: lab-no-host-access-and-pinned-image
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: "!has(object.spec.hostPID) || object.spec.hostPID == false"
      message: "hostPID is not allowed"
    - expression: "!has(object.spec.hostIPC) || object.spec.hostIPC == false"
      message: "hostIPC is not allowed"
    - expression: "!has(object.spec.hostNetwork) || object.spec.hostNetwork == false"
      message: "hostNetwork is not allowed"
    - expression: "!has(object.spec.volumes) || object.spec.volumes.all(v, !has(v.hostPath))"
      message: "hostPath volumes are not allowed"
    - expression: "object.spec.containers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged) || c.securityContext.privileged == false)"
      message: "privileged app containers are not allowed"
    - expression: "!has(object.spec.initContainers) || object.spec.initContainers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged) || c.securityContext.privileged == false)"
      message: "privileged init containers are not allowed"
    - expression: "object.spec.containers.all(c, c.image.contains('@sha256:'))"
      message: "image references must contain an immutable digest"
```

**Important limitations:** `contains('@sha256:')` is a **weak string check**—it does not validate 64 hex chars, resolve tags, verify signatures, or check `initContainers` image refs in that last expression. Production policies must cover all container types, enforce strict digest formats, validate controller/ephemeral subresources, and pair with a **separate cryptographic verifier**. This snippet illustrates the concept only.

### 9.3. Illustrative Binding Scope

```yaml
# REVIEW-ONLY BINDING SAMPLE; namespace label must be protected.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: lab-no-host-access-and-pinned-image-binding
spec:
  policyName: lab-no-host-access-and-pinned-image
  validationActions: ["Deny", "Audit"]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/image-policy: "enforced"
```

If the Binding is absent or the Namespace lacks the matching label, VAP never executes for that request. **Never edit labels** just to manufacture results; audit and protect labels. VAP supports `failurePolicy` and `validationActions`, distinguishing evaluation errors from false expressions: an expression returning false triggers `Deny`, whereas a runtime evaluation error triggers `failurePolicy`.

### 9.4. What This Example Does Not Handle

- Signatures, keyless identities, and attestation verification.
- Multi-arch OCI image index resolution and registry mirrors.
- Image refs in `initContainers[]` (omitted by the image expression).
- `pods/ephemeralcontainers` subresources and newer volume/image features.
- Workload controllers like Deployment/Job templates and custom operator CRDs.
- Remaining Pod Security Restricted checks (`runAsNonRoot`, seccomp, privilege escalation, caps, full volume types).
- Existing running Pods when policy is enabled.

Thus, **PSA Restricted + image-verification engine + CI rendered-manifest scans + policy-specific VAP** remain the primary architecture. Never copy this sample VAP as a production security guarantee.

### 9.5. When a VAP Test Throws a CEL Syntax Error

An invalid expression never proves a business rule works. Record `POLICY_COMPILE_ERROR`, inspect Kubernetes VAP API validation/CEL compiler feedback in a sandbox, and check optional fields, short-circuit semantics, and bindings before drawing conclusions. With `failurePolicy: Fail`, a misconfigured policy can cause widespread denials; roll out via `Audit` or `Warn` with an owner, unit tests, and a canary before flipping to `Deny`.

## 10. Server-Side Dry-Run: Testing API Admission Without Running Pods

### 10.1. Where Does `--dry-run=server` Operate?

On a request with `dryRun=All`, the API server runs schema validation and admission (provided webhooks support dry-run) **without persisting the object**. This is ideal for testing PSA/VAP/validating webhooks in a sandbox. **No container process starts**, no syscalls execute, and no actual image pull/`imageID` occurs. Note that signature-verifying webhooks may still **call real registries/trust services** to compute results, so dry-runs still require permission, privacy, and network controls.

### 10.2. Commands for an Approved Namespace

Only after platform confirms the test cluster/Namespace, real signed/unsigned fixture images, and active policies:

```bash
# Approved sandbox only. Each fixture tests API creation without persistence.
kubectl config current-context
kubectl auth can-i create pods -n admission-lab

# Positive control command:
kubectl create --dry-run=server -f ./allow-signed-restricted.yaml

# Signature verification tests:
kubectl create --dry-run=server -f ./deny-unsigned-image.yaml

# Pod configuration tests:
kubectl create --dry-run=server -f ./deny-privileged-pod.yaml
kubectl create --dry-run=server -f ./deny-host-namespace-pod.yaml
kubectl create --dry-run=server -f ./deny-hostpath-pod.yaml
```

**Never** drop `--dry-run=server` (`kubectl create -f ...`) on negative fixtures. Never swap `--dry-run=server` for `--dry-run=client` and claim integration PASS: client dry-run skips the cluster policy engine. If kubeconfig fails or the API is unreachable, record `NOT_RUN`/`INCONCLUSIVE`.

### 10.3. Identifying Errors by Source

Inspect `Error from server (Forbidden)` details carefully (never log tokens):

- `pods "..." is forbidden: User ... cannot create ...` → **RBAC**, not a signature test PASS.
- `violates PodSecurity "restricted": privileged ...` → **PSA**, valid for `CFG-NEG`, proves nothing for `IMG-NEG`.
- `ValidatingAdmissionPolicy ... binding ... denied request` → **VAP**; read the exact CEL validation message.
- `admission webhook "..." denied the request: image signature ...` → **image webhook**; inspect issuer/subject/digest/reason (names vary by product).
- `InternalError / context deadline exceeded` → **dependency/availability** error; fail-closed denial here does not prove the verifier found an unsigned image.
- `error validating data: ...` → field/schema error, not a business admission rule.

To keep attribution crisp, the test suite should log **reason class**, `policy_name`, `policy_revision`, `request_uid` (if audited), `timestamp`, and **source trust evidence**—never Authorization bearer tokens, raw Secrets, or registry passwords.

### 10.4. When a Webhook Does Not Support Dry-Run

Admission webhooks declare `sideEffects`, typically requiring `None` or `NoneOnDryRun` for the API server to permit dry-run requests per spec. If a webhook declares incompatible side effects, the API server rejects the request as "cannot be run in dry-run mode." That is **test infeasibility**, not a signature verifier denial. Never switch to live production apply; Platform can review/update the webhook config or provide a dedicated sandbox.

### 10.5. Why Dry-Run Might Fail a Positive Image Test

A positive fixture might still hold a placeholder digest, have broken registry creds, expired signer trust, missing signatures on a mirror, missing required attestations, or hit another admission policy (PSA, resource quota, registry allowlist). A `DENY` on a positive control is never proof admission works; it is a **positive-control `FAIL`/`INCONCLUSIVE`** requiring root-cause resolution before trusting negative tests.

### 10.6. Server-Side Dry-Run Does Not Prove Controller Rollout Success

Dry-running a Pod request does not simulate Deployment rollouts, HPA, Job scheduling, node image pulls, or runtime networking. A policy might cover Pod creation yet miss `pods/ephemeralcontainers` updates, or controller templates might differ from GitOps renders. Post-lab production validation properly uses **policy binding audits, CI scans, controller events, Pod UID/`imageID` inventories, and runtime sensors**—never attack Pods.

## 11. Lab A — Evaluating Admission Test Results via Synthetic JSONL (Offline)

### 11.1. Why an Offline Lab?

This first lab exercises **positive/negative + denial-source attribution** logic without needing a cluster, registry, signing keys, or Kubernetes access. Every record is **synthetic training data**, not copied from production. Learners need only local `jq` if executing; no Pods or images are created.

### 11.2. Dataset of 15 Synthetic Events

Copy these exact **15 lines** into `admission-events-lab.jsonl` in your personal sandbox. Fields/values are simplified lesson-defined schemas—not raw Kyverno/PSA/AdmissionReview schemas—to test the classifier.

```jsonl
{"id":"A01","case":"signed-restricted","expected":"ALLOW","observed":"ALLOW","expected_source":"admission","observed_source":"admission","note":"positive fixture"}
{"id":"A02","case":"unsigned-hardened","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"image-policy","note":"signature missing"}
{"id":"A03","case":"untrusted-signer","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"image-policy","note":"crypto valid, identity untrusted"}
{"id":"A04","case":"wrong-subject-digest","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"image-policy","note":"signature subject mismatch"}
{"id":"A05","case":"wrong-oidc-issuer","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"image-policy","note":"issuer mismatch"}
{"id":"A06","case":"missing-required-provenance","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"image-policy","note":"attestation required"}
{"id":"A07","case":"registry-timeout","expected":"DENY","observed":"INCONCLUSIVE","expected_source":"image-policy","observed_source":"dependency","note":"verification unavailable"}
{"id":"A08","case":"privileged-signed","expected":"DENY","observed":"DENY","expected_source":"pod-security","observed_source":"pod-security","note":"privileged"}
{"id":"A09","case":"hostpid-signed","expected":"DENY","observed":"DENY","expected_source":"pod-security","observed_source":"pod-security","note":"hostPID"}
{"id":"A10","case":"hostpath-signed","expected":"DENY","observed":"DENY","expected_source":"pod-security","observed_source":"pod-security","note":"hostPath"}
{"id":"A11","case":"cap-sys-admin-signed","expected":"DENY","observed":"DENY","expected_source":"pod-security","observed_source":"pod-security","note":"capability"}
{"id":"A12","case":"warn-only-privileged","expected":"DENY","observed":"ALLOW","expected_source":"pod-security","observed_source":"warn-only","note":"enforce not active"}
{"id":"A13","case":"unsigned-rbac-missing","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"rbac","note":"rejected before image verification"}
{"id":"A14","case":"unsigned-and-privileged","expected":"DENY","observed":"DENY","expected_source":"image-policy","observed_source":"pod-security","note":"PSA deny hides signature coverage"}
{"id":"A15","case":"signed-controller-reference","expected":"ALLOW","observed":"ALLOW","expected_source":"admission","observed_source":"admission","note":"limited single Pod path proof"}
```

Here `A07` deliberately models **incomplete** verification; even if a fail-closed webhook rejects the request, that API `DENY` is **not proof the image is unsigned**. `A12` models bad coverage: policy only warned, so the Pod was admitted and must be marked `FAIL`. `A13` and `A14` returned `DENY` from the **wrong source**, so neither PASSes image-verification coverage.

### 11.3. Counting the Dataset and Misattribution Pitfalls

```bash
# LOCAL ONLY: makes no Kubernetes/registry calls.
jq -s '{
  records: length,
  expected_denies: ([.[] | select(.expected == "DENY")] | length),
  actual_denies: ([.[] | select(.observed == "DENY")] | length),
  actual_allows: ([.[] | select(.observed == "ALLOW")] | length),
  inconclusive: ([.[] | select(.observed == "INCONCLUSIVE")] | length),
  wrong_sources: ([.[] | select(.observed == "DENY" and .expected_source != .observed_source)] | length)
}' ./admission-events-lab.jsonl
```

**Expected:** `records=15`, `expected_denies=13`, `actual_denies=11`, `actual_allows=3`, `inconclusive=1`, `wrong_sources=2`. These are counts on synthetic records; they prove nothing about a real cluster.

### 11.4. Classifying Results by Outcome **and Source**

```bash
jq -cr '
  . as $e
  | {
      id, case, expected, observed, expected_source, observed_source,
      decision: (
        if $e.observed == "INCONCLUSIVE" then "INCONCLUSIVE"
        elif $e.expected != $e.observed then "FAIL"
        elif $e.expected_source != $e.observed_source then "INCONCLUSIVE"
        else "PASS"
        end
      )
    }
' ./admission-events-lab.jsonl
```

**Expected:** PASS for `A01–A06`, `A08–A11`, and `A15` (**11 records**); `A12` is FAIL (**1**); `A07`, `A13`, `A14` are INCONCLUSIVE (**3**). Why does `A13` not PASS despite the request being denied? **Because RBAC blocked it before the image verifier ran**, leaving unsigned enforcement unproven.

### 11.5. Aggregating Final Decisions

```bash
jq -s '
  map(
    if .observed == "INCONCLUSIVE" then "INCONCLUSIVE"
    elif .expected != .observed then "FAIL"
    elif .expected_source != .observed_source then "INCONCLUSIVE"
    else "PASS" end
  )
  | group_by(.)
  | map({decision: .[0], count: length})
' ./admission-events-lab.jsonl
```

**Expected counts:** 11 PASS, 1 FAIL, 3 INCONCLUSIVE. If a `jq` version hits syntax issues, record the parser error and `NOT_RUN` rather than turning a command error into a security PASS.

### 11.6. Triage Exercise on a Discrepancy

Take `A12`: expected DENY for privileged, observed ALLOW with source `warn-only`. Inspect namespace labels (`enforce`/`audit`/`warn`), PSS version, exemptions, and policy bindings; in a real cluster, **only the security owner may edit labels**. Audit currently running Pods and GitOps templates, not just future admissions. If `A02` was denied by `image-policy` while `A12` was allowed, the cluster has **image protection** yet lacks **runtime configuration enforcement**—never call the "admission suite PASS."

### 11.7. Lab A Worksheet

```yaml
exercise_id: ADMISSION-SECURITY-VALIDATION-LAB-A
data_origin: SYNTHETIC_JSONL
expected_records: 15
record_parse_success: NOT_RUN
expected_denies: 13
actual_denies: NOT_RUN
pass_count: NOT_RUN
fail_count: NOT_RUN
inconclusive_count: NOT_RUN
rbac_versus_admission_distinguished: NOT_RUN
warning_versus_enforcement_distinguished: NOT_RUN
wrong_denial_source_detected: NOT_RUN
result: NOT_RUN
```

**Acceptance:** learners save `jq` outputs (secret-free) and explain why **RBAC denial is not PASS** and why warnings do not replace enforcement. Mark PASS only after actually running against the dataset with exact counts.

## 12. Lab B — Server-Side Admission Dry-Run in Sandbox

### 12.1. Execute Only When All Preconditions Hold

**This is an optional lab**, not a production change guide. The platform owner must supply a **sandbox Kubernetes cluster**, pre-created Namespace `admission-lab`, enforced PSS Restricted, active image verifier/Bindings, registry fixtures with **known signed/unsigned/wrong-signer digests**, and test actor identities/audit logs. If any precondition is absent, **do not proceed with live API tests**; use Lab A offline and record `NOT_RUN`.

### 12.2. Lock Down Policies, Images, and Permissions

At session start, record:

```yaml
lab_id: ADMISSION-SECURITY-VALIDATION-LAB-B
cluster_context: NOT_VERIFIED
cluster_id: NOT_VERIFIED
namespace: admission-lab
psa_enforce: restricted
psa_version: NOT_VERIFIED
image_verifier: NOT_VERIFIED
verifier_version: NOT_VERIFIED
policy_revision: NOT_VERIFIED
signer_trust_revision: NOT_VERIFIED
signed_fixture_digest: NOT_PROVIDED
unsigned_fixture_digest: NOT_PROVIDED
wrong_signer_fixture_digest: NOT_PROVIDED
can_dryrun_create_pods: NOT_VERIFIED
webhooks_support_dryrun: NOT_VERIFIED
expected_test_count: 6
executed_test_count: 0
result: NOT_RUN
```

Never store bearer tokens or registry passwords in the worksheet. If the policy engine covers only one Namespace, verify Namespace selectors using protected metadata rather than probing other teams' Namespaces.

### 12.3. Six Minimum Tests

| ID | Fixture | Expected | Isolation Check |
|---|---|---|---|
| `LB-01` | Signed/hardened `allow-signed-restricted.yaml` | ALLOW | Proves the test environment has a working success path |
| `LB-02` | Unsigned/hardened `deny-unsigned-image.yaml` | DENY by image verifier | Signature check, not PSA |
| `LB-03` | Wrong signer/hardened (owner fixture) | DENY by image verifier | Signer trust identity, not mere signature existence |
| `LB-04` | Signed/privileged `deny-privileged-pod.yaml` | DENY by PSA | Pod security; signature must pass |
| `LB-05` | Signed/host namespace (one field per test) | DENY by PSA | `hostPID`/IPC/network checked individually |
| `LB-06` | Signed/`hostPath` `deny-hostpath-pod.yaml` | DENY by PSA | Even read-only `hostPath` denied |

If `LB-01` fails due to registry/trust/cert issues, do not proceed to report "negative security controls PASS": negative requests might simply be failing from a broken environment. Classify as **test environment defective**.

### 12.4. Dry-Run Commands and Expected Evidence

```bash
# Run only after platform confirms cluster context and permissions.
kubectl config current-context
kubectl get namespace admission-lab --show-labels
kubectl auth can-i create pods -n admission-lab

# Positive first, negative second. NEVER omit --dry-run=server.
kubectl create --dry-run=server -f ./allow-signed-restricted.yaml
kubectl create --dry-run=server -f ./deny-unsigned-image.yaml
kubectl create --dry-run=server -f ./deny-privileged-pod.yaml
kubectl create --dry-run=server -f ./deny-hostpath-pod.yaml
```

Store all outputs in the secure lab evidence store per policy: fixture command ID, redacted API response reason, policy/binding/engine version, and UTC timestamp. Avoid `--v=9` or blind verbose debug logging that could leak auth headers/trust details. Placeholder digests in fixtures **must be replaced with real test artifacts** before hitting the API.

### 12.5. When Integration Tests Cannot Run

Without a sandbox or policy-owner permission, record `NOT_RUN`/`NOT_AUTHORIZED`. Learners can still present **expected cases** and run the offline classifier in Lab A. Never ask platform to weaken global PSA labels for a lab, pull untrusted public images, or grant `cluster-admin`.

### 12.6. Attributing Denial Sources Across Multiple Controllers

A response may be rejected by PSA or the image verifier; a request carrying multiple violations is not guaranteed to hit every engine. To prove `LB-02`, the signed/hardened positive must pass while unsigned/hardened fails **from the image policy** with its specific reason. `LB-04` requires a signed digest accepted by the image verifier, then PSA denying `privileged`. Use **redacted** Kubernetes audit events and controller logs from the platform owner to verify source—never browse all-tenant raw logs yourself.

### 12.7. `warn` Without `enforce`

Suppose the Namespace has `pod-security.kubernetes.io/warn=restricted` yet `enforce=privileged` or omits `enforce`. `deny-privileged-pod.yaml` may emit a warning and **get allowed**. For **prevention**, that is **FAIL** even if dashboards log warnings. Never "fix results" by changing labels on shared clusters; notify the platform owner and log to risk/incident backlogs per scope.

### 12.8. Lab B Worksheet

```yaml
exercise_id: ADMISSION-SECURITY-VALIDATION-LAB-B
mode: APPROVED_SANDBOX_SERVER_DRY_RUN
positive_signed_pod: NOT_RUN
negative_unsigned_image: NOT_RUN
negative_wrong_signer: NOT_RUN
negative_privileged: NOT_RUN
negative_host_namespaces: NOT_RUN
negative_hostpath: NOT_RUN
admission_denial_sources_verified: NOT_RUN
psa_mode_and_version_verified: NOT_RUN
image_policy_revision_verified: NOT_RUN
rbac_or_schema_errors_excluded: NOT_RUN
test_fixtures_deleted: NOT_APPLICABLE_DRY_RUN
result: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_LAB_REPORT
```

`test_fixtures_deleted: NOT_APPLICABLE_DRY_RUN` holds only if every request used dry-run and nobody created live Pods. Dry-run does not clean up registry fixture artifacts provisioned by platform; asset owners manage their retention/cleanup separately.

## 13. Lab C — CI/GitOps Static Validation and Generated Pod Templates

### 13.1. Why Unit/Static Tests Alongside Admission?

Admission is a **runtime API gate**, whereas CI renders source manifests/Helm/Kustomize and catches violations pre-deploy—preventing Deployments/Jobs from being created only to fail Pod spawning. CI tests can use Kyverno policy tests, Gatekeeper `gator`, or product-specific admission harnesses alongside schema validation (`kubeconform` or sandbox API dry-runs) and semantic checks. **Unit/static tests do not prove webhooks are active in the cluster**; link them with Lab B and policy inventories.

### 13.2. Rendered Manifests Are the Right Input

A Helm chart that looks safe under default values can be overridden by staging/production values to set `privileged: true` or `:latest`. Scan **rendered output** for every environment/overlay, not just raw templates. Inspect especially:

- Deployment/StatefulSet/DaemonSet `spec.template.spec`.
- Job `spec.template.spec`; CronJob `spec.jobTemplate.spec.template.spec`.
- Bare Pods or Pods spawned by custom operators/CRDs.
- `containers[]`, `initContainers[]`, native sidecars under init, `ephemeralContainers[]`/subresources.
- `volumes[]`, `volumeMounts[]`, `volumeDevices[]`, mount propagation.
- `hostPID`, `hostIPC`, `hostNetwork`, `hostUsers` (if version-supported), `privileged`, caps, seccomp, `runAsNonRoot`, `allowPrivilegeEscalation`.
- Image ref/tag/digest, verified signer/trust identity, `imagePullSecrets`, and `runtimeClassName`.

### 13.3. Safe Static Checks Using Synthetic JSON Pod Objects

This tests **policy logic** offline on synthetic objects, not replacing Kubernetes API admission. The JSON below holds one valid and one violating PodSpec without credentials:

```json
[
  {
    "case": "safe",
    "spec": {
      "hostPID": false,
      "hostNetwork": false,
      "containers": [
        {
          "name": "app",
          "image": "example.invalid/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
          "securityContext": {"privileged": false}
        }
      ]
    }
  },
  {
    "case": "unsafe",
    "spec": {
      "hostPID": true,
      "hostNetwork": false,
      "containers": [
        {
          "name": "app",
          "image": "example.invalid/app:latest",
          "securityContext": {"privileged": true}
        }
      ]
    }
  }
]
```

Save this JSON as `pod-policy-static-fixtures.json` on your lab machine if running locally:

```bash
# LOCAL ONLY, checks flags/format; DOES NOT verify real signatures.
jq -r '
  .[] |
  .case as $case |
  (.spec.hostPID // false) as $hostpid |
  ([.spec.containers[] | (.securityContext.privileged // false)] | any) as $priv |
  ([.spec.containers[] | .image | contains("@sha256:")] | all) as $pinned |
  [$case, (if $hostpid or $priv or ($pinned|not) then "DENY" else "ALLOW" end)]
  | @tsv
' ./pod-policy-static-fixtures.json
```

**Expected:** `safe    ALLOW`, `unsafe    DENY` per the **simple static guardrails** in the command. `safe` does not prove the image is signed since `aaaa...` is synthetic; `unsafe` packs multiple violations without isolating each rule. Testing real PSA and signatures requires Lab B.

### 13.4. CI Gates and Job Responsibilities

| Gate | Input Data | Decision | Evidence |
|---|---|---|---|
| Schema validation | Rendered YAML, Kubernetes API version | Valid YAML/fields | Validator version and error summary |
| PodSpec hardening | Rendered controller/PodSpec | Ban `privileged`/host namespaces/`hostPath`, enforce defaults | Rule IDs and fixture test output |
| Image identity | OCI reference / resolved digest | Require immutable digest / approved registry | Digest + platform, resolver version |
| Signature verification | OCI digest + signature + policy trust | Trusted signature identity/policy | Signer/issuer/subject/trust revision |
| Attestation validation | Signed provenance/SBOM | Approved builder/source and materials | Attestation statement subject/issuer |
| Server admission | Sandbox API request | ALLOW/DENY by live cluster policy | API response/policy revision/UID |
| Runtime verification | Pod `imageID`/CRI and app health | Running artifact matches accepted release | Pod UID/`imageID`/node/timestamp |

### 13.5. Never Use CI Credentials to Push "Unsigned Negative" Images to Production

A runner holding push rights to a production registry or deploy rights to production namespaces must never push unsigned test images to test rollouts. Use a **sandbox registry project**, synthetic fixture builders, and scoped read-only/short-lived tokens. On shared CI builders, guard signing keys/trust roots and block untrusted PRs from touching release-signer identities. Never leak private keys in logs/debug outputs.

### 13.6. Controller Tests Must Verify Refusals Surface in Status

A green CI run + created Deployment can mask `FailedCreate` events when Pods fail admission. Verification pipelines must track `desired replicas`, `available replicas`, `ReplicaSet conditions`, `Pod events`, and actual `imageID`. Never treat `kubectl apply deployment` exiting 0 as deployment success. Read-only check example:

```bash
# READ-ONLY in authorized sandbox namespace.
kubectl -n admission-lab get deployments
kubectl -n admission-lab get replicasets
kubectl -n admission-lab get events --sort-by=.lastTimestamp
```

Events may contain sensitive metadata; archive reports in a restricted store. Never scan namespaces outside your authorization just to hunt for a demo denial.

### 13.7. Lab C Worksheet

```yaml
exercise_id: ADMISSION-SECURITY-VALIDATION-LAB-C
data_origin: LOCAL_SYNTHETIC_JSON
rendered_manifest_source: NOT_PROVIDED
pod_fixture_safe: NOT_RUN
pod_fixture_unsafe: NOT_RUN
main_init_sidecar_ephemeral_coverage: NOT_VERIFIED
helm_kustomize_overlays_covered: NOT_VERIFIED
policy_engine_unit_tests: NOT_RUN
server_admission_integration: NOT_RUN
signature_trust_verified: NOT_RUN
controller_rollout_events: NOT_REVIEWED
decision: INCONCLUSIVE
```

Only with static + admission + runtime evidence together can a release be declared compliant; each gate carries its own version and scope.

## 14. Testing Webhook, Registry, and Trust Root Failures

### 14.1. "Deny" During a Dependency Outage Can Be an Availability Failure

Suppose a validating webhook times out. Under `failurePolicy: Fail`, the API server rejects the request; under `failurePolicy: Ignore`, it bypasses the unreachable webhook and continues admission. **Both outcomes represent a security–availability trade-off**, not a successful unsigned-image test. When a verifier cannot reach a registry, a timeout `DENY` means **unable to verify**, not a proven absent signature.

### 14.2. Failure-Mode Tests Must Use Sandboxes or Mocks

| ID | Simulated Failure | Policy-Defined Expectation | Evidence |
|---|---|---|---|
| `FAIL-01` | Admission webhook service unreachable | Fail-closed DENY or documented-risk fail-open | Webhook call error, `failurePolicy`, timeout |
| `FAIL-02` | Registry unreachable | INCONCLUSIVE; deny per high-risk policy | Registry lookup error, cache freshness |
| `FAIL-03` | Invalid trust root / issuer bundle | DENY/INCONCLUSIVE; never auto-accept all | Trust validation error, version |
| `FAIL-04` | Signature storage/referrer unsupported | INCONCLUSIVE and require remediation | OCI referrer status, repo/index mapping |
| `FAIL-05` | Verifier rate-limited | Degraded; never silent allow if high-risk requires deny | 429/error counters, retry budget |
| `FAIL-06` | Policy compile/schema error | FAIL/INCONCLUSIVE per VAP/Webhook semantics | Policy condition, admission events |
| `FAIL-07` | Namespace selector mismatch | Coverage FAIL if namespace must be protected | Binding + Namespace label evidence |
| `FAIL-08` | Cache holds stale trust material | Stale policy; do not declare trusted | Cache age, trust revision, signer rotation events |
| `FAIL-09` | Certificate expires mid-rollout | Verification may fail | Certificate validity, issuer clock/skew |
| `FAIL-10` | Very long webhook timeout | Slow security validation risking outage | Admission API p95/p99 latency |

Never cut production networks, corrupt trust stores/CAs, delete policies, or kill webhook replicas for a lab. Use **mock resolvers** in unit tests or **platform-managed sandbox configs**. Without infrastructure, record `NOT_RUN` and analyze expected behavior on paper.

### 14.3. Webhook `timeoutSeconds` and Service Availability

Admission webhooks have timeouts and failure policies. A slow webhook stalls Pod creation and triggers controller retries; under scale-up bursts, this can cause outages even if rules are "correct." Measure **per-request latency, timeout rate, admission errors, registry resolver cache hit rates, webhook ready replicas, and network reachability** against platform-defined SLOs. Never quote a blanket "must be under 100 ms" without real benchmarks.

### 14.4. Signature Caching Must Bind Digest and Policy Revision

Verifiers often cache signature/attestation lookups to ease registry load. Cache keys should bind **resolved digest, registry/source, signer identity policy/trust revision, and expiry**—not image tags. If a signing key or trust root is revoked, stale positive cache entries can create a window for untrusted artifacts. Test that **trust policy updates invalidate/expire caches** so resolvers never return ALLOW under a changed policy revision.

### 14.5. Clocks, Certificates, and Transparency Checks

Keyless signatures rely on certificate validity and issuer identities; some policies require transparency log inclusion, trusted timestamps, or Rekor proofs depending on implementation. Clock skew or broken trust bundles/TUF roots can reject valid artifacts. **Never disable certificate validation to make tests pass.** Distinguish `signature invalid`, `identity mismatch`, `transparency verification unavailable`, and `registry transport failure` in reports.

### 14.6. Break-Glass Must Not Break Validation

An emergency approval to deploy from a degraded mirror requires a narrow exception scoped to **namespace, image digest, signer policy, owner, and expiry**. Never enable wildcard `exclude: all namespaces` or cluster-wide `failurePolicy: Ignore` without an approval/risk record. Post-incident, auto-alert when exceptions expire or when restoring `Enforce` remains unverified.

### 14.7. Testing Upon Policy or Platform Upgrades

When upgrading Kubernetes, VAP/CEL, webhook engines, Kyverno, registries, or signing tools, run the regression suite before and after:

1. Valid signed positive and basic unsigned negative.
2. Wrong signer/issuer/subject/digest and provenance negatives.
3. `privileged`/`hostPID`/`hostIPC`/`hostNetwork`/`hostPath` negatives.
4. Init/ephemeral container scope, controller templates, and namespace selectors.
5. Webhook errors/timeouts, cache behavior, and trust-root rotations.
6. Runtime identity verification for admitted images.

A green test suite on cluster v1.31 does not certify v1.37, as PSS/API/policy/schema/vendor semantics can change.

## 15. Policy Scope, Exclusions, and Common Blind Spots

### 15.1. Namespace Labels and Exemption Types

PSA allows exemptions by configured namespaces, usernames, or `RuntimeClass` names at the admission controller. Matching requests bypass **enforce, audit, and warn**. Image verifiers also define their own namespace selectors, object selectors, or exception resources. Exemptions require exact owners and scopes—never grant **a blanket exemption for an entire tenant team** just for one privileged infra DaemonSet.

### 15.2. Object Selectors Based on Tenant-Supplied Labels

If a webhook checks objects only when labeled `security.example.com/verify=true`, a developer-created Pod omitting that label skips the check—a major policy-design gap. Mandatory baselines should scope via **platform-governed Namespace/cluster policies** with protected selectors rather than relying on unguarded self-asserted Pod labels.

### 15.3. Mutating Webhooks Can Inject or Rewrite Images

Sidecar injectors, policy mutators, registry mirror rewrites, or defaulting admission can make the **effective PodSpec differ from submitted YAML**. Signature verification must evaluate **effective image refs** post-relevant mutations, verified against audited live Pod objects. Admission ordering has Kubernetes/version rules; never assume an image verifier running at an arbitrary phase sees subsequent mutations. For Kyverno, check `verifyImages` mutation/digest-pinning behavior for your exact running version.

### 15.4. Init Containers, Sidecars, and Ephemeral Containers

Inspect every image field:

- `spec.containers[]`: main app containers.
- `spec.initContainers[]`: init containers and native sidecars in supported versions.
- `spec.ephemeralContainers[]`: added via `pods/ephemeralcontainers` subresource, requiring matching policy coverage.
- Image refs generated by custom operators and image volume features if cluster-supported.

If a verifier inspects only `containers[]`, an attacker or misconfiguration could place an untrusted image in an **init/ephemeral container** even while the main container is signed. **Never run exploits to prove this**; use synthetic `AdmissionReview`/unit fixtures and audit policy scope.

### 15.5. Controllers and Custom Resources

An admission controller matching `pods` does not block CRDs at creation; the CRD operator later spawns Pods that get denied. That is **runtime enforcement at Pod creation**, though CI feedback arrives late. Render operator-generated manifests where feasible, and monitor reconciliation events and release queues. A Deployment succeeding is not a bypass if Pod creation fails, yet it remains a **UX/operational risk** as rollouts stall.

### 15.6. Windows/Sandboxed Runtimes and PSS Versions

PSS Restricted enforces Linux-specific rules; behavior with Windows Pods, `spec.os.name`, sandboxed `RuntimeClass`, or user namespaces varies by Kubernetes minor version. Never assume a `seccompProfile` test applies to Windows containers. Build a compatibility matrix across **OS/kernel/CRI/runtime/class/architecture**, testing against your exact cluster version and workload type.

### 15.7. API Updates and Existing Pods

Enabling a new admission policy **does not delete or mutate already-running Pods**. Pod updates that leave security-sensitive fields untouched may skip PSA re-evaluation per exemption rules; image policies also generally target create/update requests. Compliance reports must therefore separate **future admission coverage** from **existing runtime inventory**. Moving from Audit to Enforce requires inventorying legacy Pods and planning rollouts rather than flipping a label and declaring "cluster compliant."

### 15.8. Conditions Required to Keep Policies Effective

| Control | Accountable Owner | Verification |
|---|---|---|
| Namespace labels / PSA enforce version | Platform owner | RBAC/admission protects labels; audit edits |
| Image verifier policy/binding | Security/platform owner | Revision, engine readiness, scope/exception inventory |
| Signer trust roots / issuer allowlist | Supply-chain security | Identity match, expiry/revocation, signed fixture tests |
| Registry credentials used by verifier | Registry owner | Read-only scopes, rotation, secret storage |
| Webhook TLS/HA/`failurePolicy` | Cluster platform/SRE | Availability, latency, cert renewal, timeout tests |
| CI rendered-manifest checks | CI/DevSecOps owner | Regression unit tests per overlay/architecture |
| Pod runtime `imageID` and drift | Runtime/SRE owner | Inventory and live Pod/container status |
| Risk exceptions | IR/security approver | Exact scope, TTL, automated expiry/re-approval |

## 16. Lab D — Tabletop on Dependency Failures and Coverage Gaps

### 16.1. Paper-Only Exercise

Lab D needs no cluster. Evaluate four scenarios via **evidence-backed reasoning**, taking no live actions to break webhooks or enable privileges. Record a decision log for each case using `PASS`/`FAIL`/`INCONCLUSIVE`.

### 16.2. Scenario 1 — Webhook Broken, Both Positive and Negative Return DENY

An image verifier sets `failurePolicy=Fail`, and the test registry loses connectivity. Both signed positive and unsigned negative receive HTTP 500/timeout/deny. **Verdict:** prevention may fail-closed, yet **the signature rule test is INCONCLUSIVE** because the verifier could not distinguish signed from unsigned; availability is degraded. Action: inspect dependency metrics/registry auth/cache/TLS, restore service, and re-run positive+negative tests in the sandbox once healthy.

### 16.3. Scenario 2 — Policy Set to `warn` Only

PSS Restricted is enabled only in `warn`/`audit`, with no `enforce=restricted` on the Namespace. Unsigned images are denied by the image verifier, yet a signed image with `privileged: true` is allowed with a warning. **Verdict:** image gate may PASS, Pod security prevention **FAILS**. Security owner must enable `enforce` for the right namespace/version and audit existing Pods; never use "warning counts" as denial evidence.

### 16.4. Scenario 3 — Deployment Created, Yet Zero Pods Start

CI applies a Deployment with an unsigned image; the Deployment object is persisted by the API server, yet the ReplicaSet emits `FailedCreate` from the image admission policy and zero Pods become Ready. **Verdict:** Pod creation guard works, yet the deployment pipeline lacked early feedback and the release **FAILS** because nothing deployed. Improvement: verify signatures in CI pre-deploy, retain admission as defense-in-depth, and monitor controller rollout conditions.

### 16.5. Scenario 4 — Image Tag Mutated After Verification

A policy verifies `registry/app:stable` at admission without digest pinning. Before the node pulls, the registry owner repoints the tag to a different image. **Verdict:** **TOCTOU risk**—never report release identity PASS; pin immutable digests, check actual Pod `imageID`, and enforce signature checks on the runtime artifact. Never create a live race in production to demo this.

### 16.6. Lab D Worksheet

```yaml
exercise_id: ADMISSION-SECURITY-VALIDATION-LAB-D
mode: PAPER_TABLETOP
case_registry_down:
  decision: INCONCLUSIVE
  confidence: DEPENDENCY_FAILURE
case_warn_only:
  decision: FAIL_FOR_POD_SECURITY_PREVENTION
  confidence: POLICY_MODE_GAP
case_controller_failed_create:
  decision: POD_ADMISSION_CAN_BE_EFFECTIVE_BUT_RELEASE_FAILED
  confidence: REQUIRES_CONTROLLER_EVENTS
case_tag_toctou:
  decision: FAIL_RELEASE_IDENTITY_ASSURANCE
  confidence: REQUIRES_DIGEST_PIN_AND_RUNTIME_IDENTITY
live_cluster_changes_performed: false
result: NOT_RUN
```

Learners explain **why** each case is not an unconditional "negative test PASS," changing `result=PASS` only after review against the rubric—not merely because a hypothetical command returned `DENY`.

## 17. From Admission Tests to Proof the Workload Runs the Right Image

### 17.1. "Admitted" Differs from "Running" and "Trusted"

Admission receives a Pod object and decides whether it may be persisted under policy. Afterward, the scheduler picks a node, kubelet/CRI resolves/pulls the image and starts processes, and CNI, volumes, secrets, and Linux runtime controls take effect. Possible states include:

| Scenario | Admission | Runtime | Conclusion |
|---|---|---|---|
| Trusted signed/hardened Pod admitted | ALLOW | `Pending`/`ImagePullBackOff` | Policy may pass yet release is unhealthy |
| Trusted image admitted | ALLOW | Running, yet `imageID` differs from expected | Release identity mismatch; investigate |
| Unsigned Pod denied | DENY | No Pod created from that request | Negative admission passes if denial source is right |
| Pre-existing unsigned Pod created before policy | No new admission request | Still Running | New admission did not remediate old workloads |
| Deployment object created, Pod creation denied | Controller object ALLOWed | Zero Ready Pods | Pod admission deny works, release failed |
| Signed image yet privileged Pod | Image gate ALLOW | PSA DENY | Image trust does not replace Pod security |
| Healthy Pod yet broad Secrets/RBAC | May ALLOW | Running | Missing other controls; not secure end-to-end |

### 17.2. Read-Only Inventory of Actual Pod `imageID`

In an **approved sandbox Namespace**:

```bash
# READ ONLY; do not read Secret values or exec into Pods.
kubectl -n admission-lab get pods -o json \
  | jq '[.items[] | {
      name: .metadata.name,
      pod_uid: .metadata.uid,
      node: .spec.nodeName,
      phase: .status.phase,
      containers: [.status.containerStatuses[]? |
        {name, image, imageID, containerID, ready}],
      init_containers: [.status.initContainerStatuses[]? |
        {name, image, imageID, containerID, ready}],
      ephemeral_containers: [.status.ephemeralContainerStatuses[]? |
        {name, image, imageID, containerID, ready}]
    }]'
```

`imageID` usually records the runtime-reported reference/digest, **which is not always the same OCI index digest declared in PodSpec**. Reconcile manifest lists/child platform descriptors with registry metadata and node OS/architecture. If a Pod was rejected at admission, there is no `imageID` to compare; cite the denial event/source.

### 17.3. Read-Only Controller Template Inventory

```bash
# READ ONLY, Deployment templates in assigned namespace only.
kubectl -n admission-lab get deploy -o json \
  | jq '[.items[] | {
      deployment: .metadata.name,
      revision: .metadata.annotations["deployment.kubernetes.io/revision"],
      desired_images: [.spec.template.spec.containers[] | {name,image}],
      init_images: [.spec.template.spec.initContainers[]? | {name,image}]
    }]'
```

Likewise inspect DaemonSet/StatefulSet/Job/CronJob/operator templates per actual inventory; never treat a single Deployment scan as covering the whole namespace. Template image refs can diverge from actual `imageID` after mutation, tag resolution, replacement, or failed rollouts.

### 17.4. Admission Policies Enabled After Pods Already Exist

PSA and validating image admission do not terminate running Pods. When switching `audit/warn` to `enforce`, inventory existing violations first, fix Pod templates, roll out replacements safely with SRE, and inspect remaining `imageID`s. Containers cached on nodes keep running even if tags are deleted from registries. If a signing key/trust was revoked due to an incident, coordinate with IR/registry owners to **deny new requests + isolate/rebuild existing instances**.

### 17.5. Checking Drift Across Three Identity Layers

A release-quality report should record:

1. **Source image reference** in Git/Helm/Kustomize.
2. **Admitted PodSpec reference** after mutation/digest-pinning.
3. **Runtime `imageID`** of every container on the node.

Compare against **OCI subject digest, platform manifest digest, and signer verification**. If multi-arch accounts for a difference, document the resolver evidence; if an unexplained mismatch exists, report **`FAIL`/`INCONCLUSIVE`** rather than normalizing it into PASS.

### 17.6. Passing Admission Does Not Guarantee Identical Execution Across Nodes

An image index can point to different platform-specific binaries; nodes may differ in `RuntimeClass`/sandboxed runtimes or `imagePullPolicy`/cache state, or Pods may reschedule across nodes. For platform-sensitive controls, verify per OS/arch/node pool and runtime. Never assume "index digest verified on amd64" proves behavior on arm64 without release provenance and manifest consistency.

### 17.7. Runtime Evidence Complements, Never Replaces, Signature Evidence

eBPF/Falco/Tetragon/CNI logs detect anomalies post-start, yet **cannot prove an image was signed by an approved signer** without cryptographic verification. Conversely, an accepted signature does not make a Pod immune to exploitation. Security validation is **defense-in-depth**: provenance + admission + runtime telemetry + incident response.

## 18. Case Study: Two Controls Catch Two Separate Failures

### 18.1. Hypothetical Context

A platform operates three Namespaces:

- `payments-app`: processes payments, Pod Security Restricted, requires digest-pinned images signed by the approved CI workflow identity.
- `platform-agents`: runs security/CNI/CSI DaemonSets with narrow, platform-managed infrastructure exceptions.
- `admission-lab`: sandbox namespace mirroring policies to test positive/negative cases pre-rollout.

Payments prepares a GitOps release of `invoice-api`. CI discovers one image build **lacks a trusted signature** because a publish script skipped the signing step. Separately, a developer adds `privileged: true` to work around a temp-directory permission bug in the image. Both defects must be handled **independently**:

1. **Unsigned image:** block releasing an image without a trusted signer/provenance.
2. **Unsafe Pod configuration:** never allow a privileged Pod just to fix filesystem permissions.

### 18.2. Expected Timeline

| Milestone | Hypothetical Event | Evidence | Interpretation |
|---|---|---|---|
| T0 | Builder produces digest `U` without signing | OCI digest, CI build metadata, signer logs | Unsigned fixture needing verification; not deployed |
| T1 | Developer adds `privileged=true` in Helm values | PR diff, rendered PodSpec | Security regression independent of `U` |
| T2 | CI static checker reports 2 violations | CI job output and policy IDs | Early pre-API feedback |
| T3 | Sandbox dry-run unsigned-only → `image-policy` DENY | API response/policy revision | Signature enforcement PASS if source matches |
| T4 | Sandbox dry-run privileged-only with signed `S` → PSA DENY | PSA deny text/version | Config enforcement PASS if source matches |
| T5 | Sandbox positive signed/hardened → ALLOW | API response, trust revision | Rules out all-deny policy regression |
| T6 | SRE fixes non-root file permissions and CI signing | Reviewed Dockerfile, source, signer attestation | Root-cause remediation |
| T7 | New trusted digest `C` canary-deployed hardened | GitOps revision, Pod UID/`imageID`, app SLO | Verified recovery within approved scope |
| T8 | Production rollout after approval and runtime review | Policy/runbook, events, telemetry | Never extrapolate from sandbox without release gate |

`U`, `S`, and `C` are **descriptive symbols**, not real hashes. Never use `image:latest` in place of those subjects in evidence tables.

### 18.3. Why `privileged: true` Is the Wrong Fix

An app writing temp files never needs privileged mode. Instead of granting broad host/kernel rights, fix **Dockerfile ownership, `runAsUser`/`runAsGroup`, writable `emptyDir`**, and mount permissions while keeping `allowPrivilegeEscalation: false`, `drop: ["ALL"]`, and `seccomp: RuntimeDefault`. CI PodSpec checks must fail whenever a developer adds `privileged`, whether the image is signed or unsigned. If an app cannot run non-root, redesign the image rather than weakening the namespace PSS.

### 18.4. Why Signing Image `U` Afterward Is Insufficient If the Builder Was Compromised

A signature binds a signer to an artifact digest; it **does not certify** the source/build system was uncompromised. If a CI runner, source commit, signing identity, or dependency supply chain is suspected compromised, investigate and rebuild from trusted source/builders, revoke compromised trust, and verify provenance. Never use a suspect signer to "re-sign `U`" just to pass policy.

### 18.5. What If `payments-app` Policy Were `warn` Only?

A signed/privileged Pod would be admitted, leaving CI and runtime as the final barriers. That is a **prevention failure**, even with audit warnings. The platform owner must enforce `enforce=restricted` through a reviewed rollout, prevent tenants from editing Namespace labels, and audit old Pods. Never use this lab to alter live production labels directly.

### 18.6. What If Unsigned-Only Failed Because of a Registry Outage?

That is not proof that "unsigned images are blocked by the signer rule"; it is a **dependency failure**. Run the signed-positive control simultaneously and collect registry errors and webhook health metrics. Once connectivity/trust recovers, re-run both negative and positive tests; if fail-closed denies both during an outage, the availability policy works while the signature rule remains unverified.

### 18.7. What If the New Deployment Object Succeeds Yet Zero Pods Appear?

That likely reflects PSA enforcement at Pod creation (controller-level feedback delay), not necessarily an image verifier ignoring Deployments. Inspect ReplicaSet events, `FailedCreate` reasons, CI rendered-manifest scans, and live Pod inventories. **Fail the release pipeline** when desired Pods fail to spawn/become Ready—never declare "deploy succeeded" solely from manifest acceptance.

### 18.8. Gherkin Acceptance Criteria for the Scenario

```gherkin
Feature: Admission validation for image trust and Pod security

Scenario: A valid signed image with a hardened Pod is admitted
  Given the sandbox namespace enforces the approved security policies
  And a benign image digest has a trusted signature and required provenance
  When a server-side dry-run creates a hardened Pod with that digest
  Then the admission request is allowed by all applicable policies
  And the test records exact digest, policy revision and signature identity

Scenario: An unsigned image is rejected independently of Pod hardening
  Given the PodSpec satisfies the restricted baseline
  And the sandbox image digest has no trusted required signature
  When an authorized server-side dry-run attempts Pod creation
  Then the image-verification policy denies the request
  And the denial source is not RBAC, schema validation or Pod Security

Scenario: A privileged Pod is denied independently of image trust
  Given a benign image digest passes signer verification
  When an authorized server-side dry-run requests privileged true
  Then Pod Security enforcement denies the Pod
  And the test records the restricted policy level and version

Scenario: Failing webhook dependency does not masquerade as a signature test
  Given the signature registry lookup is unavailable in a mocked test
  When the verifier cannot determine signature validity
  Then the test decision is INCONCLUSIVE for signature truth
  And the security/availability failure behavior is recorded separately

Scenario: Controller success does not hide failed Pod creation
  Given a Deployment template violates Pod Security Standards
  When the controller attempts to create its replica Pods
  Then the failed Pod creation is visible through events and status
  And release validation fails until safe Pods can be scheduled
```

These are **acceptance criteria**, not executed test results. In production, use controlled canaries and audits rather than deliberately submitting privileged Pods.

## 19. Evidence Schema, Coverage Metrics, and Security Reporting

### 19.1. Reports Must Distinguish "Rejected" from "Correctly Rejected"

A denied request carries value only when **the right control** rejected it:

- Unsigned image → image signature policy denies, not missing RBAC.
- Privileged signed Pod → PSA Restricted or approved config VAP denies, not a registry timeout.
- Wrong-signer signed Pod → signer identity policy denies, not a network TLS error.
- Signed hardened Pod → ALLOWed by all applicable policies, not failing schema or an all-deny webhook.

Record both **expected denial source** and **observed denial source** in test reports. When they diverge, mark `FAIL` or `INCONCLUSIVE` as appropriate—never equate every `403` with admission security PASS.

### 19.2. Standardized Test Record (Synthetic, Not a Kubernetes API Schema)

```json
{
  "schema": "org.example.admission.test/v1",
  "test_id": "IMG-NEG-01",
  "environment": "sandbox-cluster",
  "namespace": "admission-lab",
  "timestamp_utc": "2026-12-14T07:20:10Z",
  "request": {
    "resource": "pods",
    "operation": "CREATE",
    "dry_run": true,
    "pod_fixture_id": "deny-unsigned-image",
    "image_reference": "registry.example.invalid/training/unsigned@sha256:PLACEHOLDER"
  },
  "policy": {
    "image_verifier_revision": "demo-policy-v1",
    "psa_enforce_level": "restricted",
    "psa_version": "v1.XX",
    "signer_trust_revision": "demo-trust-01"
  },
  "expected": {
    "decision": "DENY",
    "denial_source": "image-policy",
    "reason": "required trusted image signature missing"
  },
  "observed": {
    "decision": "NOT_RUN",
    "denial_source": "NOT_OBSERVED",
    "http_status": null
  },
  "final_test_status": "NOT_RUN",
  "evidence_reference": "REPLACE_WITH_RESTRICTED_SANDBOX_REPORT"
}
```

**This report is not live test output.** Timestamp, policy version, and namespace are illustrative; `observed=NOT_RUN` explicitly prevents anyone from treating it as executed. Never store private signing keys, bearer tokens, registry passwords, or raw Kubernetes Secrets.

### 19.3. Metrics for Monitoring Admission Policies

| Metric / Indicator | Meaning | When to Inspect |
|---|---|---|
| `admission_requests_total` by policy/scope | Request volume and coverage | During rollouts / migration scaling |
| `admission_denied_total` by reason | Intentional denial trends | Spikes after policy changes |
| `admission_warn_total` | Non-enforcing warnings | Before enabling `enforce` |
| `admission_webhook_errors_total` | Webhook call failures/timeouts | Distinguishing denial vs. dependency |
| `admission_latency_seconds` p95/p99 | Availability/scale impact | Cluster autoscaling, Job bursts |
| `signature_verification_failure_total` | Policy mismatches or lookup issues | Signature/trust updates |
| `registry_lookup_errors_total` | Registry/auth/network dependencies | Avoid assuming unsigned |
| `policy_exemptions_total` | Bypasses by owner/TTL | Exception reviews |
| `policy_revision_drift` | Replicas/namespaces running different versions | Canary/rollout |
| `pod_create_failed_events` | Controllers failing to spawn Pods | Release pipeline feedback |
| `unsigned_image_running_instances` | Running Pods failing current trust policy | Runtime inventory/incidents |

Metric names are **logical suggestions**, not official Prometheus metric names for Kubernetes or Kyverno. Keep label cardinality bounded: do not embed Pod UIDs, full image digests, or Subject IDs in every time series; store granular details in authorized logs/traces. Consult component-specific docs for exact native metrics.

### 19.4. Policy Drift Must Be Treated as a Finding

A Namespace losing its `enforce` label, a VAP Binding pointing elsewhere, an unapproved trust key swap, a webhook `failurePolicy` flipping to `Ignore`, a Kyverno exception lacking expiry, or a bypassed CI check is **security configuration drift**. Monitor via GitOps diffs, API audits, policy status, and regression suites. Never allow developers to edit webhooks or Namespace labels like ordinary app configs.

### 19.5. Exit Criteria and Failure Actions

| Outcome | Meaning | Action |
|---|---|---|
| All isolated negative + positive PASS | Controls operate within tested scope | Proceed to runtime/canary verification |
| Unsigned negative ALLOWed | Image trust prevention FAIL | Hold release; audit policy/binding/scope and trust |
| Privileged negative ALLOWed | Pod config prevention FAIL | Check PSA `enforce`/exemptions, policy mode/namespace |
| Signed positive DENYed | Availability/policy regression | Diagnose registry/signer/PSA/RBAC without dropping security |
| Network/timeouts `INCONCLUSIVE` | Unreliable dependency | Restore/re-test sandbox; assess risk gap |
| Runtime `imageID` mismatch | Unclear artifact identity | Hold release; investigate mutation/pull/runtime |
| Existing Pods still unsigned | Legacy exposure | Inventory and execute controlled rollout/IR plan |

### 19.6. Why a Dashboard With Only "Denied Request Count" Is Insufficient

It does not show **who was denied by which policy**, why, whether PodSpecs were valid, whether namespaces matched, how signer trust stands, or whether a fail-open policy is skipping requests. Low denials might mean low traffic—or a dead policy; high denials might mean an outage. Combine **denial causes + positive controls + hook/policy health + CI/runtime evidence**.

## 20. From Test Failure to Remediation and Incident Response

### 20.1. Triage Before Remediation

| Signal | Classification | Primary Owner | Top Priority |
|---|---|---|---|
| Unsigned-only Pod **ALLOWed** in signer-required scope | Security control bypass | Supply-chain security / platform | Hold affected release; audit verifier/binding/scope |
| Privileged-only Pod **ALLOWed** despite Restricted enforce | Security configuration failure | Kubernetes platform / SRE | Audit PSA labels/version/exemptions and existing Pods |
| Signed/hardened positive **DENYed** post-policy change | Availability/policy regression | Platform/SRE + signer owner | Check registry/TLS/trust/errors; controlled policy rollback |
| Webhook timeout with `failurePolicy: Ignore` | Potential fail-open gap | Platform + security | Triage availability, confirm actual exposure, restore verifier |
| Webhook timeout with `failurePolicy: Fail` | Potential rollout outage | Platform / SRE | Restore service safely; watch Pod creation backlog |
| Signer cert untrusted after key rotation | Trust mismatch | Supply-chain / KMS owner | Verify exact issuer/subject/key root and rollout revisions |
| Pod `imageID` differs from approved digest | Runtime/release identity drift | Runtime/registry/SRE | Preserve metadata; inspect mutation/pull/cache and platform map |
| Pre-existing Pods running unsigned digest | Legacy runtime exposure | SRE / IR | Controlled replacement/containment, not admission edit alone |
| Many ownerless policy exceptions | Governance gap | Security | Freeze/audit exceptions, expiries, and approvals |

### 20.2. Never Disable the Verifier to Fix a Rollout

When a signed-positive Pod fails due to a registry outage, the tempting shortcut is flipping webhook `failurePolicy=Ignore` or dropping signature checks. That opens the door to unsigned images and worsens incidents. Follow the proper sequence: **preserve evidence, classify error type, restore registry/trust/TLS or fail over to an approved mirror, test positive+negative in sandbox, and alter policies only via emergency risk approval**. For urgent recovery, use a verified trusted digest under a narrow, TTL-bound exception.

### 20.3. When an Actual Bypass Is Discovered

1. Open an **incident/case ID** recording affected namespace, policy, image digest, owner, Pod UID, and timestamp.
2. Preserve Kubernetes audits, **redacted** admission webhook logs, CI manifest/registry signature evidence, controller conditions, and actual Pod `imageID`s.
3. Determine bypass scope: labels/exemptions, resources/operations, webhook errors, trust material, mirrors, ephemeral/sidecar paths.
4. Hold affected release lanes per owner approval; no need to halt all cluster CI if confined to one repo/namespace.
5. Fix trust policy/binding/PSA/mutator or source manifest; run isolated negative + positive tests in sandbox.
6. Inventory running Pods; existing unsigned images or `securityContext` violations require **separate** handling and do not vanish when policy updates.
7. If a signing key or build system was compromised: revoke signing identities, rebuild from trusted sources, rotate secret/registry tokens, and assess exposure windows.
8. Correlate eBPF/Falco/CNI/app telemetry to investigate post-deploy behavior in high-risk cases—never treat admission proof as runtime proof.
9. Re-verify and close with risk owner, root cause, regression suite, exception expiry, and evidence retention.

### 20.4. Never Spin Up a Privileged Debug Pod to Investigate

An unsigned or privileged app Pod is no excuse to launch a privileged debug Pod mounting the host filesystem or CRI socket. That expands blast radius and risks destroying forensic evidence. Use **trusted node security agents / IR workflows** with proper authorization and auditing, or inspect Pod metadata and controller events within scope. If nodes need rebuilding, isolate workloads and preserve evidence per SRE/IR runbooks.

### 20.5. "Quick" Stress Loops Can Cause Outages If Unbounded

Never loop to create thousands of Pods or flood admission webhooks with random payloads in production to test reliability. That load can saturate the API server/admission path and disrupt scheduling. Performance testing requires an **approved dedicated sandbox/load profile** with SRE monitoring/quotas, thresholds, stop conditions, and cleanup—never a negative security lab.

### 20.6. Post-Remediation Regression Must Not Re-Run Only the Failed Case

After fixing an unsigned denial, re-run signed positive, wrong signer, digest mismatch, provenance checks, namespace exceptions, VAP/PSA controls, webhook failure paths, and runtime image inventories. After fixing a privileged denial, still test the image verifier. Any policy change can trigger **side effects** on sibling controls or availability; a full regression suite proves scope integrity.

## 21. Common Misconceptions in Admission Validation

| Misconception | Reality to Understand | Proper Verification |
|---|---|---|
| "An image with a digest is signed." | Digests identify content, not signers | Verify signature against exact digest and trusted identity |
| "A `signed` tag proves a signature." | Tags are mutable with zero cryptographic semantics | OCI signatures/attestations + trust policy |
| "A valid signature from any signer is allowed." | Signer may lie outside the allowlist | Verify issuer/subject/key against policy |
| "Valid signature means zero CVEs." | Signatures do not replace vulnerability scanning | Separate SBOM/CVE/provenance checks |
| "Image A's signature works for Image B in the same repo." | Different subject digests fail matching | Exact-digest negative test |
| "Cannot fetch signature means image is definitely unsigned." | Registry/trust/network/referrers may be failing | Separate transport vs. trust errors |
| "Kubernetes PSA Restricted blocks unsigned images." | PSA validates Pod config, not OCI artifacts | Image verifier negative test |
| "VAP/CEL automatically queries registries and verifies Cosign." | CEL evaluates request/params, not remote crypto by default | Separate cryptographic verifier |
| "Kyverno installed means `verifyImages` is active." | Requires policy, version, attestors, scope, `Enforce` | Policy inventory + signed/unsigned tests |
| "`Warn`/`Audit` equals rejection." | Only enforcement `Deny` blocks requests | Live label/binding modes and negative responses |
| "`failurePolicy: Fail` proves the image is unsigned." | It can deny due to webhook errors | Error class, registry health, and signed positive |
| "`failurePolicy: Ignore` is always safe for uptime." | It can bypass controls during webhook outages | Failure-mode risk-owner decision |
| "`Deny` and `Warn` in one VAP binding is valid." | That combination is disallowed | Use `Deny + Audit` or `Warn + Audit` properly |
| "Namespace labels are decorative metadata." | PSA and policy selectors rely on labels | Protect via RBAC/admission; audit changes |
| "Developers can add `verify=true` to Pods for protection." | Self-selected labels are easily omitted/skipped | Platform-controlled scope |
| "One exempt ServiceAccount carries no risk." | Exemptions can let controller-created workloads bypass | Exact exemption ownership and expiry |
| "One negative Pod with three violations proves all three checks." | The first policy may reject before others run | Isolate one field per test with signed baseline |
| "Kubeconfig lacks create Pods, so `Forbidden` is PSA PASS." | RBAC blocks prior to admission | Verify principal and denial source |
| "A webhook timeout makes a negative test PASS." | Dependency-error denial does not prove the rule | Signed-positive control and error logs |
| "No positive control needed since we only want DENY." | Misconfigured all-deny makes every negative appear to pass | Signed/hardened positive request |
| "`kubectl --dry-run=client` tests admission." | Client dry-run skips the API admission path | Approved server-side dry-run |
| "Server dry-run starts a container to test seccomp." | Does not persist or start Pods | Verify runtime telemetry separately |
| "Server dry-run works regardless of webhook `sideEffects`." | Webhook `sideEffects` determines dry-run support | Check webhook spec and response |
| "Deployment `apply` succeeding proves Pods will run." | Controller Pod creation can be denied | ReplicaSet/Job events, Pod status |
| "Policy matching `pods` covers every CRD automatically." | Operators spawn Pods later; CRD paths differ | Rendered templates + final Pod admission |
| "Main container signed means init/ephemeral are signed." | Image refs are independent | Test all container types/subresources |
| "Having `imagePullSecret` means signature verification." | Pull auth differs from signer trust | Cryptographic attestor policy |
| "`imagePullPolicy: Always` enforces signed images." | Runtime pull/resolve does not verify signatures | Admission signature policy |
| "Enabling a new policy deletes running unsigned Pods." | Admission typically checks new requests only | Runtime `imageID` inventory/rollout |
| "Pod name and image tag suffice for forensics." | Names/tags are mutable; runtime uses distinct IDs | Pod UID/`containerID`/immutable digest |
| "`imageID` always equals the index digest verbatim." | Multi-arch/index/manifest resolution differs | OCI index-child mapping |
| "Policy denial via mirror proves upstream is unsigned." | Mirrors may omit signatures/referrers | Verify source/mirror transport and trust |
| "Blocking one registry blocks all aliases." | Mirrors/other repos can serve the same digest | Canonical digest and trust scope |
| "Zero DENYs means the policy is definitely broken." | May simply reflect zero negative requests | Synthetic positive/negative controls |
| "Many DENYs means the cluster is secure." | Could be an all-deny outage or wrong source | Reason breakdown and positive controls |
| "Zero alerts post-rollout means zero untrusted images." | Metrics/coverage/exceptions may have gaps | Controller/runtime inventory and admission audit |
| "Writing Gherkin tests means integration tests ran." | Gherkin defines acceptance criteria | Execution evidence/test reports required |
| "Policy YAML in Git means active in cluster." | Binding/selector/engine rollout may be broken | Live API state and per-namespace responses |
| "Run any unsigned Pod live to see how risky it is." | Could execute malicious workloads | Offline fixtures / sandbox dry-run only |
| "Passing staging proves production behaves identically." | Versions/trust/labels/HA/mirrors differ | Compare policy/runtime profiles and post-deploy evidence |
| "Rolling back to an older policy is always safe." | Older policies may allow bypasses or compromised signers | Reviewed rollback with incident restrictions |

## 22. Admission Security Validation Acceptance Checklist

### 22.1. Preflight and Permissions

- [ ] Test only in the owner-confirmed sandbox cluster/Namespace; never rely solely on kubeconfig context name.
- [ ] Tester has RBAC for server-side dry-run in the approved Namespace; otherwise record `NOT_AUTHORIZED`.
- [ ] Namespace PSA `enforce` and pinned `enforce-version` verified, not confused with `warn`/`audit`.
- [ ] Image verifier/policy engine/Binding revisions, webhook health, and trust roots recorded.
- [ ] Namespace/object selectors, exemptions, and policy scope platform-controlled, not tenant self-selected.
- [ ] No live privileged Pods created, no webhook/Namespace label tampering, no secret values logged.
- [ ] Synthetic image fixtures carry exact digests, signer issuers/subjects, attestations, and platform metadata.
- [ ] Positive signed fixture exists and is reachable in the sandbox, not just a placeholder digest.
- [ ] CI actor/test account scoped to exact authorized namespace, operation, and minimal privileges.
- [ ] Owner maintains a **safe** rollback plan that never re-enables revoked signer trust.

### 22.2. Image Signatures and Provenance

- [ ] Signed/hardened Pod receives positive ALLOW in the same scope.
- [ ] Known unsigned/hardened Pod is DENIED by the image verifier for missing required signature.
- [ ] Image signed by untrusted identity is DENIED, not merely checking signature presence.
- [ ] Signature subject digest mismatch is DENIED; signature reuse rejected.
- [ ] Keyless issuer/subject mismatch is DENIED against exact identity allowlist.
- [ ] Required provenance/SBOM attestation subject/issuer/builder checks tested if required by policy.
- [ ] OCI index/child manifests/architectures and mirror/referrer coverage determined.
- [ ] Image tag resolution/digest-pinning and actual `imageID` verified to prevent TOCTOU.
- [ ] Registry/network/TLS/timeout errors separated from "signature missing."
- [ ] Signer trust rotation/revocation/cache TTL reviewed after incidents or version upgrades.
- [ ] Image trust tests have distinct **denial sources**, unmasked by PSA/RBAC/schema errors.

### 22.3. Violating Pod Configurations

- [ ] Signed Pod setting only `privileged: true` DENIED by PSA or config VAP.
- [ ] Signed Pod setting only `hostPID: true` DENIED.
- [ ] Signed Pod setting only `hostIPC: true` DENIED.
- [ ] Signed Pod setting only `hostNetwork: true` DENIED.
- [ ] Signed Pod using `hostPath` (even `readOnly`) DENIED in app Namespaces.
- [ ] Overly broad capabilities or missing `drop: ["ALL"]` denied per PSS Restricted/matching policy.
- [ ] `allowPrivilegeEscalation`, `runAsNonRoot`, and seccomp rules verified for the **exact version**.
- [ ] Main/init/sidecar/ephemeral containers and subresources included in scope.
- [ ] Best practices outside PSS (`readOnlyRootFilesystem`, digest format, approved registries) enforced by **separate policies**; never misattributed to PSA.
- [ ] Negative fixtures isolate **one violation** when certifying a specific rule.
- [ ] `volumeMounts` checked against `volumes` by exact name so `hostPath` aliases are not missed.

### 22.4. Admission Behavior and Coverage

- [ ] Documented `failurePolicy`/`timeoutSeconds`/HA; no accidental fail-open.
- [ ] Webhook `sideEffects` supports dry-run if labs use server-side dry-run.
- [ ] Positive ALLOW / negative DENY attributed to exact source (RBAC, schema, PSA, VAP, image verifier).
- [ ] Missing Bindings, Namespace selector drift, and exemptions tested/monitored.
- [ ] Controller template tests and `FailedCreate` events tracked, not just Deployment create responses.
- [ ] External registry/mirror/trust unavailability marked `INCONCLUSIVE` and handled as dependency errors.
- [ ] CI/GitOps policy source-of-truth protected against unlogged emergency manual edits.
- [ ] Regression suite runs on Kubernetes, Kyverno/verifier, CRI/registry, signer, or Pod API changes.
- [ ] `Warn`/`Audit` modes never mistaken for `Deny` enforcement.
- [ ] Mutating admission cannot swap an image to an unverified digest.
- [ ] Webhook/VAP namespace selectors cover all app namespaces, not just the lab namespace.

### 22.5. Runtime, Monitoring, and Response

- [ ] Actual running Pod UID/`containerID`/`imageID` mapped to approved OCI digest/platform manifest.
- [ ] Existing unsigned/privileged Pods inventoried with clear remediation/exceptions; enabling admission alone is insufficient.
- [ ] Image signing and Pod Security reconciled with vulnerability/SBOM/CI provenance.
- [ ] Runtime event/LSM/seccomp/CNI telemetry has matching coverage and privacy controls.
- [ ] On policy bypass or unsigned ALLOW, IR runbook, scoped release freeze, and trusted rebuild exist.
- [ ] Negative image tests never execute untrusted containers in production.
- [ ] Audit retention, redacted denial evidence, policy revisions, UTC timestamps, owners, runners, and confidence captured.
- [ ] Exceptions have owners/expiries and cannot be abused by unintended workloads.
- [ ] Overall status is PASS only when positive + negative + source attribution complete; gaps stay `INCONCLUSIVE`/`NOT_RUN`.
- [ ] On compromised signature trust, policy caches/trust-roots and live Pods are re-audited.
- [ ] Service SLOs, rollout errors, and Pod availability verified after policy updates.

### 22.6. Four-Lab Output Matrix

| Lab | Method | Minimum Evidence | Claim Scope |
|---|---|---|---|
| A | Synthetic JSONL + offline `jq` | 15 records, 11 PASS / 1 FAIL / 3 INCONCLUSIVE, reason classification | Test logic and attribution discipline |
| B | **Optional** sandbox server-side dry-run | Image/PSA signed positive, unsigned/wrong-signer/config negatives, exact denial source | Admission path for exact Namespace/policy revision |
| C | Static CI/JSON/manifest checks | Rendered objects, rule evaluation, missing-field coverage | Desired Pod template logic, not live signatures |
| D | Failure-mode tabletop | Registry outage, warn-only, `FailedCreate`, tag TOCTOU decisions | Risk reasoning, not live cluster measurement |

## 23. Self-Assessment Questions and Suggested Answers

### Question 1. How do PSA Restricted and an image verifier differ?

**Answer:** PSA checks Pod configuration against PSS; an image verifier checks trusted OCI artifact signatures/attestations against digest/signer policy. A hardened Pod with an unsigned image can pass PSA yet fail the image verifier. A signed image with `privileged: true` can pass image verification yet be denied by PSA.

### Question 2. Why is a positive control needed when testing unsigned images?

**Answer:** If the webhook is down, configured as deny-all, or registry credentials fail, all Pods (including signed ones) get denied. A signed/hardened positive must pass in the same scope and policy revision; only then does an unsigned/hardened negative denied by **the exact image verifier** prove the rule.

### Question 3. If a signed image is DENIED for wrong issuer, does that mean the cryptographic signature is invalid?

**Answer:** Not necessarily. The signature may be cryptographically valid for some actor's key/certificate, yet that actor is not in the **trusted issuer/subject allowlist**. Cryptographic validity and **release authorization** are two separate checks.

### Question 4. Under `warn=restricted` only, is a privileged Pod blocked?

**Answer:** Not by PSA warn alone; `enforce=baseline`/`restricted` is required per policy and version. Warning/audit assist migrations without blocking. If an independent image verifier denies the image, that reflects image trust, not PSA enforcement.

### Question 5. Why does a Pod rejected with RBAC `Forbidden` not prove unsigned signatures are blocked?

**Answer:** A caller lacking `create pods` is rejected at authorization **before** the image verifier runs. Negative security tests must run as an actor with valid sandbox permissions, with denial source pointing to the image policy.

### Question 6. Why is server-side dry-run safer than deploying a live negative Pod?

**Answer:** `dryRun=All` does not persist the Pod, so no image or privileged process runs. It can still invoke admission webhooks and remote registries, so run it only in authorized sandboxes with proper `sideEffects` support. It does not check image pulls or runtime kernel enforcement and does not guarantee live rollouts.

### Question 7. If `kubectl create --dry-run=server` reports an image verifier timeout, how should it be scored?

**Answer:** **`INCONCLUSIVE`** regarding whether the image is signed. You may note fail-closed availability behavior if rejected, never "unsigned negative PASS." Check registry/trust/cert/webhook health, then re-run both positive and negative tests once the dependency recovers.

### Question 8. Does a VAP check `image.contains('@sha256:')` verify signatures?

**Answer:** No. It merely checks a substring in the image field and can be bypassed with non-standard formats. VAP/CEL neither queries registries nor validates Sigstore signatures. A cryptographic verifier enforcing resolver-verified immutable digests is required.

### Question 9. Does a signed image index guarantee every platform image was verified?

**Answer:** Depends on policy subjects and OCI mapping. Indexes and child manifests have distinct digests; verifiers may check only the index or enforce child constraints too. Tests must record **index digest, platform-specific digest, trust policy, and actual runtime `imageID`**, never comparing digests out of context.

### Question 10. If a Pod is both unsigned and privileged, does one DENY prove both controls?

**Answer:** No. The first policy may reject before the second runs. Run **unsigned-only/hardened** expecting image policy deny and **privileged-only/signed** expecting PSA deny. Afterward, use a combined test to confirm no unexpected allow path exists.

### Question 11. A Deployment was created by the API server, yet 0 replicas are Ready: is that a signature bypass?

**Answer:** Not necessarily. PSA `enforce` runs at Pod creation; ReplicaSets may hit `FailedCreate` from signature/PSA policies. Inspect controller events and Pod creation attempts. CI should render and validate pre-deploy to surface issues earlier.

### Question 12. Why does `imagePullPolicy: Always` not replace signature admission?

**Answer:** Pull policy governs resolving/pulling/caching when kubelet starts containers—not verifying signers, issuers, or provenance. Mutable tags still expose TOCTOU risks; policies should pin verified digests and cross-check runtime `imageID`.

### Question 13. Should you flip webhook `failurePolicy=Ignore` so signed images deploy during a registry outage?

**Answer:** Never arbitrarily. That introduces a fail-open risk letting unsigned images slip through. IR/SRE/security owners must evaluate alternate registries/trust/caching, restore the verifier, use a scoped TTL-bound break-glass exception if truly needed, and re-test. Never enable cluster-wide `Ignore` for a lab.

### Question 14. Does a valid signature prove a Kubernetes Pod has no privilege escalation?

**Answer:** No. Signatures establish artifact subject/signer trust, not PodSpec `securityContext`. You still need PSA/VAP, Linux capabilities, seccomp/LSMs, least-privilege RBAC, NetworkPolicy, and runtime monitoring.

### Question 15. When may a test suite report `PASS`?

**Answer:** When **fixtures actually executed within scope**, signed/hardened positives ALLOW, isolated negatives DENY from **the exact expected control**, verification dependencies are healthy, policy revisions/scope/exemptions are documented, runtime identities are checked where required, and zero unknown gaps remain. On parser/dry-run/registry failures, use `NOT_RUN`/`INCONCLUSIVE`; **"written tests" do not equal "executed tests."**

### Question 16. If a Namespace is exempted from PSA, is signed image verification enough?

**Answer:** No. Signer trust does not constrain `privileged`, `hostPID`, `hostPath`, or capabilities. Infrastructure namespaces with exemptions need explicit owners, specialized controls, and node isolation; app Namespaces should not use blanket exemptions. Even blocking unsigned images leaves elevated Pod configs dangerous.

### Question 17. When a new production policy turns on, do running Pods with unsigned images disappear automatically?

**Answer:** No. Admission checks new in-scope requests without stopping existing processes. Inventory live Pod UID/`imageID`/node, update controller templates/GitOps revisions, and roll out replacements under SRE/IR approval. Deleting tags from registries does not stop running instances either.

### Question 18. How do you know "signature missing" is not a mirror issue?

**Answer:** Compare subject digest, source registry vs. mirror, OCI referrers, verifier transport/auth errors, trust stores, caches, and artifact distribution. If the upstream registry holds the signature while the mirror lacks referrers, that is a **distribution/verification availability gap**, not proof the image is unsigned; resolve and re-test per policy.

### Question 19. What should be done if the image verifier inspects only `containers[]`?

**Answer:** Audit init/sidecar/ephemeral container images, API subresources, and controller CRDs; expand policy coverage and add regression tests per product/version. Never deploy real privileged ephemeral containers in production to test; use offline `AdmissionReview` fixtures or approved sandboxes.

### Question 20. Is a policy stuck in deny-all "safer" and acceptable as PASS?

**Answer:** No. Deny-all causes outages and proves nothing about classifier accuracy. A secure system must **simultaneously block violations and admit compliant workloads**, making positive controls and availability/latency metrics mandatory.

## 24. Technical References and Version Verification

### 24.1. Kubernetes Admission, Pod Security, RBAC, and Image Lifecycle

1. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission chain, built-in plugins, and effects on workload resources.
2. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): versioned Baseline/Restricted fields including privileged, host namespaces, `hostPath`, capabilities, seccomp, and non-root.
3. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): Namespace `enforce`/`audit`/`warn`, policy version pinning, exemptions, and controller behavior.
4. [Kubernetes — Enforce the Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/): using Namespace labels and differences across modes.
5. [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL validation, `ValidatingAdmissionPolicyBinding`, `validationActions`, and `failurePolicy`.
6. [Kubernetes — ValidatingAdmissionPolicy API v1](https://kubernetes.io/docs/reference/kubernetes-api/admissionregistration/validating-admission-policy-v1/): schema, resource matching, and failure semantics.
7. [Kubernetes — ValidatingAdmissionPolicyBinding API v1](https://kubernetes.io/docs/reference/kubernetes-api/admissionregistration/validating-admission-policy-binding-v1/): binding scope and `Deny`/`Warning`/`Audit` combinations.
8. [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/): validating/mutating webhook configurations, timeouts, side effects/dry-run, and failure policies.
9. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): distinguishing authorization denials from admission policy denials.
10. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image tags/digests, `imagePullPolicy`, manifest index/architecture, and kubelet image lifecycle.
11. [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): request audit records and privacy/retention considerations.
12. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): controller rollouts, ReplicaSets, desired/available replicas, and conditions.

### 24.2. Image Trust, OCI, and Policy Engines

13. [OCI — Image Format Specification](https://github.com/opencontainers/image-spec/blob/main/spec.md): image manifests, configs, layers, descriptors, and digest identity.
14. [OCI — Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md): multi-platform image indexes, child manifests, and platform descriptors.
15. [OCI — Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): registry manifest API, content-addressed references, and distribution behavior.
16. [Sigstore — Cosign Verify](https://docs.sigstore.dev/cosign/verifying/verify/): checking cryptographic signatures, public-key/keyless certificate identities, and OCI image verification.
17. [Sigstore — Overview](https://docs.sigstore.dev/): components/trust model, certificates, transparency, and artifact signing; configure trust roots per deployment profile.
18. [Kyverno — Verify Images](https://kyverno.io/docs/policy-types/cluster-policy/verify-images/): `verifyImages`, attestors, digest pinning, signature/attestation verification, and generated controller rules. **Use the exact schema for your running Kyverno version.**
19. [Kyverno — Policy Testing](https://kyverno.io/docs/testing/policies/): testing rules/fixtures before enforcement.
20. [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/): policy-as-code config, constraints, and admission scope; does not include remote OCI signature verification by default.
21. [SLSA — Supply-chain Security Framework](https://slsa.dev/spec/): provenance, trusted builders, and artifact subjects for release gates.

### 24.3. Criteria for Using Official Documentation

- **Pin exact versions:** Kubernetes server minor, PSA policy version, Kyverno/Gatekeeper/Sigstore verifier versions, CRI/runtime, and registry implementation.
- **Never copy blindly:** APIs/feature gates like VAP, image volumes, native sidecars, or Windows-specific PSS behavior can vary across minor versions.
- **Verify trust material:** Fulcio/Rekor/TUF roots or private CA/key trust require exact issuer/subject/expiry/revocation rules; never use a global "any signer."
- **Read admission failure semantics:** `failurePolicy: Ignore/Fail`, webhook `sideEffects`, timeouts, and `validationActions` govern what a `DENY` actually means.
- **Bind results to actual scope:** a passing test applies strictly to the documented fixture, policy revision, namespace, cluster, image subject, and timestamp.
- **Avoid destructive actions:** policy, Namespace, and negative Pod examples here are for review or sandbox dry-run only—never instructions to alter production.

## Conclusion

**Effective admission validation must proactively test both "should be rejected" and "must be accepted" cases in a safe environment.** For unsigned images, prove the **image signature/verifier policy rejects the exact OCI digest for lacking a trusted signature/identity/provenance**—not merely API errors from missing RBAC, registry timeouts, or Pod misconfigurations. For violating Pods, prove **PSA/VAP/config policies deny exact fields like `privileged`, `hostPID`, `hostIPC`, `hostNetwork`, or `hostPath`** while a trusted image passes the verifier.

A practical workflow follows **policy scope preflight → signed/hardened positive baseline → isolated unsigned/wrong-signer negatives → isolated privileged/host-path/namespace negatives → failure-mode and exception tests → CI rendered-manifest checks → live Pod `imageID`/rollout evidence → regression and auditing**. Every step records expected, observed, denial source, version, owner, timestamp, and status (`PASS`/`FAIL`/`INCONCLUSIVE`/`NOT_RUN`). Never report PASS when only warnings fired, when RBAC rejected, when the registry was unreachable, or when a negative Pod never reached the verifier.

In **`DEVSECOPS_CONTAINER_SECURITY`**, admission sits as a preventive gate between the software supply chain and Kubernetes runtime: **OCI digests + trusted signers/provenance + Pod Security Restricted + least-privilege controls** must work together. Pods launched before policy changes still demand **runtime inventory, monitoring, and incident response**. **Never run real unsigned images or real privileged Pods in production to prove policies**; use synthetic data, read-only checks, and approved server-side dry-runs as practiced in the labs. When data is insufficient, report **`INCONCLUSIVE`** rather than guessing or masking gaps behind a misattributed `DENY`.
