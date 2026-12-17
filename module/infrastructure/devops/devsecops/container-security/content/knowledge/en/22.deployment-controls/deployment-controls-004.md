# Policy for Checking Allowed Images, Registries, and Digests

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Deployment Controls  
> **Topic:** Policy for checking allowed images, registries, and digests  
> **Purpose:** Allow workloads to run only container images originating from trusted sources, carrying immutable identifiers, scanned, and approved; enforced end-to-end from the release pipeline through Kubernetes admission and runtime.

## 1. Opening Scenario and Learning Objectives

A team deploys Deployment `payments-api` via the manifest:

```yaml
containers:
  - name: api
    image: registry.corp.example/apps/payments:stable
```

The pipeline inspected and scanned the image tagged `stable` in the morning. By afternoon, `stable` was pushed again pointing to a new, unverified manifest. One node had the old image cached; another node pulled the new image. Both Pods report the identical image name `payments:stable` in PodSpec while actually running **two different artifacts**. If an attacker compromises push rights or alters policy, the risk escalates further.

The lesson asks not merely "does the image name come from an internal registry?", but:

1. **Which registry and repository** are permitted to supply images for this workload?
2. **Which digest** was reviewed, scanned, signed, and approved in the release?
3. **Who is the signer/trust identity**, and which metadata/attestations must exist?
4. **Does Kubernetes admission** reject every image outside the allowlist before Pod creation?
5. **Is runtime** genuinely executing the artifact approved by the pipeline?
6. If the registry, signing service, policy webhook, or admission cache fails, **how does the system fail**?
7. **Who can grant exceptions**, when do they expire, and how are they revoked?

Upon completion, learners can:

- Distinguish registry hostname, repository, tag, image digest, OCI manifest, OCI index, and runtime image ID.
- Design a **multi-dimensional allowlist**: registry + repository + digest + signer + provenance + environment + approval validity window.
- Explain tag mutability, tag-to-digest TOCTOU, `imagePullPolicy`/cached images, and registry mirror risks.
- Produce release records linking commit, build, scan, SBOM, attestation, signature, and deployed digest.
- Understand enforcement options: `ValidatingAdmissionPolicy` (CEL), webhooks, Kyverno/Gatekeeper, registry/network policy, and image verification engines.
- Protect `containers`, `initContainers`, native sidecars, injected sidecars, and `ephemeralContainers` (debug subresource).
- Design **deny-by-default** admission workflows separating test/audit/enforce and approved exceptions.
- Verify Cosign signatures using trusted keys or keyless OIDC identity/issuer without skipping the subject digest.
- Distinguish image index digests from per-platform manifest digests and check scans per architecture.
- Complete **8 labs** including tabletops, policy unit tests, and safe read-only checks on authorized clusters.
- Build checklists for rollouts, drift detection, registry outages, and incident response for unknown images running in a cluster.

**Scope:** Linux containers and Kubernetes are the primary examples. Container runtimes, registry products, cloud providers, and Kyverno/OPA versions differ; manifests with `example` domains and digest placeholders **must not be deployed verbatim**.

**Safety Rules:** All live Kubernetes/registry actions occur strictly within authorized lab clusters and registries. Never push to production registries, sign with unauthorized organizational keys, edit production policies, read real `imagePullSecrets` or tokens, run unknown images to test code execution, or disrupt admission with ad-hoc experiments. Learners without a sandbox can complete most labs using simulated policy data.

## 2. Threat Model: "Allowed Image" Is a Trust Decision

### 2.1. Assets to Protect

- Application code, customer data, credentials, Secret mounts, Pod ServiceAccount tokens.
- Worker nodes/kernels, runtime/CRI, registry credentials, and image layers.
- CI/CD pipelines, builders, commit history, build runners, attestations, and signatures.
- Release approvals, namespace policies, admission webhooks, and cluster-wide policy controllers.
- SBOM/vulnerability results, incident evidence, and rollback images.

### 2.2. Threat Actors and Failure Sources

- Developers inadvertently using `latest` or external registries.
- Attackers holding push/retag rights in a repository.
- Compromised CI runners building malicious images and signing with abused identities.
- Dependency hijacking or unintended base image changes.
- Admins/controllers able to modify Pod templates, webhooks, or namespace exceptions.
- Misconfigured registry mirrors/caches or unprotected TLS/credentials.
- Users permitted to attach ephemeral debug images to sensitive Pods.
- Operators rolling back to an image with severe CVEs still remaining on an allowlist.

### 2.3. Success Criteria

A Pod is admitted only when **every image reference in scope** satisfies policy for the namespace/environment specifically regarding registry, repository, digest, and trust evidence. Admission decides on the concrete artifact; runtime/pull paths are verified independently. When policy fails, unverified images must not silently enter production.

```mermaid
flowchart LR
    SOURCE["Source commit + protected branch"] --> BUILD["Trusted CI build"]
    BUILD --> SCAN["SBOM/CVE/license/provenance"]
    SCAN --> SIGN["Sign exact image digest"]
    SIGN --> REG["Approved OCI registry"]
    REG --> RELEASE["Approved digest + environment record"]
    RELEASE --> ADMIT["Kubernetes RBAC + admission verify"]
    ADMIT --> NODE["Kubelet/CRI pulls by digest"]
    NODE --> LIVE["Live imageID + telemetry"]
    LIVE --> AUDIT["Drift detection / incident / rollback"]
```

This diagram shows the target architecture; do not assume CI, admission, and kubelet share one trusted identity. Every arrow requires ownership, authentication, and evidence.

### 2.4. Single-Layer Policies Leave Gaps

| Single-Layer Policy | Blocks | Does Not Automatically Block |
|---|---|---|
| Registry name regex only | Images named from unapproved sources | Malicious image pushed into an approved registry |
| Digest pinning only | Tag changes after checking | Artifact malicious from the start or new CVEs |
| Signature check only | Images signed by untrusted signers | Compromised signer, wrong authorization, vulnerabilities |
| CVE scan only | Vulnerabilities per scanner/time | Secrets, provenance fraud, malicious logic, zero-days |
| `imagePullPolicy: Always` only | Stale cached image on start | Tag remains mutable; trusted signer unverified |
| `imagePullSecret` only | Pull auth when registry requires it | Admission does not know which image is approved |
| PSA Restricted only | Many Pod privilege misconfigs | Registry source, signatures, allowed digests |
| NetworkPolicy deny egress only | Certain network paths | Node-cached images, registry mirrors, host runtime paths |

**Conclusion:** An "image allowlist" is an artifact authorization decision, not a string match inside YAML.

## 3. Structure of an Image Reference and Canonicalization

### 3.1. Registry, Repository, Tag, Digest

Illustrative example:

```text
registry.corp.example:5000/platform/payments:2026.12.14
|-------------------------|----------------|
       Registry                 repository + tag

registry.corp.example:5000/platform/payments@sha256:<64_HEX_DIGITS>
|-------------------------|----------------|----------------------|
       Registry                repository         digest
```

- **Registry:** hostname (and port if specified) of the OCI registry, e.g., `registry.corp.example:5000`.
- **Repository:** path storing image manifests/layers, e.g., `platform/payments`.
- **Tag:** mutable alias like `v1.2.3`, `stable`, or `latest`.
- **Digest:** algorithm + hash bytes of the OCI manifest or index, typically formatted as `sha256:<64 lowercase hex>`.
- **Image ID:** runtime-reported identity, which may show a config digest or manifest/digest reference depending on CRI and version; **it does not always match the PodSpec digest string verbatim**.

A reference can carry both tag and digest: `name:tag@sha256:...`; per Kubernetes documentation, the **digest** is used to pull. Never rely on naive text comparisons thinking the tag determines the artifact.

### 3.2. A Tag Is Not an Artifact

```text
08:00 tag stable -> digest A (scanned and approved)
13:00 tag stable -> digest B (newly pushed, unreviewed)
17:00 node-1 already has A; node-2 resolves stable to B

All manifests say "stable" but actual bytes differ.
```

Tag pinning at `:v1.0.0` helps only if the registry enforces immutable tags **and** governance protects modification rights, yet remains less explicit than pinning digests in PodSpec. Digests identify hashed content; they do not approve that content.

### 3.3. Confusing Syntax Cases

```text
nginx                           # default registry and latest tag, disallowed for prod
docker.io/library/nginx:1.27    # explicit registry, still mutable tag
registry.corp.example/a/b:v1    # explicit registry+repo, still tag
registry.corp.example/a/b@sha256:<DIGEST> # immutable reference
registry.corp.example:5443/a/b@sha256:<DIGEST> # registry with port
registry.corp.example.evil.invalid/a/b@sha256:<DIGEST> # DIFFERENT registry
registry.corp.example/a/b:v2@sha256:<DIGEST> # digest governs pull
```

Hosts and repositories must be parsed using **OCI/Docker reference grammar**, never by splitting on the first `:` since hostnames can include `:port` and IPv6 has distinct syntax. Avoid treating `strings.HasPrefix(image, "registry.corp.example")` as trusted-source verification: `registry.corp.example.evil.invalid` still matches that prefix.

### 3.4. Canonicalization and Aliases

A policy engine should:

1. Parse image references using a stable grammar.
2. Resolve canonical registry hostname/port, including default registry for shorthands if allowed.
3. Normalize repository paths and handle references missing registry/tag.
4. Separate tag and digest, enforcing digest format/algorithm allowlists.
5. Compare **exact full hostnames**, never prefixes.
6. Match repositories by path segment/tenant ownership, never `startswith("/team")` which accepts `/team-evil`.
7. Validate digests as full 64-hex `sha256` per policy, disallowing truncated/unknown algorithms.
8. Bind the image digest to an **approved** repository/registry or cryptographic attestation.
9. Record raw reference + canonical parsed fields + policy version in audit logs.

For mixed-case hostnames/repositories, default ports, aliases, IDNA, registry mirrors, and alternative naming schemes, use a runtime-appropriate canonical image reference library instead of hand-rolling fragile parsers. Never blindly lowercase **repositories** if the registry/spec forbids it.

## 4. Digest Pinning: Immutable, Yet Not Sufficiently Trustworthy

### 4.1. Digests Bind to Manifest Content

An OCI digest hashes the bytes of a manifest or index. When manifest contents change, the digest changes. Container layer/config digests are separate objects; one image has multiple digests across OCI layers.

```text
Image reference:
  registry.corp.example/apps/api@sha256:INDEX_DIGEST

OCI Image Index (multi-platform):
  linux/amd64 -> manifest sha256:AMD64_DIGEST
  linux/arm64 -> manifest sha256:ARM64_DIGEST

Each platform manifest:
  config digest
  layers digests
```

Markers above are placeholders, not valid digests. When verifying a signed **index digest**, remember the index references child manifests; scans/SBOMs can differ per platform. An image signature solely on one child digest does not automatically substitute for checking the index digest or all other platforms.

### 4.2. Digest Is Content Identity, Not Trust Identity

An image containing malware still has a valid SHA-256. An image with unpatched CVEs still has a fixed digest. Never treat "SHA-256 = secure" as policy logic. You need **trusted origin, signer, build provenance, scan results, approval**, and runtime restrictions.

### 4.3. Time-of-Check / Time-of-Use (TOCTOU)

If a scanner checks tag `stable` at T1, admission checks `stable` at T2, and kubelet pulls `stable` at T3, different digests may be fetched. Safe workflow:

- Build/push artifact; resolve immutable manifest/index digest **once**.
- Scan/attest/sign that exact digest (and required platform manifests).
- Promotion preserves the reviewed digest, or generates a new destination digest and re-verifies.
- Deploy manifests using `repo@sha256:...`.
- Admission checks that the digest is approved under trust policy rather than resolving mutable tags at uncontrolled times.
- Runtime compares `imageID`/image digest against the approved release record.

### 4.4. When Images Are Deleted or Registries Experience Outages

Digest pinning does not guarantee the image still exists; registry GC/retention may delete manifests/layers or revoke pull access. Admission ALLOW does not ensure kubelet can pull the image. Design registry replication, retention/legal holds for release/rollback digests, pull credentials, monitoring, and **approved** fallbacks—never switch to public `latest` tags during an outage.

## 5. Defining Deep Allowlists

### 5.1. Useful Policy Dimensions

| Dimension | Example | Rationale |
|---|---|---|
| Environment | `prod` | Dev may accept unpromoted artifacts; prod does not |
| Namespace/tenant | `payments-prod` | Prevent payments team from pulling another team's repo |
| Registry endpoint | `registry.corp.example` | Block unapproved registries |
| Repository | `apps/payments` | Block other repos in the same registry |
| Digest | Exact `sha256:...` | Bind to an immutable artifact |
| Platform | `linux/amd64` and `linux/arm64` | Verify child manifests that actually run |
| Signer | CI workload identity/release key | Trust the issuer responsible for building |
| Provenance | Commit, repo, builder, workflow ref | Bind build origin and chain of custody |
| Scan policy | Severity/age/waivers | Block unresolved CVEs per SLA |
| SBOM/attestation | Subject digest, creator, issued time | Evidence of verified source/subject |
| Policy version | `v2026-12` | Reproduce decisions made at admission time |
| Validity | Approved window/expiry | Expire stale images/exceptions |
| Owner/change ticket | Team + reviewer | Accountability |
| Break-glass | Scope + TTL + audit | Emergency incident exceptions |

### 5.2. Two Layers: Allowed Sources and Allowed Artifacts

**Source policy:** which host/repository can be referenced. **Artifact policy:** which exact digest and trust evidence are permitted in that environment. One internal registry may hold `dev`, `quarantine`, `prod`, and `third-party` repositories; checking hostname alone lets attackers push images into weakly protected repos and have production pull them.

### 5.3. Sample Release Record (Mock Data)

```yaml
apiVersion: delivery.corp.example/v1
kind: ApprovedImageRecord
metadata:
  service: payments-api
  environment: prod
  owner: team-payments
spec:
  registry: registry.corp.example
  repository: apps/payments
  digest: "sha256:<64_HEX_DIGITS>"
  platformSet:
    - linux/amd64
    - linux/arm64
  sourceCommit: "<GIT_SHA>"
  builderIdentity: "https://ci.corp.example/workflows/release"
  signers:
    - "ci-payments-release"
  sbomRef: "<SIGNED_SBOM_SUBJECT_REF>"
  scanDecision: pass-with-policy
  approvalTicket: "CHG-EXAMPLE-001"
  approvedUntil: "2026-12-31T23:59:59Z"
```

**This is not a built-in Kubernetes resource** and lacks real digests/identities; use it as a catalog/policy-store schema example, never run `kubectl apply` directly. In practice, approval state must be signed, write-protected, and replay-resistant.

## 6. ALLOW/DENY Decision Matrix

### 6.1. Precedence Rules

1. Must be an in-scope resource/operation.
2. Must identify every image in the Pod.
3. All images must match allowed registries/repositories.
4. All images must pin valid digests.
5. Digests must be approved for the environment or satisfy policy based on trusted attestations.
6. Signatures/identities/provenance/scans must match the exact declared digest.
7. No revocation/expiry/denylist applies.
8. Other policies (PSA, RBAC, network, secrets) must also PASS.

**All conditions must hold (AND).** When any production condition cannot be verified, default to DENY under security-critical policy, paired with controlled exception workflows.

### 6.2. Decision Examples

| Image/Policy Condition | Expected |
|---|---|
| Approved registry/repo + exact approved digest + valid signer/provenance | **ALLOW** |
| Same repo but tag `stable` instead of digest | **DENY** |
| Valid digest in an unapproved registry | **DENY** |
| Right registry but `dev/debug` repo | **DENY** |
| Digest differs from approved release digest | **DENY** |
| Right digest but untrusted signer | **DENY** |
| Trusted signer but attestation subject mismatch | **DENY** |
| Scan fail or expired approval | **DENY** per threshold |
| Image from another namespace's cross-tenant repo | **DENY**, unless explicitly scoped |
| Registry timeout without validated cache policy | **DENY** production or error fail-closed |
| Previously approved image revoked | **DENY** next admission; trigger runtime response |
| Pod has approved app image + unapproved init image | **DENY whole Pod** |
| Pod has unapproved injected sidecar | **DENY** post-mutation if properly checked |
| Unapproved ephemeral debug image | **DENY subresource update** |

### 6.3. Policies Cannot Simply "Deny Bad Tags"

Denying `latest` still leaves `stable`, `release`, or `v1` mutable. Requiring digests can apply to all environments or strictly prod; if some tags remain allowed in dev, govern the threat model and avoid promoting by copying tags without re-resolving.

## 7. Registry Hostname Allowlists: String-Matching Traps

### 7.1. Exact Host and Path Checks

Never use:

```text
IF image startsWith "registry.corp.example":
    ALLOW
```

Because `registry.corp.example.evil.invalid/...` shares the prefix while pointing to a different host. Likewise avoid matching repo prefix `team` which accepts `team-evil`.

Proper design:

```text
parse OCI image ref
require canonical registry host == "registry.corp.example"
require canonical repository in approved segment path
require digest algorithm == "sha256"
require digest is 64 lowercase hex digits
require exact digest in approved release set
require trusted attestation subject == requested image digest
```

### 7.2. Registry Aliases/Mirrors Cause Divergence

Kubelet/CRI may use registry mirrors, caches/proxies, or endpoint rewrites. Thus the **PodSpec image reference** and the **actual network endpoint** can differ. Policy must clarify:

- Admission authorizes the **logical image reference** per release record.
- Which approved mirrors are allowed for runtime pulls?
- Do mirrors enforce TLS, auth, content-digest preservation, and cache integrity?
- Could a mirror alter manifest bytes causing digest mismatches?
- Does registry replication propagate signatures/OCI referrers/SBOMs?
- Are actual pull sources/destinations audited?

An internal mirror hostname does not make upstream public images trusted; verify artifact provenance and digests.

### 7.3. Exact Repository Allowlists and Ownership

Within the same registry:

```text
registry.corp.example/apps/payments@sha256:<D1>       # approved for payments-prod
registry.corp.example/apps/inventory@sha256:<D2>      # not approved for payments-prod
registry.corp.example/quarantine/payments@sha256:<D3> # not approved for prod
registry.corp.example/apps/payments-debug@sha256:<D4> # distinct repository
```

If policy only checks `apps/*`, any team with push rights inside `apps` creates a bypass path. Bind repositories to namespace/workload ownership and registry-side push RBAC.

### 7.4. Test Lookalike Characters and Edge Bytes

For allowlist implementations, write unit tests covering:

- Host suffix `.evil.invalid`.
- Host with different port `:5000`.
- Repository `payments-extra`.
- Uppercase/lowercase and normalization cases.
- Shorthand image lacking registry.
- Tag+digest combinations.
- Truncated digests/unusual algorithms.
- Encoded/ambiguous characters where parsers allow.
- Configured registry mirror aliases.
- Multi-platform index digests.

Never write unparsed text comparisons and claim the parser resists bypasses.

## 8. Multi-Architecture: One Reference, Multiple Platform Manifests

### 8.1. OCI Image Index vs. Child Image Manifest

```mermaid
flowchart TD
    INDEX["Approved repo@sha256:INDEX"] --> AMD["linux/amd64 manifest digest A"]
    INDEX --> ARM["linux/arm64 manifest digest B"]
    AMD --> CONFIGA["amd64 config + layers"]
    ARM --> CONFIGB["arm64 config + layers"]
    INDEX --> META["Index signature / attestation"]
    AMD --> SCANA["amd64 SBOM + scan"]
    ARM --> SCANB["arm64 SBOM + scan"]
```

An index digest commits to the child manifest references. Signing the index protects index→child integrity, yet scan/vulnerability impacts and SBOMs depend on the **actual per-platform binaries**. Never cite an amd64 scan to declare arm64 safe.

### 8.2. Platform-Aware Policies

- Identify node pool architectures/scheduling constraints and supported platform sets.
- Build with per-platform provenance and proper base images.
- Verify the index signature and exact digest subject.
- Check child manifest digests/image configs/layers per allowlist policy or verified index traversal.
- Attach/verify SBOM & scan data for every schedulable platform.
- Check runtime `imageID`/actual platform, especially when autoscaling onto different-architecture nodes.
- If only `linux/amd64` is approved while Pods could schedule onto arm64, reject or constrain scheduling before rollout.

### 8.3. When Copy/Promote Changes Digests

If a registry copy tool rewrites manifest/index encodings or metadata, the **destination digest** can change; that creates a new artifact identity. Use tools preserving digests/OCI referrers whenever possible, verify after copying, and re-sign/re-attest or check signed chain-of-custody mappings per policy. Never assume source `sha256:X` and destination `sha256:Y` are identical just because the tag matches.

### 8.4. Avoid Signing Child Manifests Instead of the Index

CI might sign `repo@sha256:AMD64` while deploying `repo@sha256:INDEX`. If admission verifies only the index, a child signature does not automatically satisfy index policy. Define the exact subject digest at each stage and write regression tests for mismatches.

## 9. CI/CD Workflows Ensuring Promotion Preserves Artifact Meaning

### 9.1. Separating Build, Scan, Approve, and Deploy

A secure release pipeline separates stages with distinct privileges:

| Stage | Input | Verifiable Output | Authorized Identity |
|---|---|---|---|
| Source review | Protected commit/tag | Commit SHA + review approvals | Developer + code owner |
| Build | Commit/base digests | OCI artifact and provenance | Narrow CI builder |
| Scan/SBOM | Exact digest(s) | Signed scan result/SBOM subject | Scanner service |
| Sign | Reviewed exact digest | Signature + signer identity | Release signer |
| Promote | Approved artifact | Destination repo/digest + mapping | Promotion bot |
| Approve prod | Digest + evidence | Signed approval decision/timestamp | Release approvers |
| Deploy | Approved digest manifest | Pod template + rollout event | Namespace-scoped deployer |
| Admission | Actual Pod request | ALLOW/DENY decision + policy version | Cluster policy service |
| Runtime verify | Pod/container `imageID`s | Observed release inventory | Monitoring/IR identity |

A CI job must never simultaneously hold rights to edit trust policy, sign with production identities, and approve arbitrary digests without review. Separating people/keys/trust domains reduces self-approval risk.

### 9.2. Complete Pseudo-Pipeline

```yaml
# PSEUDOCODE, NOT a valid GitHub Actions/GitLab pipeline.
source:
  requireProtectedRef: true
  requireCodeReview: true

build:
  sourceCommit: "<GIT_SHA>"
  baseImages: pinned-digests
  outputs: [ociImageIndexDigest, perPlatformManifestDigests, buildProvenance]

securityGates:
  - scan-images-by-digest
  - generate-and-sign-platform-SBOMs
  - policy-evaluate-CVEs-and-licenses
  - verify-SLSA-style-provenance-builder-and-source

sign:
  subject: ociImageIndexDigest
  identity: approved-release-workload
  algorithm: allowed-by-org-policy

promote:
  from: staging-registry
  to: registry.corp.example/apps/payments
  requireDestinationDigestVerified: true

approve:
  environment: prod
  digest: destinationImageIndexDigest
  ticket: "<APPROVAL_ID>"
  expiry: "<UTC_EXPIRY>"

deploy:
  image: "registry.corp.example/apps/payments@sha256:<APPROVED_DIGEST>"
  requireAdmissionDecision: allow

observe:
  comparePodSpecAndImageIDsWithReleaseRecord: true
  alertOnUnexpectedDigestOrUnapprovedRegistry: true
```

Exact stage ordering can vary by architecture, yet **the scanned/signed subject and deployed digest must link explicitly**. Never sign/release a tag and assume it stays immutable.

### 9.3. Scenario: CI Approved, Wrong Artifact Deployed

```text
Build digest A -> Scan A -> Approve "tag stable" -> Sign A
Registry later retags stable -> B
Deployment uses stable -> node pulls B

Artifact signed: A
Artifact deployed: B
```

If the pipeline stores only tags rather than digests, strong reconciliation breaks down. Fix with exact-digest release records, digest-pinned deployments, and subject verification at admission.

### 9.4. Provenance and Reproducibility

Build provenance records source, commit, builder identity, workflow, dependencies/materials, parameters, and artifact subject. An image signed by a CI bot yet built from unreviewed source **does not automatically become valid**. Require trusted source repo + protected branch/workflow + builder, not just a corporate email domain on the signer.

### 9.5. Release Promotion Across Environments

- Dev: may use temporary artifacts with auditing and constrained network/permissions.
- Staging: verify scans/signers, canaries, integration tests with pinned digests.
- Prod: exact approved repo/digest and trust evidence; never auto-promote merely because staging tags match.
- Rollback: previous approved digest still exists/unrevoked and still satisfies risk policy or has an exception.
- Hotfix: expedited workflow that **never drops artifact identity**; break-glass has TTL and post-incident review.

## 10. Image Signatures, Keyless Identity, and Attestations

### 10.1. What Does a Digest Signature Prove?

Signing an OCI image with Sigstore Cosign binds payload/claims to the **image subject digest**. Passing verification proves the cryptographic trust chain/payload/identity/subject met conditions. It **does not prove** the code is safe, CVEs are patched, source was reviewed, or the signer was authorized to deploy to production.

### 10.2. Key-Based Verification

```bash
# READ-ONLY against a published lab artifact;
# digest and public key must be real, trusted data.
cosign verify \
  --key ./trusted-release-cosign.pub \
  "registry.corp.example/apps/payments@sha256:<APPROVED_DIGEST>"
```

Public keys must be distributed via a trusted channel. Never download `cosign.pub` from the same unauthenticated repository hosting the image and treat the signature as trusted. Key rotation, KMS/HSM access, signer duties, and revocation must be governed by policy.

### 10.3. Keyless OIDC Identity

```bash
# READ-ONLY; replace identity/issuer with specific trusted values.
cosign verify \
  --certificate-identity="<TRUSTED_CI_WORKLOAD_IDENTITY>" \
  --certificate-oidc-issuer="<TRUSTED_OIDC_ISSUER_URL>" \
  "registry.corp.example/apps/payments@sha256:<APPROVED_DIGEST>"
```

Sigstore keyless uses OIDC workload/signer identities, short-lived certificates from **Fulcio**, and transparency/bundle evidence such as **Rekor** depending on the flow. Policy must match **both exact identity and issuer**, not just "certificate exists" or "belongs to corp domain". On GitHub/GitLab CI, specify the platform token's exact issuer/workflow identity rather than guessing from the repository domain.

### 10.4. Transparency Logs and Offline Verification

Rekor/transparency evidence aids signing history auditability, while policies must verify proofs/bundles/trust roots per Cosign version; offline mirroring/air-gapped setups require trusted material and timestamps. Never pass `--insecure-ignore-tlog`, `--check-claims=false`, or omit `--certificate-identity` just to "fix" verification errors without security review. Signatures reside in OCI referrers/registry-attached artifacts or legacy layouts depending on tooling; registry copies must preserve them.

### 10.5. Attestation != Image Signature

Attestations carry payloads with **subject digests**, predicate types, and claims (builder, source, materials, SBOM, vulnerability assessment). Verify the attestation signature and **cross-check subject + predicate data** against release policy. Self-authored attestations signed with an attacker key are untrustworthy.

### 10.6. Trust Chain Verification Model

```mermaid
flowchart LR
    DIGEST["Requested exact digest"] --> SUBJECT["Signature and attestation subject match"]
    SUBJECT --> TRUST["Trusted key or Fulcio chain + OIDC issuer/identity"]
    TRUST --> SOURCE["Source repo/commit/branch, builder provenance"]
    SOURCE --> CHECK["SBOM + scan + policy + approvals"]
    CHECK --> ENV["Environment/namespace/repository allowance"]
    ENV --> ALLOW["ALLOW at admission"]
```

When a step cannot be verified due to registry/transparency/network outages, production gates must follow explicit fail behavior and audited cache semantics—**never silently switching to verify-disabled**.

## 11. SBOM, CVE, VEX, Licenses, and Timeliness

### 11.1. Why Is an SBOM Not an Approval?

An SBOM lists components/packages (per scanner coverage), yet having an SBOM does not mean zero CVEs, no malicious code, or safe runtime configs. CVE scans reflect knowledge at scan time; tomorrow new CVEs appear for the **same digest**. Digest allowlists therefore represent lifecycle state, not permanent licenses.

### 11.2. Gates Answer Different Questions

| Control | Primary Question | Evidence to Store |
|---|---|---|
| SBOM | Which components/versions are in the artifact? | Signed SBOM subject digest, generator/version |
| Vulnerability scan | Which known CVEs/severities exist per current feed? | Scanner DB version, scan UTC, finding IDs |
| VEX | Is the CVE exploitable in this context? | Signed VEX subject, justification, expiry |
| License scan | Does licensing comply with org policy? | Policy report + approvals |
| Malware/secret scan | Are malicious artifacts/exposed secrets present? | Report, false-positive handling |
| Provenance | Who built it from which source/commit/workflow? | Signed attestation trust identity |
| Runtime policy | Does it run with excessive privileges/network? | PSA/`securityContext`/NetworkPolicy |
| Digest approval | Is this image currently allowed in prod? | Signed allowlist decision + reviewer |

### 11.3. Never Treat VEX as a Blanket Pass

VEX `not_affected` must map to the exact CVE/product/version with credible justification. If VEX expires or base image layers change, re-evaluate. Never allow development teams to self-grant open-ended High/Critical waivers without security approval.

### 11.4. New CVEs After Release

Digest `A` runs in production for a week, then scanner feeds disclose a severe new CVE. Policy can:

- Block **new** rollouts of digest `A` per risk thresholds.
- Alert and schedule patching/re-rollouts for **already-running** Pods.
- Trigger incident response if actively exploited.
- Grant time-bound exceptions with mitigations if no fix exists yet.
- Preserve audit history: "`A` was approved at time T, revoked at T+7d".

**Admission checks at API request time**; it does not auto-kill all running Pods when allowlists change. Separate controller/runtime remediation is needed to handle already-admitted images.

## 12. The Registry Is a Trust Boundary, Not Just a Hostname

### 12.1. Registry RBAC and Repository Segregation

An allowlisted registry needs:

- Push/pull/delete/retag rights separated by repository and environment.
- Immutable tag policies where helpful, without replacing digest pinning.
- Protected prod repos disallowing direct developer pushes.
- Quarantine repos and dedicated promotion bots.
- Trusted HTTPS/TLS; no `insecure-registries` in production.
- Audited uploads, retags, deletions, retention/GC, and signing metadata.
- Artifact copying that preserves manifests/referrers/SBOM signatures or re-verifies them.
- Image scanning + risk approvals disallowing auto-promotion of unreviewed base images.
- Short-lived/rotatable registry credentials never embedded in images or Pod annotations.

### 12.2. Replication and Mirrors

```text
Upstream trusted builder registry
      |
      | promote exact subject + verify
      v
Internal prod registry -> authenticated read-only runtime pull
      |
      | optional approved cache/mirror
      v
Node CRI -> manifest/index digest + platform child
```

An "internal mirror" may cache public images before organizational review. **An internal hostname does not guarantee trusted upstream sources.** Policies should demand repository provenance/approved digests and restrict who can register mirrors.

### 12.3. Distribution Integrity and Registry Impersonation

Pulling over TLS with credentials does not guarantee an image is company-approved if the registry server itself is compromised. Digest pinning detects manifest/content mismatches when runtime checks hashes; independent signatures/provenance distinguish trusted release artifacts. Registry paths, HTTP redirects, and network proxies belong in the threat model; never permit egress to a DNS name and equate that with cryptographic validation.

### 12.4. Secrets and `imagePullSecrets`

Kubernetes uses `imagePullSecrets` for private registries; these Secrets live in Namespaces, should be provisioned by authorized automation, tightly scoped, and rotated. Never run:

```bash
# PROHIBITED in labs/reports: dumping full pull credentials.
# kubectl get secret registry-creds -o yaml
```

Instead inspect **names/metadata references**, ServiceAccount bindings, and authorized registry auth errors without reading `.data[".dockerconfigjson"]`.

### 12.5. Trust Policy and Registry Outages

When a registry returns 429/503/timeouts, distinguish:

- Admission failed to verify external signature metadata.
- Nodes failed to pull manifests/layers.
- Invalid credentials.
- Repo/digest garbage-collected.
- Mirror missing synced signature/attestation artifacts.
- NetworkPolicy/DNS/TLS failure.

The fix is never switching to public `latest` tags; use approved cached digests/registry mirrors under validity policy, staged outage/rollback procedures, and audited emergency exceptions.

## 13. `imagePullPolicy`, Node Caches, and `AlwaysPullImages`

### 13.1. Values of `imagePullPolicy`

| Value | Meaning | What It Does Not Guarantee |
|---|---|---|
| `Always` | Kubelet instructs runtime to pull/resolve image on start; cached layers may be reused | Does not verify signers/provenance or tag immutability |
| `IfNotPresent` | Pulls only if image is absent on the node | Does not verify registry credentials per launch |
| `Never` | Uses only images already present on the node | Does not guarantee approved artifact or scan/revocation status |

With `latest` (or untagged), default is typically `Always`; with non-latest tags/digests, default is typically `IfNotPresent`. **Note:** Kubernetes sets defaults when the object is created and does not update them if the image reference later changes. Declare policy explicitly rather than inferring from current tags.

### 13.2. Why Node Caches Affect Multi-Tenancy

Once an image is pulled onto a node, under certain configurations another Pod may reuse the cached image even without registry credentials. Kubernetes' **AlwaysPullImages** admission plugin forces `imagePullPolicy: Always` so runtime checks pull credentials—important in multi-tenant clusters.

**`AlwaysPullImages` does not replace digest signatures/allowlists**, and cached presence must still be governed by runtime policy. Kubelet pull mechanisms and platform integrations vary; verify cluster config and credential provider behavior.

### 13.3. Do Not Use `imagePullPolicy` as a Release Control

`imagePullPolicy: Always` with `image: payments:stable` still risks digest drift between rollouts. `IfNotPresent` with a signed/approved digest can be acceptable per risk policy provided runtime verifies the right image and cache provenance is managed. They **solve two different problems**.

### 13.4. Pull Denial vs. Admission Denial

```text
Admission DENY:
  Pod creation/update rejected before new Pod admitted.
  Examples: unapproved registry, missing digest, bad signature.

ImagePullBackOff:
  Pod admitted, but kubelet cannot fetch/run image.
  Examples: wrong pull credentials, GC'd manifest, TLS, network outage.
```

Never conclude "policy blocked a bad image" solely from `ImagePullBackOff`; it may simply be bad credentials or networking. Conversely, admission ALLOW does not guarantee pull success.

## 14. Policy Enforcement Points in Kubernetes Deployments

### 14.1. From User Request to Running Process

```mermaid
flowchart TD
    USER["kubectl / GitOps / CI writes workload"] --> API["API authentication and RBAC"]
    API --> MUTATE["Mutating admission (inject sidecar / rewrite image)"]
    MUTATE --> VALIDATE["Validating admission policy, signature, digest"]
    VALIDATE --> STORE["Persist resource in API server"]
    STORE --> CONTROLLER["Deployment/Job/DaemonSet controller"]
    CONTROLLER --> POD["Pod CREATE request through admission"]
    POD --> KUBELET["Kubelet/CRI pull from approved registry"]
    KUBELET --> RUN["Actual running image manifest/platform"]
    RUN --> AUDIT["Runtime imageID, monitoring, rollout audit"]
```

Workload controllers do not "exempt" Pods from admission. However, **validating Deployment templates** early gives users immediate feedback rather than failing later at Pod creation. When admission ignores Pod templates, controllers accept Deployments while child Pods get rejected.

### 14.2. Enforcement Layers

1. **Pre-commit/pull request:** static linting for registry/digest syntax.
2. **CI release:** build, provenance, scan, SBOM, signing, approval.
3. **Registry:** push/pull RBAC, retention, immutable tags/mirrors.
4. **Kubernetes API admission:** verify actual Pod/Pod-template or subresource image refs.
5. **Kubelet/CRI:** pull exact digest, enforce runtime constraints.
6. **Runtime monitoring:** reconcile actual `imageID`/digest, detect drift, revoke/replace.
7. **Incident response:** contain unauthorized images, rotate impacted credentials, rebuild.

### 14.3. Mutating vs. Validating Admission

- **Mutating:** can resolve tags to digests, inject sidecars, or rewrite registries prior to validation. Images must be re-evaluated post-mutation; another mutator might alter refs.
- **Validating:** decides ALLOW/DENY on post-mutation objects in the admission flow.
- **Ordering/reinvocation:** actual mutating webhook ordering depends on configuration/behavior; never assume a single deterministic pass unless guaranteed by the platform.
- **Image verification calls:** may invoke registry/signature APIs and caches; design for latency/availability.
- **Pod subresources:** `pods/ephemeralcontainers` is a distinct UPDATE subresource requiring explicit matching/validation.

### 14.4. Do Not Check Only Deployment Source Manifests

Kubernetes supports Deployments, StatefulSets, DaemonSets, Jobs, CronJobs, direct Pods, Operators, and custom controllers. Helm/GitOps can generate workloads, making Pod admission the mandatory enforcement gate. **A policy running solely on the main Git repo misses direct Pod creation paths.**

## 15. Policy Enforcement Tools: Distinguishing Capabilities

### 15.1. `ValidatingAdmissionPolicy` (CEL)

Kubernetes **ValidatingAdmissionPolicy** writes CEL rules inside the API server to validate request fields (e.g., registry hostname/digest regex and namespace rules). Pros: no external webhook needed for deterministic local checks. Limits: cannot query OCI registries, fetch signatures, verify Sigstore trust roots, or scan SBOMs in a CEL expression alone.

Policy **logic** example:

```text
for each Pod image:
  parse or strictly validate canonical image reference
  require approved registry/repo
  require sha256 digest
  reject unapproved references

# For crypto/signatures:
# call a separate trusted verifier/admission engine
# or rely on pre-validated signed approval records designed for this purpose.
```

### 15.2. Kyverno

Kyverno offers `verifyImages` policies to check image signatures/attestations, supporting options like `imageReferences`, `mutateDigest`, `verifyDigest`, `required`, and `attestors` depending on version. With Kyverno, test both **auto-generated controller rules** and Pod subresource paths; never assume a `verifyImages` snippet from an arbitrary version matches your cluster.

### 15.3. Gatekeeper/OPA and Custom Webhooks

OPA/Gatekeeper works well for enforcing admission constraints via policy engine logic and synced input data. Registry hostnames/digest syntax/approval tables can be checked against data; **cryptographic signature verification** requires a trusted integration/verifier or signed approval data, not regexes alone. Custom webhooks can verify signatures and provenance directly, yet must manage keys, auth, availability, timeouts, and caching themselves.

### 15.4. `kube-apiserver` `ImagePolicyWebhook`

Kubernetes includes the `ImagePolicyWebhook` admission plugin (`ImageReview` API) and `AlwaysPullImages`, which differ from Kyverno `verifyImages` or `ValidatingAdmissionPolicy`. `ImagePolicyWebhook` requires cluster operator management; API flows, feature status, `kube-apiserver` flags, and policy backend behavior vary by version. Never copy an alpha `ImageReview` snippet into a cluster expecting built-in signed-image verification.

### 15.5. Pod Security Admission Does Not Verify Image Signers

PSA `Baseline`/`Restricted` checks `securityContext`/host namespaces/capabilities/volumes against Pod Security Standards. PSA **does not enforce allowed registries or verify Cosign signatures**; run supply-chain and Pod least-privilege policies together.

### 15.6. Matching Tools to Requirements

| Requirement | Suggested Enforcement Layer | Evidence |
|---|---|---|
| Enforce host/repo allowlist | CEL/Kyverno/Gatekeeper/webhook | Policy unit tests/denials |
| Mandate `sha256` digest | CEL/Kyverno/webhook | Validation results + PodSpec |
| Verify KMS/keyless signatures | Kyverno/image verifier/custom webhook | Trusted attestor + subject |
| Verify provenance/CI identity | Attestation verifier/policy engine | Predicate builder/source constraints |
| CVE scan/release approval gates | CI + approval catalog + admission data | Scan UTC/subject/policy |
| Inspect all Pod container arrays | Pod admission + template lint | Live PodSpec/denial tests |
| Protect cached private images | `AlwaysPullImages`/CRI credential policy | Cluster settings/pull events |
| Verify what actually runs on nodes | CRI/inventory/runtime agent | `imageID`/platform/Pod UID |
| Detect revoked images still running | Runtime scans/inventory reconciliation | Alert/remediation report |

## 16. Every Container Type Must Pass the Same Image Trust Gate

### 16.1. Three Arrays in PodSpec

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-policy-review
  namespace: security-lab
spec:
  initContainers:
    - name: prepare
      image: registry.corp.example/platform/init@sha256:<APPROVED_INIT_DIGEST>
    - name: log-sidecar
      restartPolicy: Always
      image: registry.corp.example/platform/log@sha256:<APPROVED_SIDECAR_DIGEST>
  containers:
    - name: app
      image: registry.corp.example/apps/payments@sha256:<APPROVED_APP_DIGEST>
```

Image refs in this manifest are placeholders invalid for runtime. Meaning: **init**, **native sidecar**, and **app** containers all carry executable bytes and require registry/repo/digest/signer verification. App-container sidecars also reside in `spec.containers[]`.

### 16.2. Ephemeral Containers Are Absent from Original Templates

After rollout, operators may attach `spec.ephemeralContainers[]` via `pods/ephemeralcontainers` updates. A policy checking only Pod CREATE or inspecting only `containers[]` misses debug images. Authorize and validate the **UPDATE subresource**, enforce Pod Security Admission and image source trust, and audit caller/digest.

### 16.3. Sidecars Injected Post-Mutation

Istio/Envoy/logging agents may be injected by mutating webhooks. If CI checks pre-injection manifests while validating admission fails to check the **final PodSpec**, injected sidecars bypass image approval. Trusted platform webhooks/controllers can also be compromised; verify image digests and release provenance for injected artifacts.

### 16.4. Do Not Overlook Jobs, CronJobs, and Operators

`Pod CREATE` policies catch Jobs/Deployments created by controllers, yet CI should still lint templates early so users do not wait for Pod failures. Custom operator controllers creating Pods must also pass API admission; if a controller uses privileged node agents bypassing the API, enforce separate runtime/node security controls.

### 16.5. Scope Summary

Minimum image inspection list:

```text
spec.containers[*].image
spec.initContainers[*].image
spec.ephemeralContainers[*].image

+ all controller Pod templates at CI review
+ all mutating-webhook-injected containers at admission
+ runtime-observed images/IDs and platform-specific manifests
```

Never run `kubectl get deploy -o jsonpath='{..image}'` and declare every image verified; track exact paths/digests and per-image policy decisions.

## 17. `ValidatingAdmissionPolicy` CEL Example: Registry and Digest Validation

### 17.1. Scope of This Example

This example **checks only image reference syntax and specific repository paths**. It **does not verify Cosign signatures, query an approval catalog, or prove the live registry holds a valid artifact**. Kubernetes `ValidatingAdmissionPolicy` uses CEL on API request fields—useful for enforcing "digest-pinned refs from approved registries/repos", yet must be paired with an artifact trust verifier.

### 17.2. Lab Policy Example for Review

```yaml
# REVIEW-ONLY. DO NOT apply verbatim to production.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: image-reference-lab.policy.example.com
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
  validations:
    - expression: >-
        object.spec.containers.all(c,
          c.image.matches('^registry[.]corp[.]example/(apps|platform)/[a-z0-9._/-]+@sha256:[0-9a-f]{64}$'))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            c.image.matches('^registry[.]corp[.]example/(apps|platform)/[a-z0-9._/-]+@sha256:[0-9a-f]{64}$')))
        &&
        (!has(object.spec.ephemeralContainers) ||
          object.spec.ephemeralContainers.all(c,
            c.image.matches('^registry[.]corp[.]example/(apps|platform)/[a-z0-9._/-]+@sha256:[0-9a-f]{64}$')))
      message: "Every Pod container must use approved registry paths and a sha256 digest."
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: image-reference-lab-binding.policy.example.com
spec:
  policyName: image-reference-lab.policy.example.com
  validationActions: ["Deny"]
  matchResources:
    namespaceSelector:
      matchLabels:
        image-policy.corp.example/enforce: "true"
```

This syntax is an **educational draft** needing type-checking, server-side dry-run, and policy unit tests on the target cluster version; it is not guaranteed deploy-ready for every cluster. The regex is illustrative, **does not implement standard OCI reference parsing**, and does not restrict sub-repo ownership or digest presence in an approval catalog. Never use that regex alone as a production security library.

### 17.3. When Must This Be Extended?

- If `apps/payments` is allowed only in Namespace `payments-prod`, add namespace-to-repository selectors or policy parameters instead of one broad wildcard.
- If environments must permit **only exact approved digests**, add policy parameters/allowlist data or an external admission verifier.
- For `pods/ephemeralcontainers` updates, verify exact subresource shapes and admission engine coverage on the target Kubernetes version.
- If a webhook mutates image references **after** preflight policy, check the final effective ref.
- If tenants can edit Namespace label `image-policy.corp.example/enforce`, the selector ceases to be a trustworthy guardrail.
- If the policy/binding is never created or fails to match namespaces, **no enforcement occurs** even when YAML looks right.

### 17.4. `ValidationActions` and `failurePolicy`

`Deny` rejects failing requests; `Warn` returns warnings; `Audit` adds audit annotations. `failurePolicy: Fail` handles expression evaluation failures via `validationActions` (rejecting under `Deny`), yet does not handle external webhook network/registry outages. Never configure `validationActions: [Warn, Audit]` and claim production images are blocked.

### 17.5. Testing Policy with Mock Data Before Deployment

```text
Given Pod:
  containers[0] = registry.corp.example/apps/api@sha256:<64_valid_hex>
  initContainers = []
  ephemeralContainers = []

Expected: format policy ALLOW

Change to:
  registry.corp.example.evil.invalid/apps/api@sha256:<64_valid_hex>
Expected: DENY

Change to:
  registry.corp.example/apps/api:stable
Expected: DENY

Change to:
  registry.corp.example/quarantine/debug@sha256:<64_valid_hex>
Expected: DENY

Change to:
  registry.corp.example/apps/api@sha256:<64_valid_hex> unapproved
Expected: format policy ALLOW but FULL release policy DENY
```

The final case is the **most important takeaway**: regex formatting never proves a digest is approved.

## 18. Kyverno/Verification Policy Example: `verifyDigest` vs. Signature Verification

### 18.1. What Does `verifyImages` Do?

In Kyverno versions supporting `verifyImages`, the engine can check Cosign signatures/attestations, optionally mutate tags to digests, and enforce digests. Policies typically specify:

- Image reference patterns per repository/namespace.
- Trusted public keys/KMS roots or keyless OIDC signer identities/issuers.
- Sigstore/OCI signature and attestation storage semantics.
- `required`, `verifyDigest`, `mutateDigest` per version.
- Required attestation predicates/conditions.
- Validation actions/enforcement mode and controller/Pod coverage.

**Do not trust an outdated demo policy** to enforce all of these; Kyverno policy types and schemas change across major/minor releases.

### 18.2. Sample Policy Logic (NOT a Complete Kyverno Manifest)

```yaml
# PSEUDOCODE — suggestive fields, do not apply directly.
verifyImages:
  match:
    - "registry.corp.example/apps/*"
    - "registry.corp.example/platform/*"
  required: true
  verifyDigest: true
  mutateDigest: true
  attestors:
    trustedReleaseCI:
      issuer: "<TRUSTED_OIDC_ISSUER>"
      identity: "<EXACT_TRUSTED_CI_WORKFLOW_IDENTITY>"
  attestations:
    required:
      - provenance-source-and-builder
      - SBOM-and-CVE-policy-evidence
  admissionScope:
    - Pod.CREATE
    - Pod.UPDATE
    - Pod.ephemeralcontainers.UPDATE
  failureBehavior: deny-if-unverifiable
```

In a **real policy engine**, syntax for `attestors`, `attestations`, image references, subresource matching, and exceptions depends on the installed version; this is a **conceptual config model**, not a literal Kubernetes/Kyverno API spec.

### 18.3. Test Both Checksums and Signers

`verifyDigest: true` (where supported) may only verify digest presence/matching. Real `verifyImages` requires trusted attestors and subject matching. If a CI signer identity can sign `apps/payments` as well as `apps/other`, constrain repository/namespace/project provenance; never assume "trusted signer" approves every artifact everywhere.

### 18.4. Policy Auto-Gen Does Not Prove Every Path Is Covered

Kyverno supports auto-generating rules for workload controllers on applicable policies; still test:
- Direct Pods.
- Deployment/Job/CronJob templates.
- Mutating-webhook-injected sidecars.
- Native sidecars inside `initContainers[]`.
- Ephemeral debugging on `pods/ephemeralcontainers`.
- Policy exceptions and exempt namespaces.
- Background scans, which differ from admission blocking.

A policy matching only `Pod CREATE` can be valid Kubernetes YAML while missing debug images added **after** the Pod starts.

## 19. Policy-as-Code: Checking Every Image and Feeding Approval Data into the Engine

### 19.1. Decision Function Pseudocode

```python
# ALGORITHMIC MODEL, does not connect to cluster/registry.
def admit_pod(pod, namespace, policy, trusted_catalog):
    refs = (
        pod.spec.containers
        + pod.spec.initContainers
        + pod.spec.ephemeralContainers
    )
    if len(refs) == 0:
        return DENY("no runtime container image")

    for container in refs:
        ref = parse_oci_reference(container.image)
        if not ref or not ref.digest:
            return DENY("image must be pinned by digest")
        if ref.digest.algorithm not in policy.allowed_algorithms:
            return DENY("unsupported digest algorithm")
        if ref.registry not in policy.allowed_registries[namespace]:
            return DENY("registry not approved")
        if ref.repository not in policy.allowed_repos[namespace]:
            return DENY("repository not approved")

        release = trusted_catalog.lookup(namespace, ref.repository, ref.digest)
        if not release or release.revoked or release.expired:
            return DENY("digest not approved for environment")
        if not trusted_signature_verified(ref, release.signers):
            return DENY("signature/subject/trust identity mismatch")
        if not provenance_and_scan_policy_valid(ref, release):
            return DENY("provenance or vulnerability gate failed")

    return ALLOW("all images approved")
```

This is **pseudocode**; `DENY`/`ALLOW`/`pod.spec.*` types are unimplemented and Python syntax is not a Kubernetes policy. Production code must handle nil values, standard OCI reference parsing, timeouts, signed approval catalogs, cache TTLs, signer revocation, multi-arch, error telemetry, and matching API operations/subresources.

### 19.2. Exact Repo vs. Wildcard

Allowed repos should be scoped by team/namespace:

```text
payments-prod:
  registry.corp.example/apps/payments
  registry.corp.example/platform/approved-proxy

analytics-lab:
  registry.corp.example/apps/analytics
  registry.corp.example/platform/approved-proxy

quarantine:
  no runtime admission to prod namespaces
```

When images are shared across namespaces, create an **explicit shared repo** with protected signers/trust controls; never let arbitrary tenants push to an `apps/*` wildcard.

### 19.3. Approval Tables Can Become Single Points of Compromise

For signed release catalogs:

- Write access to approve/deny belongs to a release-security role, not app workloads.
- Historical versions are stored immutably/audited.
- Approved digests include business justification, source commit, signer, expiry, and policy version.
- Catalog updates are signed and rollback-protected.
- Admission caches must not outlive revocation windows.
- Deletions/denylists must propagate to runtime inventories.
- API/server downtime must have a defined degraded mode.

## 20. Deny by Default, Availability, and Caching

### 20.1. Fail-Open vs. Fail-Closed

| Incident | Fail-Open | Fail-Closed |
|---|---|---|
| Signature verification backend timeout | New images may enter unverified | Blocks new rollouts; protects trust, affects availability |
| Registry down | Admission may allow yet pulls fail | Blocks unverified; cached approved artifacts may continue |
| Policy webhook unavailable | Requests admitted under `failurePolicy: Ignore` | Requests denied/timed out under `failurePolicy: Fail` |
| Approval catalog service down | New digests unchecked | Disallows new digests without verified cache |
| Revocation feed disconnected | Stale approved digests might still admit | Denies after safe TTL or triggers response |

In security-critical production, fail closed for **unverifiable images**, backed by HA, replicated verifiers, bounded caches, and break-glass processes. Never sacrifice availability recklessly: assess SLOs, admission outage risk, critical system workloads, and degraded-mode controls.

### 20.2. Signature Verification Caches

Many policy engines cache signature verification results to cut registry latency. Cache keys/entries should include policy version, canonical ref/digest, signer/trust-root identity, expiry, revocation awareness, and namespace scope where needed. A cache entry "digest A was once verified" does not guarantee **approval** still holds after policy updates or signer compromise.

### 20.3. TTL and Revocation

With a 60-minute cache TTL, a revocation at 10:00 may not take effect at all admission instances until TTL expires unless the engine supports invalidation. High-risk images may need short TTLs, cache purges, or denylist fast paths; measure and test latency/registry-load tradeoffs. Never assume backends support instant purges by default.

### 20.4. Never Use "Policy Outage" to Open Entire Namespaces

Emergency workarounds must be **explicit exceptions** scoped to a specific namespace, digest, workload, signer, duration, and approver. Never delete all `ValidatingWebhookConfiguration`/ClusterPolicy objects or flip `failurePolicy: Ignore` cluster-wide without IR review.

### 20.5. HA and Bootstrap Deadlocks

An admission image verifier often runs **inside the cluster** it protects. If the verifier Pod is deleted while its own image is unapproved or the registry is down, the cluster may fail to recover the policy service. Design narrow bootstrap/trusted system namespaces, pin verifier/controller digests, replicate verifiers, test recovery, and block tenants from exploiting bootstrap exceptions.

## 21. Exceptions, Break-Glass, and Rollback

### 21.1. Exceptions Are Not Abandoning Policy

A valid exception requires:

- Exact image repository and digest, never wildcard tags.
- Specific namespace/workload/ServiceAccount identity.
- Reason, incident/change ID, owner, and second approver.
- Short TTL/UTC expiry and review date.
- Compensating controls: tighter network/RBAC, extra monitoring, image scans.
- Auto-revocation and audit; full post-incident report.
- Plan to replace the image with a policy-compliant artifact.
- Conditions **ineligible for exceptions** (known malware/compromised signer) per org policy.

### 21.2. Exception Record Sample

```yaml
# RECORD DATA ONLY, not a built-in Kubernetes Exception CRD.
exception:
  ticket: INC-EXAMPLE-004
  namespace: payments-prod
  workload: payments-api
  repository: registry.corp.example/apps/payments
  digest: sha256:<EXACT_DIGEST>
  allowedAction: deploy-hotfix
  approvedBy:
    - sre-oncall
    - security-owner
  expiresAtUTC: 2026-12-15T12:00:00Z
  compensatingControls:
    - deny-unnecessary-egress
    - monitor-all-rollout-events
  reason: temporary-risk-reviewed-hotfix
```

If the record lacks an exact digest or has expired, admission must DENY. "Approved till resolved" without an expiry is a forgotten bypass waiting to happen.

### 21.3. Rolling Back to Previously Approved Images

Never roll back by tag `previous`, which can drift. Select an exact historical digest from the release catalog, confirm it is **not revoked**, remains compatible with runtime/DB schemas, and passes current policy; if an exception is needed, obtain approval and an expiry. Run canary/smoke tests and verify `imageID` post-rollout.

### 21.4. Separate Exception Approval from Deployment Rights

If a CI deploy bot can both add digests to the allowlist and create exceptions, the policy becomes self-certification. Enforce separation of approvals, branch protection, signed change records, and RBAC blocking developers from editing trust roots/namespace labels/admission engines.

## 22. Runtime Evidence: Spec Image Is Not Always Running Image

### 22.1. Fields to Distinguish

| Data | Where Found | Meaning/Limitation |
|---|---|---|
| `spec.containers[].image` | Kubernetes PodSpec | Requested reference; not proof of pulled digest if using a tag |
| `status.containerStatuses[].imageID` | Pod status | Runtime image identity string; format varies by CRI |
| `spec.initContainers[].image` | PodSpec | Regular init/native sidecar requested refs |
| `status.initContainerStatuses[].imageID` | Pod status | Runtime identity of init/sidecar |
| `spec.ephemeralContainers[].image` | PodSpec | Debug images added via subresource |
| `status.ephemeralContainerStatuses[].imageID` | Pod status | Runtime identity when available |
| `imagePullPolicy` | Container spec | Kubelet pull behavior, not a trust decision |
| OCI index digest | Manifest index | Set of platform child manifests |
| CRI image config ID | Runtime | May be config digest; must map to registry manifest |
| Registry/tag resolution result | Trusted registry logs/tools | Point-in-time mapping; does not prove runtime alone |

### 22.2. Read-Only Inventory Commands

```bash
# Strictly in authorized namespaces/clusters.
kubectl config current-context

kubectl -n security-lab get pod image-policy-review -o wide

kubectl -n security-lab get pod image-policy-review \
  -o jsonpath='{range .spec.containers[*]}{.name}{" requested="}{.image}{"\n"}{end}'

kubectl -n security-lab get pod image-policy-review \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" imageID="}{.imageID}{"\n"}{end}'

kubectl -n security-lab get pod image-policy-review \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{" requested="}{.image}{"\n"}{end}'

kubectl -n security-lab get pod image-policy-review \
  -o jsonpath='{range .status.initContainerStatuses[*]}{.name}{" imageID="}{.imageID}{"\n"}{end}'

kubectl -n security-lab get pod image-policy-review \
  -o jsonpath='{range .spec.ephemeralContainers[*]}{.name}{" requested="}{.image}{"\n"}{end}'
```

Pods may contain sensitive env/command literals, so scope outputs carefully. Do not run `kubectl get pods -A` without authorization/need. Do not run `crictl images` on production nodes without node-specific authorization.

### 22.3. Normalizing Runtime `imageID`

Some runtimes return `docker-pullable://repo@sha256:...`, others return `repo@sha256:...`, or a `sha256:...` config image ID. A string mismatch is not automatically drift; map it via registry manifest/index/CRI semantics, platform, and Pod UID. **Never auto-kill Pods based on naive substring comparisons between `imageID` and PodSpec without understanding the runtime version.**

### 22.4. Admission Does Not Retroactively Evict Running Pods

Revoking a digest today does not make kubelet stop a Pod started yesterday. Runtime reconciliation agents must detect it, prioritize risk, alert, and execute canary/replace/containment per policy; stateful workloads that cannot restart immediately require an IR decision.

## 23. Drift Detection and Continuous Posture

### 23.1. Changes to Catch

- New Pod declares a tag instead of a digest.
- Unknown digest introduced by a mutating sidecar.
- Ephemeral image lacking an incident ticket.
- Image signer/attestation subject mismatch.
- Namespace label flipped from `enforce` to `audit` or disabled.
- `ValidatingWebhookConfiguration`/PolicyBinding modified or broadly exempted.
- Registry allowlist edited to add wildcards.
- Source repo/branch protection disabled.
- Unreviewed push/retag on a prod registry repo.
- Promoted digest revoked due to a new CVE.
- Runtime `imageID` fails to map to an approved manifest.
- Registry credentials or mirror configs changed outside policy.
- New node of a different architecture picks an unscanned child manifest.

### 23.2. Readiness and Rollback

`Deployment rollout status=success` only proves the controller met rollout criteria; it **does not prove image signers or approvals**. Record CI release digests, admission policy decisions, observed runtime `imageID`s, and test outcomes. On mismatch, pinpoint the cause before rolling back to avoid redeploying vulnerable images.

### 23.3. Using Immutables and Signed Policies as Audit Anchors

Instead of logging "app running image v1", log:

```text
UTC: 2026-12-14T10:15:00Z
Cluster: prod-k8s-example
Namespace: payments-prod
Pod UID: <POD_UID>
Requested ref: registry.corp.example/apps/payments@sha256:<INDEX_DIGEST>
Observed runtime identity: <RUNTIME_IMAGE_ID>
Platform: linux/amd64
Signer identity: <VERIFIED_CI_WORKFLOW_IDENTITY>
Approval record: CHG-EXAMPLE-001
Policy version/hash: <POLICY_VERSION_OR_HASH>
Admission result: ALLOW
Scan record UTC: <SCAN_UTC>
```

This is sample data, not live output. Never print raw tokens or secret manifests/logs.

### 23.4. Re-Verification Cadence

- Every pull request: format/repo policy lint.
- Every release: digest/signature/scan/provenance verification.
- Every Pod admission: full image trust check.
- Continuous: runtime inventory/drift monitoring.
- Whenever CVE feeds/trust roots/revocations change: re-evaluate the running image catalog.
- Periodic: role/exception/registry permission reviews and tabletop IR drills.

## 24. Mock Incident: Image in the Right Registry with the Wrong Digest

### 24.1. Timeline

```text
08:00 CI builds image A, scans/signs/approves exact digest A.
08:10 CI promotes A to prod registry path.
09:00 Deployment manifest uses :stable tag, not digest.
11:00 An authorized but compromised registry account retags stable to B.
11:15 New node resolves stable -> B (unsigned and unreviewed).
11:25 Live Pod imageID differs from approved A.
11:30 Security monitoring alerts on unexpected digest.
11:40 SRE opens incident and preserves evidence.
```

This is a **tabletop**; do not push/retag real registries.

### 24.2. Lifecycle Investigation Flow

```mermaid
flowchart TD
    ALERT["Live image differs from approved digest"] --> SNAP["Record Pod UID, imageID, request ref, node"]
    SNAP --> REG["Registry tag history, push/retag audit"]
    REG --> CI["CI release record, signatures, provenance"]
    CI --> TRUST{"Is B signed/approved for prod?"}
    TRUST -->|"No"| CONTAIN["Contain unauthorized workload per IR approval"]
    TRUST -->|"Yes but mismatched"| FIX["Correct mapping / release record and rollout"]
    CONTAIN --> TRACE["Assess access, credentials, data paths"]
    TRACE --> REBUILD["Restore approved digest A or patched artifact"]
    REBUILD --> VERIFY["Admission deny unknown digest + runtime match"]
    FIX --> VERIFY
    VERIFY --> REVOKE["Revoke abusive push/retag rights + monitor"]
```

### 24.3. Do Not Jump to "Registry Hacked" Without Evidence

A differing Pod `imageID` might reflect **OCI index vs. platform child/config digest**, or CRI formatting differences, rather than a swapped image. First map registry manifests and platforms, inspect tag resolution history, and check signed approval records. If an unauthorized artifact is confirmed running, assess blast radius across app privileges, Secret mounts, network access, ServiceAccount RBAC, node co-location, and external data exposure.

### 24.4. Containment and Recovery

1. Freeze unauthorized promotion/retag rights per approved IR process.
2. Preserve registry logs, manifest history, PodSpec/status, admission/audit records, and CI provenance.
3. Quarantine affected workloads/node pools on high-confidence compromise.
4. Roll back to an **approved non-revoked digest** or deploy a patched release.
5. Rotate secrets/tokens suspected of exposure based on evidence scope.
6. Enable policies requiring digests + signers/attestations/approvals, rejecting mutable tags in prod.
7. Run positive allowed-image and negative unapproved-B tests in a sandbox.
8. Audit registry repo RBAC, mirror copies, cached images, and similar workloads across clusters.
9. Monitor new Pods/`imageID`s and close the incident with owners/residual risks.
10. Never delete evidence/push logs or merely move the `stable` tag back as the sole remediation.

### 24.5. Report

```text
Incident UTC timeline:
Cluster / namespace / workload / Pod UID / node:
Requested tag or digest:
Actual imageID / index and child manifest digests:
Approved release digest and signer:
Registry repo auth / retag event:
Admission policy version and actual decision:
CVE/SBOM/provenance evidence:
Confirmed versus suspected access:
Containment, release rollback and approvers:
Credentials rotation decision:
Negative tests against B and positive tests for A:
Remaining gaps, owners, deadlines:
```

**Conclusion Criterion:** accurately distinguish "tag mutated", "different index/child representation", and "unauthorized runtime image"; never claim cluster compromise without evidence.

## 25. Policy Rollout: From Inventory to Enforcement

### 25.1. Do Not Flip Deny-All Abruptly

A long-lived production cluster may hold tag-based image refs, vendor registry images, injected sidecars, platform controllers, and critical DaemonSets. Turning on "only allow `registry.corp.example/*@sha256:...`" overnight can block critical workloads from rescheduling, halting cluster/observability/ingress recovery after node failures.

### 25.2. 7-Step Rollout Roadmap

1. **Inventory current state:** all image references by namespace/workload/Pod UID, runtime `imageID`s, and platforms.
2. **Classify trust:** core system workloads, apps, vendor agents, debug containers, test namespaces.
3. **Standardize image names:** promote to approved repositories, digest pinning, signatures/attestations.
4. **Run policy in audit/warn mode:** measure false positives, webhook latency, and affected workloads.
5. **Run regression tests:** allowed/disallowed examples, sidecar injection, ephemeral UPDATE, rollback, registry outage.
6. **Canary enforce by namespace:** pick test environments, measure deployment success/denials, recovery capability.
7. **Expand enforcement with exception governance:** monitor churn, policy drift, alerts, and business SLOs.

### 25.3. Progressive Rollout Matrix

| Stage | Scope | Enforcement | Promotion Criterion |
|---|---|---|---|
| Inventory | All namespaces | None/observe | Count missing digests and unapproved repos |
| Audit | Dev/test | Log only | Resolve false positives and assign owners |
| Warn | Staging + candidate production | Warn/Audit | 100% critical workloads have release records |
| Enforce canary | One non-critical namespace | Deny | Negative tests PASS, admission HA healthy |
| Enforce expanded | Business services by tier | Deny | Availability/latency/rollbacks measured |
| Enforce baseline | Production per policy | Deny | Exceptions timeboxed, drift response active |
| Re-audit | On version/engine changes | Regression suite | No bypass from schema/API changes |

This is a guiding pattern, not a guarantee that every environment promotes at the same pace.

### 25.4. Managing System Namespaces

Many clusters run critical components from non-app registries (CNI/CSI, metrics, node agents, admission, DNS). Never adopt `exempt kube-system forever` as a default rule; establish **system-approved repositories/digests** with owners, signers, patch SLAs, asset inventories, and tight push rights. Where exemptions are unavoidable, tightly constrain them and document blast radius.

### 25.5. Rollout/Rollback of the Policy Engine Itself

The policy version/webhook deployment itself is an artifact to verify:

- Policy manifests/versions are code-reviewed and signed/tagged.
- Admission engine images pin digests + signatures.
- Kubernetes API availability is safeguarded against policy deadlocks.
- `failurePolicy`/`timeoutSeconds`/caches are explicitly configured.
- Canary-upgrade the policy engine with regression tests covering API subresources.
- Roll back both rules and attestor trust roots with approval, avoiding accidentally re-trusting revoked signers.

## 26. Ownership, RACI, and Controlling Who Can Modify Policy

### 26.1. Who Controls What?

| Role | Responsibility | Privileges to Withhold |
|---|---|---|
| Developer | Review source, test, request release | Direct push to prod artifacts, edit registry trust roots |
| Build CI identity | Build/push staging artifacts, provenance | Unconditionally approve the exact digest it just built |
| Security scanner | Scan/SBOM/VEX evidence | Unilaterally change production policy thresholds |
| Release approver | Decide promotion/digest allowlist | Bypass MFA/branch protection |
| Promotion bot | Copy approved artifacts, verify destination | Arbitrary copy from untrusted repositories |
| Namespace deploy bot | Deploy exact approved digest | Create ClusterRoleBinding, disable admission |
| Admission policy controller | Verify requests and deny unauthorized refs | Modify its own trust roots/exception lists unaudited |
| Registry admin | Repo RBAC, retention, TLS, incident | Unlogged tag mutation/deletion |
| Incident responder | Emergency containment and break-glass | Exceptions lacking expiry/owner |
| Runtime monitoring | Detect drift/`imageID` mismatches | Auto-delete workloads before determining root cause |

### 26.2. How RBAC Affects Image Policy

- `create/update deployments` submits workload proposals, yet Pod admission must still inspect them.
- `update namespaces` can alter labels used as policy selectors; restrict strictly.
- `update validatingwebhookconfigurations`/PolicyBindings/ClusterPolicies can weaken policy.
- `pods/ephemeralcontainers` lets users introduce new images into running Pods if admission lacks coverage.
- Access to registry credentials in `imagePullSecrets` enables downloading private artifacts; guard Secret RBAC separately.
- `pods/exec` does not change PodSpec images yet executes commands inside existing images; apps still need runtime least privilege.
- Control over kubelet/container runtime on nodes bypasses Kubernetes API admission; harden nodes/CRI and audit.

### 26.3. Protecting Trust Roots from Those Being Evaluated

If a CI signer identity is compromised, attackers can produce signed malicious images. If attackers can also modify allowlists/revocation bypasses, the entire gate collapses into self-approval. Separate roles, require two-person approval for critical policy/exception changes, apply KMS/HSM/OIDC workload isolation, and audit external registry/cloud IAM.

### 26.4. Expressing Image/Registry Rules as Policy-as-Code

Policies must not circulate solely as Wiki notes saying "all images must come from internal registries". Encode machine-readable rules, test fixtures, schemas, expected denials, and release catalogs; code-review them as security changes. Expired exceptions must auto-expire/deny rather than relying on someone remembering to revisit them.

## 27. CI Checks Before Admission: Avoiding Late Discovery

### 27.1. Early Static Checks

In PRs:

- Run schema validation on Kubernetes manifests and rendered Helm/Kustomize output.
- Enumerate image refs across all PodTemplates, avoiding checking only Deployment `spec.template`.
- Reject missing registries, missing digests, unauthorized repos, unapproved sidecars.
- Cross-check signed/trusted release records by source repo, service owner, and environment.
- Check Pod resource/security policies (PSA, rootless, NetworkPolicy, SA token exposure).
- Check Dockerfile base images for pinned digests and build provenance, not solely image output.
- Check CI signing key/KMS/OIDC identity constraints and separation of duties.

### 27.2. Example Pull-Request Check Pseudocode

```bash
# PSEUDOCODE workflow — script names are descriptive only, NOT built-in.
# 1. Render all Pod templates.
render_manifests "<CHART_OR_KUSTOMIZE_INPUT>" > "<RENDERED_MANIFESTS>"

# 2. Parse OCI image refs with a standard library.
validate_all_container_image_refs "<RENDERED_MANIFESTS>"

# 3. Compare against security-managed release approval catalog.
evaluate_digest_approvals "<RENDERED_MANIFESTS>" "<SIGNED_CATALOG>"

# 4. Verify full trust: signature, provenance, SBOM, CVE.
verify_release_evidence "<RENDERED_MANIFESTS>"

# 5. Run/check policy unit tests and generate report.
run_admission_policy_tests "<POLICY_FIXTURES>"
```

**These commands do not exist out of the box**; do not copy them into a terminal. Each organization selects approved tools (Helm/`kubectl kustomize`/Cosign/Kyverno CLI/OPA test/Trivy/Grype, etc. by version), configures trusted inputs, and keeps registry secrets out of artifacts.

### 27.3. Why Inspect Both Source and Rendered YAML?

Helm charts have `values.image.repository` + `values.image.tag`, Kustomize has image transformers, and operators inject defaults; deployed manifests can differ from source. Inspecting **final rendered** data catches `latest`/untrusted repos generated from templates. Still, admission must check created Pods because webhook mutations and runtime operator paths can add images post-PR.

### 27.4. CI Error Classification

| Error | Proper Fix | Do Not Fix By |
|---|---|---|
| Missing digest | Resolve signed approved artifact digest and pin | Adding tag `stable` |
| Wrong registry | Promote to approved registry, re-verify | Allowlisting public registries cluster-wide |
| Unapproved repo | Move to owned repo or request explicit exception | Allowing wildcard `*` |
| Signature mismatch | Check digest/trust root/signer/provenance | Disabling signature/claims verification |
| Scan fails | Patch/rebuild or approved VEX/temporary exception | Suppressing all CVEs |
| Unknown sidecar | Review injection/source/provenance | Skipping `initContainers` checks |
| Ephemeral denied | Proper RBAC/approved debug image & policy | Granting `cluster-admin` |
| CI vs. admission differs | Reconcile rendered/live objects, policy versions | Disabling admission to make pipeline green |

## 28. Edge Cases That Must Become Policy Tests

### 28.1. Image Lacking Explicit Registry

`image: nginx` or `image: busybox:1.36` normally resolves to Docker Hub's default namespace/registry, not an internal registry. Production policy should mandate explicit canonical registries (save approved special cases).

### 28.2. Image With Both Tag and Digest

`registry.corp.example/apps/api:v1@sha256:<D1>` pulls by digest in Kubernetes; release linters may forbid combining tag+digest to avoid reader confusion, or allow it while auditing/approving strictly by digest, **never tag**.

### 28.3. Signed Registry Index Whose arm64 Child Was Never Scanned

Release scanned only `linux/amd64` while the cluster runs a `linux/arm64` autoscaler. Fail promotion or constrain node platforms until arm64 attestation coverage is met. An index digest does not imply identical CVEs across platforms.

### 28.4. Vendor Images and External Registries

An absolute ban on external registries may break system vendors; the safer pattern is promoting vendor images **by digest into an internal repository after review**, preserving source provenance/attestations and advisory monitoring. If direct external pulls are allowed, use tightly scoped repo/digest/signer policies rather than broad host allowlists.

### 28.5. Registry Mirror Returning Unauthorized Bytes

If runtime pulls `sha256:D1`, manifest bytes with a different hash fail verification; however, a mirror could still serve **valid-hash yet unapproved/revoked** artifacts if the admission check was skipped or misconfigured. Mirrors need TLS, auth, integrity checks, and scope governance.

### 28.6. Image Refs in Init/Native/Ephemeral Containers

Main app image is valid while init uses `alpine:latest` or ephemeral debug comes from a public registry: policy must still DENY. Native sidecars sit in `initContainers`, app-style sidecars in `containers`. Never miss `ephemeralContainers` when matching update subresources.

### 28.7. Cluster-Level Webhooks and Namespace Exemptions

Mutating/validating webhooks follow matchers/selectors and exclusions. Misconfigured selectors or overly broad system namespace exclusions let workloads slip through unintentionally. Write tests for Namespace label changes, `objectSelector` spoofing, admission service outages, and missing PolicyBindings.

### 28.8. Previously Valid Cached Image Now Revoked

`imagePullPolicy: IfNotPresent` can reuse local caches, yet new Pods still pass admission; if approval is revoked while cached results remain stale, a security gap persists. Design cache revocation, runtime inventory, and node image GC/vulnerability response rather than relying solely on registry pulls.

### 28.9. `ImagePullBackOff` or Failures Because Signature Referrers Were Not Copied

A migration copies manifests without copying OCI referrers/signatures, causing verifiers to fail despite valid image digests/contents. Fix by copying OCI attachments properly and re-verifying—not by disabling signature requirements.

### 28.10. Container Runtime Using Registry Aliases

PodSpec may name an internal logical registry while CRI actually pulls from a cache endpoint. Mappings must be managed and verified; if aliases fall outside policy, inspect node/CRI config rather than widening allowlists unnecessarily.

### 28.11. Mirror/Registry Outage During Auto-Scale

The Pod image is cached on existing nodes, yet autoscaling adds a fresh node that cannot pull. HA/replication/credential policies and rollbacks must account for capacity recovery. Granting exceptions to unverified images does not fix registry outages and adds risk.

## 29. Triaging: Admission Rejected, Pull Failure, and Runtime Mismatch

### 29.1. Classify Before Fixing

| Symptom | Typical Root Layer | Scoped Checks |
|---|---|---|
| `admission webhook denied request` | Registry/digest/signature/policy | Error message, policy/version, PodSpec |
| `ValidatingAdmissionPolicy denied` | CEL rule/binding/namespace label | Policy conditions and type-checking |
| `Failed to call webhook` | DNS/TLS/network/HA/timeouts | Admission service health, `failurePolicy` |
| `ErrImagePull` | Registry auth/TLS/name/digest | Pod events, registry logs |
| `ImagePullBackOff` | Retry/backoff after pull failure | `kubectl describe pod`, node events |
| `ImageInspectError` | CRI/runtime image metadata | CRI error/version and image state |
| `CrashLoopBackOff` | Process started then failed | App/init logs and exit code; not always image policy |
| `Signature not found` | Referrers/legacy storage, wrong digest | Registry copy/OCI subject check |
| `Signature invalid` | Wrong key/identity/subject/corruption | Signer roots/provenance |
| `No approved digest` | Release catalog mismatch/expiry | Signed approval record |
| `Ready=false` | Application/readiness dependencies | App/sidecar health, unrelated to image signer |
| Runtime `imageID` mismatch | Index/child/config difference or drift | Map OCI manifests and CRI semantics |
| Pod stays running after revoke | Admission not retroactive | Runtime inventory/IR controller |

### 29.2. Safe Debugging Sequence

```bash
# READ-ONLY; use authorized context/namespace.
kubectl config current-context
kubectl -n security-lab get pods -o wide
kubectl -n security-lab describe pod image-policy-review
kubectl -n security-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n security-lab auth can-i create pods
```

Never run `kubectl -n kube-system delete ...` or edit cluster-wide webhooks to "see if policy caused the error" without change approval. Pod events/logs may include URL/credential metadata in error messages; sanitize findings before sharing.

### 29.3. Signature Diagnostics

1. Read the **requested digest** in PodSpec.
2. Identify the OCI subject the signature is attached to.
3. Check trust keys/cert identities/issuers/CA roots.
4. Check registry repository and signature/referrer storage.
5. Check attestation subject and predicate.
6. Check signer key rotation/revocation and approval expiry.
7. Check admission cache/version/offline bundle.
8. Test against an approved lab artifact rather than disabling verification.
9. Record accurately whether the error is **not found**, **identity mismatch**, **subject mismatch**, **policy denies**, or **registry timeout**.
10. Escalate to the proper owner with a rollback path.

### 29.4. Measures to Avoid

- Switching to `imagePullPolicy: Never` to bypass auth/registry.
- Enabling `insecureSkipTLSVerify`/insecure registries in production to ignore TLS errors.
- Disabling image signature checks cluster-wide to fix one workload.
- Granting `cluster-admin` to CI deployers or webhook ServiceAccounts.
- Opening `registry.corp.example/*` to every namespace.
- Picking a random internet-supplied digest instead of the release catalog digest.
- Deleting logs/Pod statuses before preserving evidence.

## 30. Safe Deployment Pattern: Deployment + Release Record + Evidence

### 30.1. Context

Application `payments-api` runs in Namespace `payments-prod`, permitted to use:

- App image: `registry.corp.example/apps/payments@sha256:<APP_DIGEST>`.
- Init image: `registry.corp.example/platform/verify-config@sha256:<INIT_DIGEST>`.
- Native sidecar: `registry.corp.example/platform/log-agent@sha256:<LOG_DIGEST>`.
- ServiceAccount `payments-runtime` needs no Kubernetes API access; automount disabled.
- PSA Restricted/NetworkPolicy/Pod resources/registry permission policies reviewed.

### 30.2. Deployment Template for Code Review

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments-prod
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
      serviceAccountName: payments-runtime
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      initContainers:
        - name: verify-config
          image: registry.corp.example/platform/verify-config@sha256:<INIT_DIGEST>
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
        - name: log-agent
          restartPolicy: Always
          image: registry.corp.example/platform/log-agent@sha256:<LOG_DIGEST>
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
      containers:
        - name: payments-api
          image: registry.corp.example/apps/payments@sha256:<APP_DIGEST>
          imagePullPolicy: IfNotPresent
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
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 512Mi
```

**Design manifest only; do not apply directly.** Digests are placeholders; binaries/health checks/volumes/resources of init/sidecar are incomplete; Namespace and SA do not yet exist; probes/full release workflows, NetworkPolicy, and deployment approvals are omitted. Production policies must verify **three separate digests** and a Kubernetes version supporting native sidecars.

### 30.3. Policy Decision Report

```text
Release:
  source: payments/main@<GIT_SHA>
  build provenance: <SIGNED_PROVENANCE>
  app index digest: <APP_DIGEST>
  init digest: <INIT_DIGEST>
  native sidecar digest: <LOG_DIGEST>

Trust:
  approved registry + repositories: PASS
  exact sha256 digests: PASS
  signer identity/issuer: PASS
  attestation subjects: PASS
  SBOM and platform scans: PASS
  vulnerability policy: PASS
  environment/namespace approval: PASS

Admission:
  policy version: <HASH>
  operation: Pod CREATE
  decision: ALLOW

Runtime:
  Pod UIDs: <POD_UIDS>
  imageIDs/platform resolution: verified according to CRI
  rollout functional tests: PASS
  pending exceptions: NONE
```

This is a sample of **expected evidence**, containing no live measurement data. A PASS mark is valid only with documented source proof and timestamp; never copy PASS without running actual verification binaries.

### 30.4. Path from Approved Release to Runtime

```mermaid
flowchart TD
    APP["Protected source and builder"] --> IMAGE["OCI image index and platform digests"]
    IMAGE --> EVID["Signatures + SBOM + scans + provenance"]
    EVID --> APPROVE["Approved release catalog"]
    APPROVE --> DEP["Deployment references exact digests"]
    DEP --> PODEM["Pod admission checks ALL images"]
    PODEM --> NODE["CRI pull by digest with registry credentials"]
    NODE --> OBS["Observed imageID/platform in Pod status"]
    OBS --> Q{"Matches approved release evidence?"}
    Q -->|"Yes"| MON["Monitor revocation/drift"]
    Q -->|"No"| IR["Investigate and contain mismatch"]
```

### 30.5. Sample Conclusion

A deployment is "artifact-policy compliant" only when source/trust records, YAML references, admission decisions, and runtime observations all point to the **approved release**. That still does not rule out application RCEs, Kubernetes RBAC flaws, Secret exposures, or runtime vulnerabilities—all `DEVSECOPS_CONTAINER_SECURITY` controls must operate together.

## 31. Lab 1 — Parsing OCI Image References and Detecting Registry Allowlist Bypasses

### 31.1. Goal

Read host/repo/tag/digest accurately before writing policies. This is a **tabletop**, using no internet and pulling no images. Assume prod policy requires:

```text
Approved registry:
  registry.corp.example

Approved repositories for payments-prod:
  apps/payments
  platform/approved-proxy

Digest syntax:
  @sha256: + exactly 64 lowercase hexadecimal characters

Approval catalog:
  only exact reviewed digests A or B, never unknown digest
```

Symbols `<D_A>`, `<D_B>`, `<D_X>` represent distinct **valid 64-hex** strings. They are placeholders and cannot be pulled.

### 31.2. Input Table

| # | Image Reference (shortened digest) | Format/Source Verdict | Full Policy Verdict |
|---|---|---|---|
| 1 | `registry.corp.example/apps/payments@sha256:<D_A>` | PASS | ALLOW if evidence A is valid |
| 2 | `registry.corp.example/apps/payments:stable` | FAIL, tag only | DENY |
| 3 | `registry.corp.example.evil.invalid/apps/payments@sha256:<D_A>` | FAIL host | DENY |
| 4 | `registry.corp.example/apps/payments-debug@sha256:<D_A>` | FAIL repo | DENY |
| 5 | `registry.corp.example/quarantine/payments@sha256:<D_A>` | FAIL repo | DENY |
| 6 | `registry.corp.example/platform/approved-proxy@sha256:<D_B>` | PASS | ALLOW if B approved |
| 7 | `registry.corp.example/platform/approved-proxy@sha256:<D_X>` | PASS format | DENY, digest unapproved |
| 8 | `docker.io/library/nginx:1.27` | FAIL registry/digest | DENY |
| 9 | `nginx` | FAIL implicit registry/tag | DENY |
| 10 | `registry.corp.example:5000/apps/payments@sha256:<D_A>` | FAIL expected host:port | DENY if port not allowed |
| 11 | `registry.corp.example/apps/payments:v1@sha256:<D_A>` | Semantics: digest wins | Lint policy-dependent; approve on A |
| 12 | `registry.corp.example/apps/payments@sha256:1234` | FAIL truncated digest | DENY |

### 31.3. Exercises

1. Explain why #3 easily bypasses `startsWith("registry.corp.example")`.
2. Why does #7 pass format regex yet fail the approval catalog?
3. Image #11 has both tag and digest; which component does Kubernetes use to pull?
4. If a team replaces the image host with a CNAME alias, should it be allowed automatically? No, unless an approved canonical mapping policy exists.
5. If an attacker pushes an image to `quarantine` in the same registry, is #5 allowed? No.
6. If policy permits only sha256, does another digest algorithm PASS? No.
7. If the image is an OCI index digest, what platform/SBOM evidence is still needed?
8. Why is an image named `nginx` not considered internal merely because the cluster uses an internal mirror?

### 31.4. Deliverable Artifact

```text
Canonical registry host/port:
Repository exact path:
Tag present? (Y/N)
Digest algorithm/hex length:
Exact approved digest match? (Y/N)
Signer/provenance evidence valid? (Y/N)
Expected allow/deny and rationale:
Ambiguity due to registry alias/platform?:
```

**Passing Criterion:** all 12 inputs classified accurately without equating valid digest syntax with approved digests, requiring no live registry pull/scan.

## 32. Lab 2 — Authoring Approval Decisions for Namespaces and Repos

### 32.1. Context

Two teams share one registry with distinct permission boundaries:

```yaml
# DATA MODEL — not a Kubernetes built-in Policy.
policy:
  payments-prod:
    allowedRepositories:
      - registry.corp.example/apps/payments
      - registry.corp.example/platform/approved-proxy
    requireDigest: true
    requireTrustedSignature: true
    allowUnapprovedDigest: false
    requireRecentScan: true
  inventory-prod:
    allowedRepositories:
      - registry.corp.example/apps/inventory
      - registry.corp.example/platform/approved-proxy
    requireDigest: true
    requireTrustedSignature: true
    allowUnapprovedDigest: false
```

Release catalog (mock data):

| ID | Repo | Digest | Trusted Signature? | Scan Policy | Prod Approval |
|---|---|---|---|---|---|
| A | `apps/payments` | `D_A` | PASS | PASS | payments-prod |
| B | `apps/inventory` | `D_B` | PASS | PASS | inventory-prod |
| C | `platform/approved-proxy` | `D_C` | PASS | PASS | both namespaces |
| D | `apps/payments` | `D_D` | FAIL signer | PASS | none |
| E | `apps/payments` | `D_E` | PASS | Critical CVE unwaived | none |
| F | `apps/payments` | `D_F` | PASS | PASS | expired yesterday |

### 32.2. Verdicts

| Request | Expected |
|---|---|
| `payments-prod` uses A + C | ALLOW |
| `payments-prod` uses B + C | DENY: cross-team repo |
| `inventory-prod` uses B + C | ALLOW |
| `inventory-prod` uses A | DENY |
| `payments-prod` uses D | DENY signer |
| `payments-prod` uses E | DENY risk |
| `payments-prod` uses F | DENY expired |
| `payments-prod` uses tag `stable` pointing to A | DENY missing digest |
| `payments-prod` uses C with a different unreviewed digest | DENY |
| Deployment with approved app A + unapproved init D | DENY whole Pod |

### 32.3. Tasks

1. Write a JSON/YAML "release decision" for A including reviewer, source commit, signer, signed SBOM/scan, expiry, and exact digest.
2. Explain why shared repo C may only be used when service ownership/platform signers are protected.
3. If approval for C expires, are both `payments-prod` and `inventory-prod` affected? Yes, for future admissions under policy.
4. If image A gets a new CVE, are running Pods deleted automatically by admission? No.
5. If a CI bot can write directly to the approval store, what risk arises? Self-authorization.
6. If policy checks only registry host, which cases slip through? B/D/E/F on the same host.
7. If a new release `D_G` is approved in staging, is it automatically allowed in production? No.
8. What can a namespace allowed to patch `image-policy.corp.example/enforce=false` do? Create a policy bypass if admission bindings rely on unprotected labels.

### 32.4. Submission Template

```yaml
releaseDecision:
  namespace: payments-prod
  service: payments-api
  repository: registry.corp.example/apps/payments
  digest: sha256:<APPROVED_DIGEST_A>
  approvedBuildIdentity: "<CI_IDENTITY>"
  subjectProvenance: "<PROVENANCE_REF>"
  sbom: "<SBOM_REF>"
  scan: "<SCAN_RESULT_REF>"
  verdict: ALLOW
  reviewer: "<APPROVER>"
  approvalId: "<TICKET>"
  approvedAtUTC: "<TIMESTAMP>"
  expiresAtUTC: "<TIMESTAMP>"
```

**Passing Criterion:** each allowance properly scopes namespace/repo/digest/signature/approval; never use cluster/registry-wide wildcards.

## 33. Lab 3 — Simulating a Tag-to-Digest Race in CI/CD

### 33.1. Simulation Data

```text
Day 1, 08:00: pipeline builds digest A, scans A, signs A.
Day 1, 09:00: tag stable resolves to A.
Day 1, 11:00: an unreviewed build B changes stable to B.
Day 1, 12:00: deployment submits image:stable to Kubernetes.
Day 1, 12:10: node-1 uses cached A, node-2 pulls B.
```

Never mutate real tags on production registries in a lab. Conduct strictly as a tabletop or on an isolated instructor-managed lab registry.

### 33.2. Three Test Policies

| Policy | Behavior | Conclusion |
|---|---|---|
| P1: only allowed registry | `image:stable` passes | Does not stop B |
| P2: require digest | `image:stable` denied | Stops tag race at admission |
| P3: require exact approved digest/signature/provenance | `image@A` allowed, `image@B` denied | Ties release to artifact |

### 33.3. TOCTOU Diagram

```mermaid
sequenceDiagram
    participant CI as Trusted CI
    participant R as Registry tag stable
    participant K as Admission
    participant N as Node runtime
    CI->>R: Push/scan/sign A
    R-->>CI: stable = A
    Note over R: Tag later updated to B
    K->>R: If policy only checks stable? 
    R-->>K: Reference accepted
    N->>R: Resolve stable during pull
    R-->>N: B (unreviewed)
    Note over K,N: Fix: admit only exact approved digest A
```

### 33.4. Questions

1. How many distinct artifacts can run even though PodSpecs specify the exact same tag?
2. Does `imagePullPolicy: Always` fix P1? No—in fact it may resolve to B even more frequently.
3. Does `imagePullPolicy: IfNotPresent` guarantee A? No, it depends on cache state.
4. If PodSpec uses `:stable@sha256:A`, which artifact gets pulled? A by digest.
5. Why can scan log "A PASS" not be copied as approval for B?
6. If the registry enforces immutable tags, are digests still needed? Yes, for unambiguous artifact identity/auditing/rollbacks.
7. Could a new `linux/arm64` node receive a different child manifest of index A? Yes, platform-specific child.
8. If registry admins are compromised, does the policy block all attacks? No; trust roots/signers/approved evidence still matter.
9. Which data proves node-2 ran B? Pod UID/observed `imageID`/manifest mapping/registry tag history.
10. What is the production remediation? Pin approved digest A or release a patched digest with canary and readback.

### 33.5. Artifact

```text
Requested image:
Resolved tag history:
Scanned/signed digest:
Approved digest:
Observed runtime digests/platforms:
Policy P1/P2/P3 outcome:
Root cause:
Fix + regression test:
```

**Passing Criterion:** learner accurately identifies the TOCTOU gap, distinguishes tag pinning from digest pinning, and includes a negative test for B.

## 34. Lab 4 — Multi-Architecture Image Index, Index Signing, and Per-Platform Scanning

### 34.1. Prompt

Image `registry.corp.example/apps/reporting@sha256:INDEX_A` is an OCI image index:

```text
Index INDEX_A:
  linux/amd64 -> AMD64_A
  linux/arm64 -> ARM64_A

Evidence:
  Signature on INDEX_A: PASS (trusted CI)
  amd64 SBOM/scan: PASS
  arm64 SBOM/scan: NOT FOUND
  Source provenance for INDEX_A: PASS

Cluster:
  general nodes: linux/amd64
  autoscaler may add linux/arm64 nodes
```

### 34.2. Tasks

1. Should `INDEX_A` be allowed in a dual-arch cluster? **Not yet**, because arm64 evidence is missing per policy.
2. Does signing the index bind child refs? Yes, the index content hash commits child descriptors, yet per-platform risks differ.
3. Does an amd64 scan prove arm64 is safe? No.
4. If a Deployment uses a `nodeSelector` restricting to amd64, can it be temporarily allowed? Per risk policy, if node-scheduling enforcement is trustworthy and the platform set is checked.
5. If users can freely edit `nodeSelector`, what is the risk? They can bypass the intended platform boundary.
6. If the pipeline signs `AMD64_A` separately yet deploys `INDEX_A`, what trust policy test is needed? Subject mismatch/index signature.
7. If a registry copy rebuilds `INDEX_B`, can `INDEX_A`'s approval be reused? Not automatically; verify destination digest and chain-of-custody.
8. If runtime status `imageID` shows a config digest instead of the index digest, is that definitely an attack? No; map CRI/OCI references first.

### 34.3. Verdict Matrix

| Platform/Subject | Signature | Scan | Release Verdict |
|---|---|---|---|
| `INDEX_A` | Verified | Aggregated policy check pending | Not final |
| `AMD64_A` | Derived from verified index | PASS | Eligible amd64 |
| `ARM64_A` | Derived from verified index | Missing | Ineligible arm64 |
| `INDEX_B` after copy | Not yet verified | Unknown | DENY |
| New digest `INDEX_C` signed by unknown signer | Fail trust | PASS scan | DENY |

### 34.4. Illustrative Commands for Reading OCI Metadata

```bash
# LAB-ONLY / READ-ONLY: approved public/test artifact and network/registry access.
# skopeo, crane, or oras must be installed from an approved source.
crane manifest "registry.corp.example/apps/reporting@sha256:<INDEX_DIGEST>"
cosign verify --key ./trusted-release-cosign.pub \
  "registry.corp.example/apps/reporting@sha256:<INDEX_DIGEST>"
```

`crane manifest` prints the full OCI index JSON; in reports store only relevant descriptors/platforms and digests, never dump private registry credentials. Do not run without an approved lab registry/image.

### 34.5. Passing Criterion

Present the `INDEX→amd64/arm64` child diagram, per-platform evidence table, and clear allow/deny verdicts. Never treat a single image signature as proof all platforms are CVE-free.

## 35. Lab 5 — Unit-Testing `ValidatingAdmissionPolicy` and Detecting Rule Bypasses

### 35.1. Goal

Test the CEL policy from Section 17 **using mock data** before applying to any cluster. Distinguish:
- Registry/repo/digest **format** match.
- **Approved digest** match against the release catalog.
- Images across **all container arrays**.
- **Subresource UPDATE** vs. Pod CREATE.
- Proper namespace selection/binding application.

Without a sandbox cluster, complete the full exercise on the table below. **Never apply a production `ValidatingAdmissionPolicy`/Binding just to experiment.**

### 35.2. Test Fixture Suite

Assume `APP_A`, `INIT_I`, and `SIDECAR_S` are approved; `UNKNOWN_X` has 64 valid hex characters yet is **unapproved**.

| Test | Pod/Container Image | CEL Format | Full Trust Gate |
|---|---|---|---|
| T1 | App A right repo/digest | PASS | ALLOW |
| T2 | App tag `stable` no digest | DENY | DENY |
| T3 | App from host `registry.corp.example.evil.invalid` | DENY | DENY |
| T4 | App from `quarantine/*` | DENY | DENY |
| T5 | App right repo digest `UNKNOWN_X` | PASS | DENY |
| T6 | App A, init from public registry | DENY | DENY |
| T7 | App A, native sidecar from public registry | DENY | DENY |
| T8 | App A, injected app-style sidecar tag only | DENY | DENY |
| T9 | Ephemeral debug unknown image | DENY if bad format | DENY if unapproved digest |
| T10 | Namespace does not match binding | Rule unenforced in that scope | **Policy coverage gap** if scope wrong |
| T11 | `PolicyBinding` missing | Rule definition inactive | **Policy coverage gap** |
| T12 | Registry/signature backend unavailable | CEL format may PASS | DENY/approved cache per policy |

### 35.3. YAML Test Case (Do Not Deploy)

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: image-policy-negative-lab
  namespace: security-lab
spec:
  containers:
    - name: app
      image: registry.corp.example/apps/payments:stable
```

If `image-policy.corp.example/enforce=true` and the binding applies, expected is **DENY** for missing digest. If still ALLOWED:

1. Do the policy and binding exist?
2. Are namespace labels set and protected from tenant edits?
3. Is admission action `Deny` rather than `Warn/Audit`?
4. Does the rule match `pods CREATE`?
5. Do CEL expression compilation/typechecking statuses show warnings?
6. Are exemptions/operator bypasses active?
7. In what order are images mutated during admission?
8. Were admission integration tests run on the exact API server version?

### 35.4. Read-Only Config Checks in a Lab Cluster

```bash
# READ-ONLY. If lacking get/list admission permissions, use test fixtures.
kubectl config current-context
kubectl get validatingadmissionpolicies
kubectl get validatingadmissionpolicybindings
kubectl get namespace security-lab --show-labels
kubectl -n security-lab auth can-i create pods
```

`kubectl apply --dry-run=client` tests only local CLI/client schemas; it **is not** a server/admission policy check. `--dry-run=server` (when approved) invokes admission/webhooks without persisting Pods; still inspect webhook side effects and never test on production.

### 35.5. Passing Criterion

At least 12 accurate outcomes distinguishing CEL-only PASS from full-trust DENY, proving the policy **has a binding** rather than just a definition. Do not create real cluster-wide policies in this exercise.

## 36. Lab 6 — Verifying Cosign Subject Digest and Signer Without Relying on Tag Names

### 36.1. Preparation

Instructor provides a **signed lab artifact**, real digest, public key or trusted keyless identity/issuer, and another artifact with an unapproved signer/digest. Learners need not generate new signing keys or push to enterprise registries. Without lab artifacts, analyze the tabletop matrix.

### 36.2. Read-Only Key-Based Command

```bash
# LAB-ONLY, requires real trusted key and image digest.
cosign verify \
  --key ./trusted-release-cosign.pub \
  "registry.corp.example/lab/approved@sha256:<SIGNED_DIGEST>"
```

Never use `./trusted-release-cosign.pub` fetched from an unverified source; keys must be distributed by the instructor via an approved channel. Inspect Cosign exit codes and verifier claims rather than seeing JSON output and assuming APPROVED.

### 36.3. Keyless Identity Verification

```bash
# LAB-ONLY, must use exact real trusted identity and OIDC issuer.
cosign verify \
  --certificate-identity="<TRUSTED_IDENTITY>" \
  --certificate-oidc-issuer="<TRUSTED_ISSUER>" \
  "registry.corp.example/lab/approved@sha256:<SIGNED_DIGEST>"
```

If the signature is valid yet issuer/identity fails to match, policy must DENY. Never drop identity flags to "make it pass"; email domains alone are insufficient when policy requires a specific CI workflow identity.

### 36.4. Test Matrix

| Scenario | Verification | Prod Policy |
|---|---|---|
| Digest A signed by allowed key/identity, subject A | PASS | Still requires release approval/scan |
| A signed validly, yet repo does not belong to namespace | PASS crypto | DENY environment policy |
| A signed by untrusted key | FAIL trust | DENY |
| Tag `stable` points to B, signature only on A | FAIL subject for B | DENY |
| Signature on child `AMD64_A`, request index `INDEX_A` | Does not default-PASS index | DENY until matching subject verified |
| Signed A, yet CVE policy failed | PASS crypto | DENY |
| Signed A, yet approver revoked | PASS crypto | DENY |
| Registry lacks signature/referrer due to copy error | FAIL/UNKNOWN | DENY or approved exception |
| Valid signature, yet source branch unprotected | PASS crypto | DENY provenance rule |
| Repacked artifact B with altered content | Digest B differs | Must verify/release B |

### 36.5. Workarounds Never to Use

- `cosign verify --check-claims=false` to skip subject claims.
- Dropping `--certificate-identity` or issuer requirements.
- Trusting public keys supplied by the unapproved image publisher itself.
- Re-signing unreviewed images with trusted production keys.
- Copying raw CI registry tokens into terminals/log reports.

### 36.6. Report

```text
Artifact repository/digest:
Platform/index vs child subject:
Trusted verification method (public key / keyless):
Trusted identity/issuer (no secrets):
Signature verification outcome:
Attestation subject/provenance evidence:
Release approval status:
Negative-case reason:
Report UTC and tool version:
```

**Passing Criterion:** distinguish cryptographic PASS from "authorized to deploy", never use mutable tags as release identities, and record the exact subject digest.

## 37. Lab 7 — Blocking Out-of-Allowlist Init/Sidecar and Ephemeral Images

### 37.1. Goal

Prove policy checks the **entire PodSpec**, not just the main app, and examine the impact of ephemeral containers added post-Pod-CREATE. Conduct as a tabletop or policy engine lab unit test; never inject debug images into production Pods.

### 37.2. Sample Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: all-containers-policy-review
  namespace: security-lab
spec:
  initContainers:
    - name: config-prepare
      image: registry.corp.example/platform/verify-config@sha256:<APPROVED_INIT>
    - name: proxy
      restartPolicy: Always
      image: registry.corp.example/platform/approved-proxy@sha256:<APPROVED_PROXY>
  containers:
    - name: api
      image: registry.corp.example/apps/payments@sha256:<APPROVED_APP>
```

A webhook may inject a regular app sidecar `logger` into `containers[]`; an operator may add an ephemeral `debugger` via `pods/ephemeralcontainers` UPDATE.

### 37.3. Positive/Negative Matrix

| Scenario | Expected |
|---|---|
| App, init, proxy all approved | Pod CREATE ALLOW |
| App approved, init from public `busybox:latest` | Pod CREATE DENY |
| App approved, proxy digest revoked | Pod CREATE DENY |
| App approved, injected logger from unauthorized registry | Final Pod CREATE DENY |
| App approved, init approved, ephemeral debug image approved | Update may ALLOW if RBAC/PSA/policy pass |
| Ephemeral debug from unauthorized registry | UPDATE `pods/ephemeralcontainers` DENY |
| Ephemeral debug signed, yet signer unauthorized | DENY |
| Ephemeral debug privileged profile in Restricted namespace | PSA DENY |
| Developer lacks `pods/ephemeralcontainers` | RBAC DENY, no image run |
| Tenant edits Namespace label to exempt policy | Security governance failure |
| Policy matches only Pod CREATE | May miss ephemeral UPDATE |

### 37.4. Read-Only RBAC Check

```bash
kubectl config current-context
kubectl -n security-lab auth can-i get pods
kubectl -n security-lab auth can-i patch pods/ephemeralcontainers
kubectl -n security-lab auth can-i update pods/ephemeralcontainers
kubectl -n security-lab auth can-i create pods
```

Never run `kubectl debug --profile=sysadmin` to demonstrate policy bypasses. If your policy engine offers an offline `test`/`apply` CLI, use prepared fixtures and expected outcomes; otherwise complete the tabletop.

### 37.5. Checking Injected Images at the Right Stage

```text
Helm template before mutation:
  only app A

After mutating webhook:
  app A + logger L

Admission final check:
  A approved? yes
  L approved? no
  Result: deny
```

If CI inspects only pre-mutation templates, this slips through; admission must verify the final Pod. Logs must also record the webhook name/identity/version whenever it modifies a Pod spec.

### 37.6. Passing Criterion

Identify all three image arrays, name exact `CREATE`/`UPDATE` subresource operations, and test at least one injected sidecar case and one ephemeral debug case. Never run images from unapproved sources to test.

## 38. Lab 8 — Registry Outage and Break-Glass Tabletop

### 38.1. Scenario

```text
09:00 Prod admission signature verifier healthy.
09:10 Registry signature/referrer endpoint returns 503.
09:15 New payment Pod needs to scale up.
09:20 Previous release digest A is approved, but validation cache TTL is stale.
09:25 A hotfix digest B is available only in staging.
09:30 Incident commander requests emergency capacity recovery.
09:40 Engineer proposes disabling all image policy webhooks cluster-wide.
```

Never take down a real registry or admission service in the lab; analyze failure modes on paper.

### 38.2. Decisions

| Proposal | Assessment | Preferred Verdict |
|---|---|---|
| Disable all webhooks / `failurePolicy: Ignore` in prod | Risks admitting unverified images | DENY broad action; narrow IR exception if needed |
| Try pulling public `payments:latest` | Untrusted artifact, mutable tag | DENY |
| Use verified cached approved digest A within trust TTL | Acceptable if policy explicitly supports | Conditional ALLOW |
| Use A even though signer was revoked | Invalid trust | DENY |
| Use B unapproved for production | Lacks release evidence | DENY/expedited approval |
| Promote B after scanning/signing/verifying destination digest | Proper hotfix pipeline | ALLOW if evidence/approval valid |
| Use trusted internal mirror with identical digest & metadata | Can restore pulls | ALLOW if mirror approved |
| Enable `imagePullPolicy: Never` across namespace | Fails to fix admission/registry trust, bypasses auth | DENY |
| Timeboxed exception for exact digest B with two-person approval | Acceptable under emergency risk policy | Conditional ALLOW/monitor |
| No safe path to scale new instances | Availability outage | Report blocker and invoke DR/IR; never fail open silently |

### 38.3. Outage Decision Flow

```mermaid
flowchart TD
    OUT["Registry/signature verifier unavailable"] --> HAVE{"Approved exact digest and verified evidence available?"}
    HAVE -->|"Yes"| CACHE{"Trusted cache/mirror valid and within policy?"}
    HAVE -->|"No"| HOTFIX["Expedited build-scan-sign-approve"]
    CACHE -->|"Yes"| RUN["Limited approved rollout + monitoring"]
    CACHE -->|"No"| IR["Fail closed + IR/DR owner review"]
    HOTFIX --> SIGN{"Approval and verifier recovered?"}
    SIGN -->|"Yes"| RUN
    SIGN -->|"No"| BREAK{"Explicit break-glass exact digest/TTL approved?"}
    BREAK -->|"Yes"| LIMIT["Scoped exception, compensating controls"]
    BREAK -->|"No"| IR
    RUN --> VALIDATE["Confirm runtime imageID and revoke exception"]
    LIMIT --> VALIDATE
```

### 38.4. What to Record

- UTC timeline and affected service SLOs.
- Registry endpoints, mirrors, TLS/credential scopes, and status.
- Trust verifier/policy versions, caches, TTLs, and revocation info.
- Available release digests, signatures/approvals, and platform coverage.
- Affected namespaces/Pods, `imagePullPolicy`/CRI behavior.
- Distinction between admission errors and `ImagePullBackOff`.
- Proposed exceptions, approvers, expiry, rollback, and audit.
- Post-recovery runtime `imageID`s and follow-up actions.
- Remaining unknowns, security/availability tradeoffs, and owners.

### 38.5. Post-Incident Verification

1. Admission engine/registry healthy; verifying live signer/approval data.
2. Every emergency image digest inventoried and re-evaluated.
3. Exceptions expired/revoked; no labels/Bindings left disabled.
4. Pods show runtime `imageID`s matching approved releases.
5. Registry/mirror replication/signature referrers integrity PASSES.
6. Credentials/retag rights reviewed.
7. Negative tests reject unapproved images post-recovery.
8. Image verification load/latency/SLOs measured, not just exit codes.

**Passing Criterion:** articulate availability vs. supply-chain trust tradeoffs, maintain fail-closed when evidence is lacking, provide a narrow break-glass path, and define a revocation plan.

## 39. Pre-Production Checklist for Image, Registry, and Digest Controls

### 39.1. Registry/Repository/Image Reference

- [ ] Service owner, namespace, environment, and risk tier known for every workload.
- [ ] Image references parsed per OCI/Docker grammar; no plain text prefix checks.
- [ ] Registry hostname/port matched exactly, handling shorthand/default registries.
- [ ] Repositories allowlisted by path segment, tenant ownership, and environment.
- [ ] Spoofed registry suffixes such as `registry.corp.example.evil.invalid` rejected.
- [ ] Wildcards like `registry.corp.example/*` disallowed for arbitrary production apps.
- [ ] Image references carry explicit `@sha256:<64hex>`; tag-only disallowed.
- [ ] Tag+digest semantics honored; Kubernetes pulls by digest.
- [ ] Digest algorithm, hex length, and canonical ref validated.
- [ ] Digests checked against the release catalog, not syntax alone.
- [ ] OCI image index and child manifest digests distinguished.
- [ ] `linux/amd64` and `linux/arm64` images scanned per actual target platform.
- [ ] Registry copy/promotion preserves or re-verifies destination digests.
- [ ] OCI referrers/signatures/SBOMs/attestations preserved across mirrors.
- [ ] Production registries enforce HTTPS/TLS; no insecure registries.
- [ ] Registry push/delete/retag RBAC scoped per repo with auditing/immutability.
- [ ] No init scripts downloading unverified binaries via mutable tags/URLs.
- [ ] Cache/mirror/upstream mappings reviewed; internal hosts not blindly trusted.

### 39.2. Build/Scan/Sign/Approve

- [ ] Source repo, protected ref, commit SHA, and code owner review recorded.
- [ ] CI builder identity/provenance confirms approved source/workflow/materials.
- [ ] Base images digest-pinned, scanned, and trust-verified.
- [ ] SBOM matches subject digest and platform scope.
- [ ] CVE scans record scanner version, DB version, timestamp, and results.
- [ ] VEX waivers carry trusted authors, justification, owner, and expiry.
- [ ] License/secret/malware policies enforced per risk profile.
- [ ] Key-based signers use trusted key distribution or KMS/HSM.
- [ ] Keyless signers enforce **OIDC issuer and exact identity**.
- [ ] Payload claims and transparency checks are never disabled arbitrarily.
- [ ] Image signature subjects match the exact deployed digest, not just tags.
- [ ] Signed attestation subjects and provenance predicates verified.
- [ ] CI signers cannot grant unchecked production approvals themselves.
- [ ] Promotion bots copy only approved images, never arbitrarily from quarantine.
- [ ] Release records capture namespace, repo, digest, scan, signer, approval, expiry.
- [ ] Approved digests support revocation/hotfix/rollback and retention.
- [ ] Rollbacks never reference `previous`/`stable` mutable tags.
- [ ] Response plans exist for running Pods when new CVEs hit older digests.

### 39.3. Kubernetes Admission and Coverage

- [ ] Every Pod CREATE undergoes exact image registry/repo/digest checks.
- [ ] `spec.containers[*].image` inspected, including app-style sidecars.
- [ ] `spec.initContainers[*].image` inspected, including native sidecars.
- [ ] `spec.ephemeralContainers[*].image` inspected on UPDATE subresource.
- [ ] Mutating-injected sidecars verified post-mutation.
- [ ] CI lints Deployment/StatefulSet/DaemonSet/Job/CronJob Pod templates.
- [ ] Kubernetes controllers creating Pods do not bypass normal admission.
- [ ] `ValidatingAdmissionPolicy` has Binding, namespace selector, and `Deny`.
- [ ] CEL syntax allowlists are not mistaken for cryptographic verifiers.
- [ ] Kyverno/Gatekeeper/custom webhook policy schemas version-pinned and tested.
- [ ] `pods/ephemeralcontainers` subresource matching rules verified.
- [ ] PSA Restricted/Baseline supplements rather than replaces image trust checks.
- [ ] Namespace labels used in bindings cannot be modified by tenants.
- [ ] RBAC blocks apps/CI bots from disabling image policies/webhooks/trust roots.
- [ ] `Warn`/`Audit` never treated as production admission blocks.
- [ ] `failurePolicy`, webhook HA, timeouts, and signature cache TTLs defined.
- [ ] Caches track policy version, expiry, and revocation.
- [ ] Unverifiable new production digests → denied or approved exception.
- [ ] Policy engine/system images have bootstrap/HA/rollback plans.
- [ ] Admission successes logged with policy version, Pod UID, and digest.

### 39.4. Node/CRI/Pull/Runtime

- [ ] Registry pull credentials scoped/rotated and kept out of logs.
- [ ] `imagePullPolicy` Always/IfNotPresent/Never understood accurately.
- [ ] `AlwaysPullImages` evaluated for multi-tenant private image caching.
- [ ] `ImagePullBackOff` distinguished from admission denials.
- [ ] Actual runtime `imageID`/CRI fields mapped to OCI index/child/config.
- [ ] Node runtime mirrors/aliases/credential providers inventoried.
- [ ] Runtime scans check platform and approved release digest.
- [ ] Running Pods re-evaluated upon approval/signer/CVE revocation.
- [ ] New unauthorized digests never marked compliant.
- [ ] Registry GC/replication/outages have DR plans and retention.
- [ ] Workloads are not auto-killed merely due to `imageID` string format differences.
- [ ] Node privileged access/runtime sockets protected against bypassing API gates.

### 39.5. Tests, Audit, Exceptions, and Response

- [ ] Every rule has ALLOW and DENY unit tests specifying source/environment.
- [ ] Tested host spoofs, wrong repos, tag-only, truncated/unapproved digests.
- [ ] Tested signer mismatches, bad attestations, expired/revoked releases.
- [ ] Tested multi-arch missing platform scans and index/child subject mismatches.
- [ ] Tested out-of-allowlist init/native/injected sidecar images.
- [ ] Tested ephemeral debug UPDATE `pods/ephemeralcontainers`.
- [ ] Tested missing namespace bindings/selector bypasses and fail-open behavior.
- [ ] Tested registry/attestation service timeouts and expired caches.
- [ ] `--dry-run=client` never accepted as server admission proof.
- [ ] Live labs run strictly in authorized sandboxes without mutating prod registries/tags.
- [ ] Audits log UTC, actor, policy hash, release digest, and Pod UID.
- [ ] Tokens, private keys, registry passwords, and Secret data excluded from logs.
- [ ] Exceptions specify exact repo/digest/namespace/workload/TTL/approvers.
- [ ] Exceptions auto-revoke with compensating controls and residual risk documented.
- [ ] Enforce rolled out via staged canaries measuring denials and webhook latency.
- [ ] Runbooks ready for unauthorized images/registry compromise/signer revocation.
- [ ] Negative tests still DENY after policy upgrades/hotfixes.
- [ ] Runtime observations reconciled against approved releases before concluding.

## 40. Misconceptions About Images, Registries, Digests, and Admission

| False Claim | Reality to Remember |
|---|---|
| "Tag `v1.0.0` makes an image immutable." | Tags can be moved if registry/permissions permit. |
| "`latest` automatically runs the most recently scanned build." | It is a mutable tag, not an approval. |
| "`imagePullPolicy: Always` makes tags immutable." | `Always` forces pull/resolution at runtime; the tag can still move. |
| "`IfNotPresent` guarantees nodes always run the exact image." | With tag references, caches can differ across nodes. |
| "`Never` secures images by avoiding the internet." | Can run unverified stale cached images without trust checks. |
| "Images with `@sha256` have no CVEs." | Digests identify content only, not security posture. |
| "Valid digest format means allowed to run." | Requires exact approval, signer, provenance, and scan. |
| "Two images sharing a tag run identical bytes." | Tag resolution can shift across nodes/timestamps. |
| "Image config digest and OCI index digest are identical." | They belong to two different hashing layers. |
| "A signed index means all platforms were scanned equally." | Per-platform SBOMs/CVEs differ; verify coverage. |
| "Signing the amd64 child signs the multi-arch index." | Subject digests differ; verify the right subject. |
| "OCI layer digests replace manifest digests in PodSpec." | Pod image refs use manifest/index digests, not raw layer hashes. |
| "With both tag+digest, Kubernetes pulls by tag." | Kubernetes pulls by digest. |
| "Domain string prefix checks suffice for registries." | Spoofed hosts sharing prefixes bypass them; parse exact hosts. |
| "`registry.corp.example.evil.invalid` is our corporate registry." | That is a separate hostname. |
| "Repository `apps/payments-debug` equals `apps/payments`." | Two distinct paths; avoid unbounded prefix matching. |
| "`nginx` without a host pulls from our approved internal mirror." | Default shorthand points to Docker Hub; mirrors do not approve sources. |
| "Internal registries make every repo trustworthy." | Dev/quarantine repos may hold untrusted artifacts. |
| "An internal mirror makes public images approved." | Provenance/subject/digest/approval still must be verified. |
| "Registry TLS proves the release team signed the image." | TLS protects transport/server identity, not artifact signatures. |
| "Registry `imagePullSecret` equals policy approval." | It authenticates pulls rather than authorizing content. |
| "Lacking `get secrets` prevents using cached private images." | Multi-tenant caches carry risk; evaluate `AlwaysPullImages`/CRI. |
| "`AlwaysPullImages` verifies Cosign." | No; it enforces pull policy. |
| "A signed image is permitted in every namespace." | Signers/repos/environments/approvals vary. |
| "Any organizational signer email suffices." | Require exact identity/issuer/release workflow trust. |
| "If signatures aren't found, skip the tlog check." | Never weaken cryptographic constraints casually. |
| "Signature PASS proves it built from protected `main`." | Provenance predicates/sources/builders must be checked. |
| "An attestation with a roughly matching digest suffices." | Subject must match the exact artifact. |
| "An existing SBOM means the security gate PASSED." | Requires source, subject, scan, and CVE/license/VEX policy. |
| "VEX `not_affected` applies forever." | Requires justification, trusted signer, and expiry/re-evaluation. |
| "Approved digests can never be revoked." | Approvals have lifecycles tied to CVEs and trust-root integrity. |
| "Deleting a tag erases all image traces." | Manifests/layers/registry logs/retention have separate lifecycles. |
| "Copying an image between registries always preserves digests." | Re-encoding manifests/indexes can alter digests. |
| "Copying manifests automatically copies signatures/SBOMs." | OCI referrers/legacy attachments may be omitted. |
| "CI scans `stable` and deploys `stable`—that's enough." | TOCTOU: resolution can shift; pin exact digests. |
| "Linting source Helm charts in CI suffices." | Rendered/mutated/live Pod images can differ. |
| "Admission only needs to check `spec.containers`." | Must cover init/native sidecars and ephemeral containers. |
| "Injected sidecars are safe because platform runs the webhook." | Still verify images, webhook permissions, and provenance. |
| "Ephemeral debug skips image policy since it's temporary." | Debug containers still access Pod credentials/networking. |
| "`get pods` grants permission to attach debug containers." | Requires `pods/ephemeralcontainers` RBAC. |
| "Checking Pod CREATE covers ephemeral UPDATE." | Subresource updates need dedicated matching/verification. |
| "A CEL regex matching `sha256` verifies signatures." | CEL string validation cannot verify signers. |
| "`ValidatingAdmissionPolicy` needs no Binding." | A Binding is required for enforcement. |
| "`Warn`/`Audit` means bad images are blocked." | Only `Deny`/enforce blocks per policy. |
| "PSA Restricted verifies registry hostnames/signatures." | PSA checks Pod security fields, not source trust. |
| "`Ready=true` proves the Pod runs an approved digest." | Readiness measures app health, not artifact trust. |
| "Deployment rollout success means signers verified." | Only if image policies and evidence are integrated. |
| "`ImagePullBackOff` always means admission denied it." | It is a post-admission kubelet/runtime pull failure. |
| "Admission ALLOW guarantees the image pulls cleanly." | Registry/credential/GC errors can still break pulls. |
| "Having `spec.image@sha256` forces `imageID` string equality." | CRI may report config/child/index identities per implementation. |
| "A differing `imageID` string definitely proves an attack." | Map OCI/CRI/platforms before concluding. |
| "Revoking a digest in admission kills old Pods." | No; runtime inventory/remediation is needed. |
| "Signature verification caches need no invalidation." | Revocations/policy versions/TTLs can make caches stale. |
| "During webhook outages, set `failurePolicy: Ignore` globally." | Risky fail-open; build HA and narrow exceptions. |
| "An exception without expiry is fine for hotfixes." | TTL/owner/approval/auto-revoke are mandatory under governance. |
| "One CI bot signing, approving, deploying, and editing policy is convenient and safe." | Self-approval inflates blast radius; enforce separation of duties. |
| "Blocking direct internet egress ensures images are trusted." | Node caches, mirrors, and host runtime paths remain. |
| "Banning the `latest` tag is enough." | Other tags are equally mutable. |
| "A namespace outside policy bindings is safe." | That can be a coverage gap; maintain baselines. |
| "A committed policy manifest means enforcement is live." | Check bindings, live status, actions, namespace selectors, and tests. |
| "If the registry returns 503, let unverified hotfixes run." | Production demands fail-closed/approved break-glass with evidence. |
| "If the main app is signed, init/native/debug need no signatures." | Every executable image is part of the trust chain. |
| "Image security replaces seccomp/RBAC/NetworkPolicy." | Supply-chain and runtime controls complement each other. |

## 41. Review Questions and Reference Answers

### 41.1. Image References, Registries, and Digests

1. **How do registry, repository, and tag differ?** Registry is the server/host; repository is the artifact path; tag is a mutable alias.
2. **What is a digest for?** Immutable identification of hashed manifest/index bytes.
3. **Does a digest prove an image has no CVEs?** No; scanning and risk policies are required.
4. **Can tag `stable` be moved?** Yes, if registry/permissions permit.
5. **Where does `nginx` pull from by default in Kubernetes?** Typically resolves through the default Docker Hub registry/`library` by convention.
6. **If a reference has both tag and digest, which does Kubernetes pull?** The digest.
7. **Does `imagePullPolicy: Always` make tags immutable?** No.
8. **Does `IfNotPresent` solve tag races?** No; caches differ across nodes and time.
9. **Is `Never` a security gate?** No, it merely restricts pulls to local node images.
10. **What does the `AlwaysPullImages` admission plugin do?** Forces pull policy `Always`, aiding credential checks in cached private-image multi-tenancy.
11. **What flaw affects `startsWith` registry allowlists?** Host spoofing/imprecise suffix matching.
12. **Is `registry.corp.example.evil.invalid` a corporate registry?** No.
13. **Why match repositories by path segment?** To avoid `payments-extra` matching `payments`.
14. **Is a 4-character SHA-256 digest valid?** No; standard sha256 digests use full 64 hex characters.
15. **Can a syntactically valid `@sha256` that is unapproved deploy to prod?** No.
16. **How do an OCI index and child manifest differ?** Index lists platform manifests; child manifests list config/layer descriptors.
17. **Does signing an amd64 child verify a multi-arch index?** No, subject digests differ.
18. **Does passing an amd64 scan mean arm64 passes?** No.
19. **Does copying an image across registries always keep the digest?** Not if manifest/index bytes change.
20. **Does an internal mirror prove the upstream source is approved?** No.

### 41.2. Signatures, Provenance, and Release Approvals

21. **What does key-based Cosign verification need?** Trusted public key/KMS root and exact image subject digest.
22. **What must keyless verification bind?** Trusted OIDC issuer and certificate identity, plus subject/chain.
23. **Does a passing signature mean an image is allowed in every namespace?** No.
24. **What must Sigstore provenance attestations verify?** Subject digest, trusted builder/CI identity, and source commit/workflow/materials.
25. **Is an SBOM a CVE scan?** No; an SBOM inventories components while scanners assess vulnerabilities.
26. **Does VEX `not_affected` clear all alerts unconditionally?** No; requires validity/justification/scope.
27. **How does a new CVE on an old digest affect policy?** Re-evaluate/revoke/mitigate and address running workloads.
28. **Why separate signers from release approvers?** Prevents self-authorization and limits credential compromise blast radius.
29. **Which fields belong in a signed release catalog?** Namespace/repo/digest/signature/provenance/scan/approver/timestamps/expiry.
30. **Should rollbacks use tag `previous` or exact digests?** Exact approved, non-revoked digests.
31. **Which language does `ValidatingAdmissionPolicy` use?** CEL for rules over API request data.
32. **Does a CEL host/digest regex verify Cosign signatures?** No.
33. **Does a `ValidatingAdmissionPolicy` without a Binding take effect?** No.
34. **How does `Deny` differ from `Warn/Audit`?** `Deny` rejects; `Warn/Audit` do not block requests.
35. **What does Kyverno `verifyImages` typically verify?** Image signatures/attestations and digest requirements per config/version.
36. **What does a policy checking only `spec.containers` miss?** Init/native sidecars and ephemeral containers.
37. **Which API adds ephemeral containers?** `pods/ephemeralcontainers` subresource UPDATE.
38. **If the main Pod passed earlier, are ephemeral images automatically approved?** No; debug additions must be verified.
39. **Must mutating-webhook-injected sidecars be checked post-mutation?** Yes.
40. **Does PSA Restricted verify registries/signers?** No, those belong to separate policies.
41. **Is CI template linting enough to stop Operator-created Pods?** No; Pod admission is needed.
42. **Who can turn a namespace selector into a bypass?** Anyone permitted to edit security-sensitive Namespace labels.
43. **Is `ImagePullBackOff` definitely an image policy admission denial?** No, it is usually a pull/runtime error.
44. **Does admission ALLOW guarantee nodes can pull?** No; registry/TLS/auth/GC errors can still occur.
45. **Does runtime `imageID` always match the OCI index digest string?** No; CRI uses varying identity formats.
46. **Does revoking an approval automatically kill running Pods?** No; runtime monitoring/remediation is required.
47. **Missing signatures after registry copy point to checking what?** OCI referrers/signature attachments/copy tool semantics.
48. **Should production new images fail open on verifier outages?** Not by default; use fail-closed/approved exceptions and HA.
49. **What risk does a signature cache TTL pose?** Stale verification after revocation/policy changes.
50. **What constraints must break-glass carry?** Exact repo/digest, workload/namespace, approvals, TTL, compensating controls/audit.
51. **Do registry pull credentials equal release approval?** No, they only authenticate pulls.
52. **Can an image scanned before promotion change digest upon copying?** Yes; re-verify destination digests.
53. **Does a runtime mirror with an internal hostname prove artifacts are trusted?** No.
54. **Does `:stable@sha256:A` comply with digest-pinning policies?** Runtime pulls `A`; linters may still forbid including tags to avoid confusion.
55. **Should both signer and source commit be checked together?** Yes, per provenance policy.
56. **Can `patch namespaces` impact image policy?** Yes, when Namespace labels act as selectors.
57. **What can a webhook matching only Pod CREATE miss?** Ephemeral UPDATEs and certain runtime/subresource changes.
58. **What must be proved when rolling back an image?** Previous digest remains approved, unrevoked, compatible, and matches runtime.
59. **What evidence proves the right image is deployed?** Signed release record, PodSpec digest, admission decision, runtime `imageID`/platform, timestamps.
60. **What is the overarching principle of this lesson?** Deploy only exact approved digests from proper sources/repos, verify trust in CI and admission, and prove runtime runs that exact artifact.

## 42. References, Synthesis Diagram, and Conclusion

### 42.1. Kubernetes and Policy Admission

Consult these sources to verify behavior for your **exact Kubernetes version, policy engine, and container runtime**. Manifests containing `<PLACEHOLDER>` are educational and never for direct production use.

- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — tag/digest syntax, `imagePullPolicy`, caches, pull failures, and recommendations.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — `AlwaysPullImages`, `ImagePolicyWebhook`, ordering, and admission behavior.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL rules, Bindings, `Deny/Warn/Audit`, and `failurePolicy`.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — webhook match rules, mutating/validating, subresources, failure modes, and side effects.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — scopes and rights to modify policies/Pods/subresources.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — `pods/ephemeralcontainers`, images, and debug paths.
- [Kubernetes — Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/) — native sidecars inside `initContainers`.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — complementary PSS policies, not a substitute for image trust.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Pod identities/TokenRequest context.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — protecting registry and workload credentials.
- [Kubernetes — Kubernetes Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit events, subresources, and policy evidence.

### 42.2. OCI Images, Registries, and Artifacts

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifests, image indexes, descriptors, digests, and layers.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry APIs, manifests, auth, and reference semantics.
- [OCI Artifacts/Referrers](https://github.com/opencontainers/distribution-spec/blob/main/spec.md) — managing artifacts attached to image subjects on supporting registries.
- [Docker — Pull by digest](https://docs.docker.com/reference/cli/docker/image/pull/) — image tags/digests and pull semantics.
- [Docker — Content trust overview](https://docs.docker.com/engine/security/trust/) — distinguishing historical signing/trust mechanisms; check current status before adopting.
- [ORAS Project](https://oras.land/docs/) — OCI artifacts and versioned registry operations.
- [Google go-containerregistry](https://github.com/google/go-containerregistry) — `crane` tooling/image reference parsing; use only verified releases.

### 42.3. Signatures, Provenance, and Supply Chain

- [Sigstore — Cosign Verification](https://docs.sigstore.dev/cosign/verifying/verify/) — keys, keyless cert identity/issuer, claims, verification outputs, and attestations.
- [Sigstore — Cosign](https://docs.sigstore.dev/cosign/overview/) — signing/verifying OCI images.
- [Sigstore — Fulcio](https://docs.sigstore.dev/certificate_authority/overview/) — identity-based certificates/trust.
- [Sigstore — Rekor](https://docs.sigstore.dev/logging/overview/) — transparency logging.
- [SLSA Specification](https://slsa.dev/spec/) — build provenance and supply-chain levels.
- [CISA — SBOM](https://www.cisa.gov/sbom) — SBOM inventory and guidance.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — container security from image to runtime.

### 42.4. Policy Engines and Examples

- [Kyverno — Restrict Image Registries](https://kyverno.io/policies/best-practices/restrict-image-registries/restrict-image-registries/) — official sample registry policy; customize for your environment.
- [Kyverno — Allowed Image Repositories](https://kyverno.io/policies/other/allowed-image-repos/allowed-image-repos/) — restricting repositories across container types.
- [Kyverno — Image Verification](https://kyverno.io/docs/policy-types/cluster-policy/verify-images/) — signatures, attestations, digest mutation/verification per policy version.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/) — constraint templates, admission checks, and governance.
- [Open Policy Agent](https://www.openpolicyagent.org/docs/) — policy language/testing against input data.
- [Kubernetes — Dry Run](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run) — server-side dry-run semantics; not a substitute for full admission/reliability testing.

**How to use docs:** Record Kubernetes minor version, registry/server products, CRI/CNI, and Kyverno/Gatekeeper/Cosign versions. An example from another version may lack schema fields, miss subresources, or cache differently. Production rules must be tested in CI and a sandbox matching your control-plane stack.

### 42.5. Final Decision Map

```mermaid
flowchart TD
    REF["Requested image reference"] --> PARSE["Parse canonical registry, repository, tag/digest"]
    PARSE --> REG{"Host and repo allowed for namespace?"}
    REG -->|"No"| DENY["DENY with specific reason"]
    REG -->|"Yes"| HASH{"Exact sha256 digest present?"}
    HASH -->|"No"| DENY
    HASH -->|"Yes"| CAT{"Digest approved and not revoked/expired?"}
    CAT -->|"No"| DENY
    CAT -->|"Yes"| SIG{"Trusted signer, subject, provenance verified?"}
    SIG -->|"No or unknown"| DENY
    SIG -->|"Yes"| SCAN{"SBOM/CVE/platform scan + release gate pass?"}
    SCAN -->|"No"| DENY
    SCAN -->|"Yes"| COVER{"All init/app/sidecar/ephemeral images pass?"}
    COVER -->|"No"| DENY
    COVER -->|"Yes"| ADMIT["ALLOW Pod/ephemeral update"]
    ADMIT --> RUN["CRI pull approved digest"]
    RUN --> OBS["Verify imageID/platform and monitor drift"]
    OBS --> Q{"Still approved after revocation changes?"}
    Q -->|"No"| IR["Contain/patch/redeploy by approved IR"]
    Q -->|"Yes"| MON["Continuous inventory and periodic re-evaluation"]
```

This diagram represents a **logical decision flow**; Kubernetes does not ship one built-in controller performing every step out of the box. Every predicate must be implemented with trusted tools and backed by enforcement tests.

### 42.6. Six Principles to Remember

**One — An allowed registry does not prove an allowed image.** Registry hosts are distribution endpoints that can house multiple repositories and unreviewed artifacts. Check exact hostnames/repositories, guard push/retag rights, and avoid bypass-prone prefix checks.

**Two — A digest is artifact identity, not a security certificate.** A SHA-256 identifies manifest/index bytes; you still need signed identity/provenance, CVE/SBOM gates, environment approvals, and lifecycle revocation. For multi-arch, verify both the index and per-platform coverage.

**Three — Every decision must bind to the exact same digest.** Source commits, build outputs, scans, signatures, attestations, promotions, deployment manifests, and runtime inventories must trace back to the immutable digest; never scan tag A and deploy a tag moved to B.

**Four — Kubernetes admission must cover every image-introduction path.** Never stop at linting Git manifests or `spec.containers`. Inspect init/native/app/injected sidecars, ephemeral containers via `pods/ephemeralcontainers` UPDATE, and Binding/namespace selector scopes. CEL format checks differ from cryptographic verification.

**Five — Design fail-closed operations intentionally rather than flipping switches blindly.** Safeguard HA, verifier caches, registry retention, CRI pulls, and system bootstrap; emergency exceptions apply strictly to exact repo/digest/workloads with second approvals, TTLs, compensating controls, and auditing.

**Six — Admission ALLOW is not the finish line.** Kubelet pulls can fail; runtime `imageID`s carry different semantics from OCI indexes; newly disclosed CVEs or signer compromises can revoke running artifacts. Maintain runtime evidence, alerts, digest rollbacks, and incident response.

### 42.7. Conclusion

**A policy for checking allowed images, registries, and digests is a continuous decision chain from source code to running container—not a single regex or hostname list.** A trustworthy rollout must prove that **every executable image** (regular init, native sidecar, app container, ephemeral debug) comes from an appropriately owned repository, pins an immutable digest, is signed/verified by a trusted identity, and is scanned, evaluated, and approved for the target environment.

In **DEVSECOPS_CONTAINER_SECURITY**, controls should link together: **source/build provenance → immutable OCI digest → registry/repository rights → SBOM/CVE/attestations → signed release approval → deny-by-default Kubernetes admission → kubelet/CRI pulling the exact artifact → runtime `imageID` verification → continuous revocation/drift monitoring and incident response**.

**Closing Question:** *"Which exact image build is this Pod running right now, why is it permitted in this namespace, who approved it, and what evidence from CI, registry, admission, and runtime proves it?"*
