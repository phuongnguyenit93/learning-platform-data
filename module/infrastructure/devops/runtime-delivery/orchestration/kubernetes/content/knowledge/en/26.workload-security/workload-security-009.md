# Protecting Images via Trusted Sources, Digests, and Verification Workflows

> **Chapter: Workload Security.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, focused on mastering Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing deploying, updating, monitoring, and troubleshooting workloads on a cluster according to **desired state** and **safe operational** principles. Here, "protecting images" is not merely swapping `:latest` for a version number—it ensures Kubernetes runs **only approved image content** fetched from appropriate sources with verified build/check evidence and safe investigation, revocation, and update capabilities.

## Learning Objectives

After this lesson, you will be able to:

1. Identify trust boundaries across **source code → build → registry → deployment → kubelet/container runtime → Pod**.
2. Explain differences among **registry/repository**, **tag**, **SHA-256 digest**, **OCI image manifest**, and **multi-platform image index/manifest list**.
3. Distinguish **content-addressable immutability via digest** from **provenance attestation, signatures, and vulnerability assessment**; avoid mistaking a hash for proof an image is safe.
4. Write digest-pinned image references correctly (`registry.example.test/team/app@sha256:<64-hex-chars>`), and understand why pinning tags or setting `imagePullPolicy: Always` is not equivalent to digest pinning.
5. Design workflows for selecting trusted sources, controlled builds, SBOM/vulnerability checks, signature verification, and provenance/attestation before deployment.
6. Understand **key-based vs. keyless signing**, identity/issuer verification, transparency logs, digest-bound attestations, trust policies, and when to reject deployments.
7. Use Kubernetes `imagePullSecrets`/`ServiceAccount`s or credential providers under least privilege; separate **image pull** authentication from `ServiceAccount` tokens for **Kubernetes API calls**.
8. Recognize admission control options such as `ValidatingAdmissionPolicy`, Gatekeeper, Kyverno, and image-verification webhooks; explain each approach's limits.
9. Practice **controlled verification** via CLIs to inspect registry metadata, verify digests/signatures/SBOMs, deploy digest-pinned Pod manifests, and inspect runtime images on nodes.
10. Diagnose `ErrImagePull`, `ImagePullBackOff`, `InvalidImageName`, admission denials, architecture mismatches, TLS/registry credential errors, and tag/digest drift.
11. Design rollbacks/canaries, credential rotation, and auditable deployment evidence **without** leaking tokens, private keys, `.dockerconfigjson`, or app data.

## 1. The Problem: Identical YAML Can Run Different Images

Suppose a Deployment declares:

```yaml
containers:
  - name: web
    image: registry.example.test/platform/web:1.4.2
```

`1.4.2` looks like a fixed release version, yet at the registry level a **tag is merely a mutable pointer to a manifest**, unless the registry enforces tag immutability and strict governance. If someone with push access overwrites the tag, two Pods spawned at different times can run different code even though the manifest and Helm values **never changed**.

Another pattern: deployers use `:latest` with `imagePullPolicy: Always`, believing "always pulling the newest build" is safe. In reality this undermines reproducibility, depends on whoever controls the tag, risks pulling unreviewed builds, and verifies neither signatures nor provenance.

**Goal of image protection:** Answer three independent questions:

1. **Which exact content?** Which digest identifies the exact image manifest and layers?
2. **Who/what built and attested it?** Which pipeline, source/revision, and signing identity/issuer/key does policy allow?
3. **Should it run here, right now?** Do scan results/policy exceptions, target environment (`dev`/`prod`), dependency risk, admission/registry authorization, and owner approvals permit it?

```mermaid
flowchart LR
    SRC["Source repository<br/>commit/review"] --> BUILD["Isolated build runner<br/>dependencies, base image"]
    BUILD --> SCAN["Scan + SBOM + provenance"]
    SCAN --> SIGN["Sign/attest digest<br/>trusted identity"]
    SIGN --> REG["Controlled registry"]
    REG --> VERIFY["Policy gate<br/>registry/digest/signature"]
    VERIFY --> DEP["GitOps/Deployment<br/>image@sha256:..."]
    DEP --> ADMIT["Admission check"]
    ADMIT --> KUBE["Kubelet pull + runtime"]
    KUBE --> POD["Pod runs image"]
    AUDIT["Evidence + monitor + revoke"] -.-> BUILD
    AUDIT -.-> VERIFY
    AUDIT -.-> ADMIT
```

**No single layer replaces all others.** Digests lock down content bytes without proving who built them; signatures validate under trust rules, yet a trusted signer can sign a vulnerable image; registry allowlists do not prove artifacts weren't poisoned upstream in a build pipeline.

## 2. What Is a Trusted Image Source?

An image comes from a "trusted source" only when the organization defines **policies and verifiable evidence** across the entire supply chain—not just a domain name resembling the company name.

### 2.1 Entities to Distinguish

| Concept | Illustrative Example | Role |
| --- | --- | --- |
| **Registry** | `registry.example.test` | Service storing/serving manifests, blobs, tags, and related artifacts with TLS, authentication, authorization, and retention. |
| **Repository** | `platform/web` | Image namespace inside a registry, typically governed by its own ACLs. |
| **Tag** | `:1.4.2` or `:stable` | Human-friendly alias pointing to a specific digest at a given moment. |
| **Digest** | `sha256:...` | Cryptographic hash of **the referenced manifest or index bytes** using the declared algorithm. |
| **OCI manifest** | Single image/platform manifest | References config and layer descriptors/digests. |
| **OCI index / Docker manifest list** | Multi-arch `amd64`/`arm64` image | Groups multiple per-architecture/OS/platform manifests; the index digest differs from each child manifest digest. |
| **Attached artifacts** | Signatures, SBOMs, provenance, attestations | Evidence bound to an artifact/digest; must be verified against policy, not merely present in the registry. |
| **Runtime image** | Actual image loaded by the node runtime | Inspect runtime `imageID` and platform rather than trusting the tag string in `PodSpec`. |

### 2.2 Criteria for a Trusted Source

A practical baseline:

- **Approved registry**, exact domain, trusted TLS certificate/CA, with no spoofed endpoints or skipped TLS verification.
- **Governed repository** with named owners, tight push/delete/tag rights, publish auditing, and retention rules.
- **Controlled build pipeline** (isolated runners, source repo, protected branches/tags, reviews/approvals, dependencies, and secrets).
- **Intentionally selected base images**, regularly patched and digest-pinned—never grabbing arbitrary public images straight into production.
- **Digests resolved and recorded** at release time rather than relying on wherever a tag points later.
- **Signatures/attestations verified against the proper trust root/policy**, including signing identity and trusted OIDC issuer or public key.
- **SBOMs and vulnerability scans** bound to the specific artifact, governed by approved thresholds/exceptions rather than merely "a scan file exists."
- **Admission/GitOps policies** blocking non-compliant images in protected environments.
- **Runtime monitoring and incident response** able to pinpoint which namespaces/nodes run which digests when a new CVE or compromise emerges.

**Domain allowlists are only a first filter**, not proof of supply-chain integrity. Even an internal private registry can host malicious images if push credentials, build runners, base images, or dependencies are compromised.

### 2.3 Choosing Public, Private, or Mirrored Registries

| Option | Benefits | Risks / Verification Needed |
| --- | --- | --- |
| Approved public registry | Easy access to upstream images/updates. | Namespace squatting, mutable tags, rate limits, uncertain publisher provenance, missing signatures/SBOMs. |
| Organization private registry | Stronger ACLs, auditing, retention, mirroring/proxying, release control. | Overly broad push access, shared creds, registry downtime, replication lag. |
| Registry proxy/cache/mirror | Lower external dependency, faster pulls, artifact curation. | Mirroring can change repository paths or signature lookups; verify digest and registry identity match policy. |
| Air-gapped registry | Tight egress control, gated artifact imports into isolated zones. | Needs synced import + attest/scan + CVE DB refresh workflows; "scan once forever" does not work. |

When copying images across registries, **never assume signatures follow automatically to the new location**. OCI referrers support, artifact copying, digest preservation, and identity policies vary by tool. Always re-verify artifacts and signatures post-mirror/migration.

## 3. Tags, Digests, and Reproducibility

### 3.1 Tags Name Things; Digests Identify Content

Two reference styles:

```yaml
# Tag reference — readable, yet tag target can change.
image: registry.example.test/platform/web:1.4.2

# Digest reference — placeholder, not usable as-is.
image: registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST
```

With a real digest, Kubernetes and container runtimes request the manifest/index matching that exact hash. Neither the registry nor an intermediary **can swap manifest bytes while preserving a valid SHA-256 digest** without standard content verification catching it.

**Key limits:**

- Digests protect **integrity of hashed bytes**, not origin or safety.
- Malicious images also have valid immutable digests. "Pinned digest" does not mean "trusted image."
- Registries can **delete or stop serving** a digest; digest pinning does not guarantee availability.
- A digest may identify a **multi-arch index** rather than an `amd64`/`arm64` platform manifest directly.
- Updating an image requires **updating the digest in desired state**—great for reviews, yet requires disciplined refresh workflows.
- Mirroring can re-serialize manifests or change media types; verify the resulting digest post-copy rather than assuming all copy tools preserve bytes identically.

### 3.2 Combining Tag and Digest in One Reference

OCI/Docker-style syntax allows:

```text
registry.example.test/platform/web:1.4.2@sha256:<64-hex>
```

When both tag and digest appear, **the digest governs what content gets pulled** per supported reference semantics, while the tag serves human readability. To avoid confusion during reviews and policy parsing, many teams write **only `@sha256:...`** in production manifests.

Never invent broken syntax like `image:tag:sha256:...`; distinguish `:` before tags from `@sha256:` before digests.

### 3.3 Manifest/Index Digests vs. Layer Digests

A container image is not a single blob. OCI structures typically look like:

```mermaid
flowchart TD
    REF["registry/team/web@sha256:INDEX_DIGEST"] --> IDX["OCI image index<br/>index digest"]
    IDX --> AMD["linux/amd64 image manifest<br/>platform digest"]
    IDX --> ARM["linux/arm64 image manifest<br/>platform digest"]
    AMD --> CFG1["Config descriptor"]
    AMD --> LA1["Layer descriptors"]
    ARM --> CFG2["Config descriptor"]
    ARM --> LA2["Layer descriptors"]
```

**Implications in multi-architecture clusters:**

- A **multi-platform index digest** works across `amd64` and `arm64` nodes; each runtime resolves its matching child manifest when supported.
- Two nodes can pull **two different child manifests** belonging to the same pinned index—that is not necessarily image drift.
- Runtime-reported `containerStatuses[].imageID` often reflects the platform-specific manifest digest rather than the index digest in `spec.containers[].image`.
- If a node lacks a matching OS/architecture inside the index, Pod pulls/runs fail; digest pinning cannot fabricate missing architectures.
- Signing/policy tools may validate either the **index digest** or **platform manifest digest** depending on release design; policies must specify which subject is trusted.

**Never compare `imageID` against `PodSpec` digest blindly while ignoring multi-arch indexes**; inspect the OCI index, child manifests, and node platform before claiming drift.

### 3.4 `imagePullPolicy` Is Not a Verification Mechanism

| Policy | Primary Behavior | What It Does Not Provide |
| --- | --- | --- |
| `IfNotPresent` | Uses cached node image if present, otherwise pulls. | Signatures, CVE scans, or tag immutability. |
| `Always` | Queries registry whenever starting a container (may still reuse cached layers by digest). | Signatures/provenance or protection against mutable tags. |
| `Never` | Never pulls from registry; runs only pre-cached node images. | Proof that cached images came from trusted builds/publishes. |

**Note on defaulting:** Upon Pod creation, `imagePullPolicy` typically defaults based on the image field (`:latest` or tagless defaults to `Always`; explicit non-latest tags or digests default to `IfNotPresent`). Later edits to `image` in a Pod template **do not automatically reset a previously persisted `imagePullPolicy` default**; set it explicitly and verify the resulting `PodSpec`.

**Common pitfall:** `Always` means neither "re-download every byte every time" nor "always safe." If a mutable tag shifts, nodes happily pull unreviewed manifests. Reproducible releases require digest pinning and policy gates.

### 3.5 Immutable Tags Do Not Replace Digests and Signatures

Registries can enable **immutable tags** to stop overwrites of versioned tags. This helps, yet you still must:

- Audit override privileges/policies and admin bypass paths.
- Record which digest the tag pointed to at **deployment time**.
- Pin digests in release records and manifests.
- Sign digests and attest provenance where required.
- Set retention rules so rollback digests aren't garbage-collected prematurely.

Immutable tags are a **registry operational rule**; digests provide **content identity**; signatures/attestations provide **signer and process proof**. All three reinforce one another.

## 4. Container Image Threat Model

| Threat | Example | Mitigation Layers |
| --- | --- | --- |
| Tag overwrite | `web:stable` repointed to an unreviewed manifest. | Digest pinning, immutable tags, protected releases. |
| Typosquatting / untrusted source | Pulling a lookalike image name from public hub. | Registry/repo allowlists, provenance and signature verification. |
| Compromised CI build | Runner injects malicious binaries before signing/pushing. | Isolated runners, build provenance, protected workflows, key management, monitoring. |
| Poisoned dependency / base image | App inherits compromised base layer or library. | Digest-pinned base images, dependency rules, SBOMs, scans, reviews. |
| Registry account takeover | Attacker pushes, re-tags, or deletes artifacts. | MFA/least-privilege push, short-lived robot creds, auditing, immutable/restricted repos. |
| Private registry TLS spoofing | Client redirected to fake endpoint. | TLS/CA verification, DNS/network controls, never disable TLS checks. |
| Exposed registry credentials | Push/pull tokens leaked in CI, logs, or kubeconfigs. | Vault/credential providers, rotation, narrow scopes, never print secrets. |
| Aging artifact hits new CVE | Signed image inherits newly disclosed vulnerability. | Scheduled re-scans + patched rebuilds or timeboxed exceptions. |
| Signature from wrong principal | Image signed by an unrelated test repo pipeline. | Validate signer identity, OIDC issuer, key/trust root, repo/branch/workflow rules. |
| CI-only enforcement | User bypasses CI and applies directly via Kubernetes API. | Admission enforcement + audits + GitOps reconciliation. |
| Overlooked init/ephemeral containers | Main container pins digest while init container uses `:latest`. | Validate every image field across subresources and Pod templates. |
| Multi-architecture mismatch | Same index digest yields wrong/broken arch manifest. | Verify platform/index/signing rules and runtime `imageID`. |
| Missing rollback artifact | Registry retention deletes prior release digest. | Release retention rules and tested rollback/restore plans. |

**Never equate "untampered image" with "vulnerability-free or benign image."** A validly signed image can contain malicious code if the pipeline or signer was compromised. Signatures establish trust only within sound process and policy controls.

## 5. Multi-Gate Image Verification Workflow

Recommended end-to-end flow:

1. **Approve source:** protected repos, branches/tags, PR reviews, owners, licensing, and dependency rules.
2. **Controlled build:** isolated runners, digest-pinned base images/deps, short-lived credentials, constrained network egress where appropriate.
3. **Establish artifact identity:** push manifest/index and capture the **exact registry-returned digest**.
4. **Quality/security checks:** generate SBOM, scan OS/app dependencies, scan for secrets, run static checks, evaluate exceptions.
5. **Emit provenance/attestations:** bind build workflow, source commit, artifact digest, builder identity, materials, and timestamps in supported schemas.
6. **Sign artifact:** sign the exact digest using managed keys/identities—never sign a "tag name" assuming tags stay fixed.
7. **Independent verification:** verifier validates signature, identity, OIDC issuer, trust roots, transparency logs, and subject digest.
8. **Release approval:** record digest, scan status, approved risk exceptions, target env, and reviewers.
9. **Update desired state:** commit digest-pinned GitOps/Helm manifest via reviewed PR, deploying via canary or progressive rollout.
10. **Admission/runtime gate:** validate image format, registry policy, and signatures/attestations where supported; deny or warn per rollout stage.
11. **Observe and reconcile:** track pulled runtime images, Pod readiness, registry failures, and running digests cluster-wide.
12. **Revoke/replace:** when a digest loses trust, block new deployments, update manifests, rotate compromised keys/creds, and coordinate rollbacks/patches.

```mermaid
flowchart TD
    PR["Protected source + PR approval"] --> BUILD["Build immutable artifact"]
    BUILD --> PUBLISH["Push to registry, capture digest"]
    PUBLISH --> SBOM["SBOM + CVE scan + policy"]
    SBOM --> ATTEST["Provenance/attestation + signature"]
    ATTEST --> VERIFY{"Verify identity, issuer,<br/>subject digest, policy"}
    VERIFY -->|"Invalid"| STOP["Block promotion/deploy<br/>investigate and log evidence"]
    VERIFY -->|"Valid"| GIT["Commit image@sha256 to GitOps"]
    GIT --> ADMIT{"Admission / image policy"}
    ADMIT -->|"Deny"| STOP
    ADMIT -->|"Allow"| RUN["Pod pulls/runs + monitor"]
    RUN --> REFRESH["Rescan/patch/rotate/rollback"]
```

**Never assume this workflow comes out-of-the-box in any Kubernetes distro.** CI, scanners, signers, policy engines, and admission hooks must be configured per platform. Never enable cluster-wide admission denials before testing system workloads, init containers, and registry mirrors.

## 6. Signature Verification: Key-Based vs. Keyless

### 6.1 What Does a Signature Prove?

Artifact signatures generally prove:

- A specific key or identity signed a **concrete subject digest**.
- Signed content bytes have not altered relative to the verified digest.
- With keyless signing and proper trust roots, short-lived certificates bind an **identity/workflow** to the ephemeral signing key.
- Evidence remains re-verifiable against policies, trust roots, certificate lifetimes, transparency logs, and timestamps.

**Signatures do NOT prove:** code has no backdoors, SBOMs are complete, scanners were accurate, base images are clean, build runners weren't breached, or the image is production-ready.

### 6.2 Key-Based Signing

Organizations sign digests using private keys held in KMS/HSM/vaults while verifiers trust corresponding public keys:

```bash
# ILLUSTRATIVE CLI EXAMPLE: image must reference a real verified digest.
# --key must point to a platform-governed/approved public key.
cosign verify \
  --key /trusted/keys/release-signing.pub \
  "registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST"
```

**Never run commands with placeholders and call it verification.** Passing verification proves alignment with **the specified public key**, while trust policy still governs key custody, rotation, compromise handling, and authorized signers.

Keep private signing keys inside KMS/HSM/vaults or approved signing services—never inside repositories, image layers, Dockerfiles, or unprotected CI variables.

### 6.3 Keyless Signing and Identity/Issuer Checks

In Sigstore/cosign keyless workflows, verifiers must assert **both certificate identity and OIDC issuer** matching the release workflow:

```bash
# ILLUSTRATIVE EXAMPLE — replace with platform-defined trust values.
cosign verify \
  --certificate-identity="https://github.com/EXAMPLE_ORG/EXAMPLE_REPO/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com" \
  "registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST"
```

Specifying both issuer and identity prevents trusting "anyone with any OIDC account." Teams must also understand trust roots, Fulcio/Rekor or equivalent transparency logs, depending on cosign version and deployment setup.

**Tooling note:** Cosign flags and transparency bundle verification vary across tool versions and registry configurations. Check your exact CLI version docs and current supply-chain policy before wiring into CI.

### 6.4 Three Distinct Verification Levels

| Check | Example | Valid Conclusion |
| --- | --- | --- |
| **Digest match** | Registry serves manifest matching `sha256:...`. | Artifact matches exact expected bytes. |
| **Cryptographic signature verification** | `cosign verify` against public key or keyless identity. | Signed under checked trust settings; does not prove clean contents. |
| **Attestation/policy verification** | Provenance builder/repo/revision + SBOM/CVE rules. | Artifact carries policy-compliant build evidence and accepted risk posture. |

A passing signature command does not replace full policy evaluation: e.g., an image validly signed by an unapproved repository must still be denied by policy.

### 6.5 Provenance/Attestation: Answering "Who Built It?"

Provenance typically records:

- **subject:** attested artifact digest;
- **builder identity** and build workflow;
- **source repository/commit**;
- **materials/dependencies** consumed (per schema);
- **build invocation/environment** at declared assurance level;
- **timestamps** and CI job IDs;
- cryptographic signature/identity authenticating the attestation issuer.

Common formats include **in-toto attestations / SLSA provenance** alongside **SPDX / CycloneDX** SBOMs. Payload schemas vary across tools and versions: **never merely grep for a repo string and declare provenance verified**. Verifiers must validate signatures, subjects, and trust roots first before policy inspects attestation claims.

### 6.6 SBOMs and Vulnerability Scans

An SBOM (*Software Bill of Materials*) catalogs packages/dependencies and metadata to support:

- Finding packages affected by newly disclosed CVEs.
- Tracing which images contain vulnerable libraries/OS layers.
- License and dependency auditing.
- Scheduling rebuilds for aging base images.

Limitations:

1. SBOMs can be **incomplete** or inaccurate.
2. Scanners can miss vulnerabilities or emit false positives.
3. Raw CVE severity doesn't measure real runtime exploitability.
4. Vulnerability databases evolve daily—an image passing scans today can turn vulnerable next week.
5. Unverified SBOM files downloaded arbitrarily lack attestation weight unless cryptographically bound to the digest and trusted signer.
6. Any CVE exception requires an owner, rationale, expiration, mitigations, and remediation plan.

**Important:** Never demand "0 CVEs on every image" if doing so pushes teams to suppress scans, game scanners, or halt patches. Enforce policies grounded in severity, exploitability, and asset exposure with controlled risk acceptance bound to exact artifacts.

## 7. Kubernetes Controls: PodSpec, ServiceAccounts, and Pull Credentials

### 7.1 Images Appear in Multiple Fields

A Pod declares images across:

- `spec.containers[].image`;
- `spec.initContainers[].image`;
- `spec.ephemeralContainers[].image` (when attaching ephemeral debug containers via supported APIs/subresources).

For controllers, these live inside **Pod templates**:

- Deployment/ReplicaSet/DaemonSet/StatefulSet: `spec.template.spec...`;
- Job: `spec.template.spec...`;
- CronJob: `spec.jobTemplate.spec.template.spec...`.

A policy inspecting only `Deployment.spec.template.spec.containers` misses standalone Pods, Jobs, `initContainers`, and `ephemeralContainers`. Conversely, enforcing only on **Pod CREATE** allows users to create **Deployment objects** that subsequently fail controller Pod creation repeatedly. Governance must combine Git desired state with admission/runtime checks.

### 7.2 Digest-Pinned Deployment Manifest (With Placeholders)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: verified-web
  namespace: image-security-lab
  labels:
    app.kubernetes.io/name: verified-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: verified-web
  template:
    metadata:
      labels:
        app: verified-web
    spec:
      serviceAccountName: verified-web
      automountServiceAccountToken: false
      # Omit imagePullSecrets if cluster uses a credential provider
      # or platform-approved anonymous registry pulls.
      imagePullSecrets:
        - name: approved-registry-pull
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          # REPLACE with verified SHA-256 digest of the approved image.
          image: registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 300m
              memory: 256Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: verified-web
  namespace: image-security-lab
automountServiceAccountToken: false
```

**This illustrative manifest is not deployable verbatim.** Substitute approved registry/repository/digest, verify the real image runs non-root on port `8080` serving `/ready`, ensure `approved-registry-pull` exists **in the same namespace**, or remove `imagePullSecrets` if another pull auth method handles it. Never create fake credential Secrets expecting kubelet to pull.

**Crucial distinction:** `automountServiceAccountToken: false` prevents mounting the Kubernetes API server token inside the Pod—**it does not stop kubelet from using `imagePullSecrets` to authenticate to the container registry**. Those credentials serve **two separate paths**.

### 7.3 What Are `imagePullSecrets`?

Kubelet requires credentials to pull from private registries:

```yaml
spec:
  imagePullSecrets:
    - name: approved-registry-pull
```

Typically a `kubernetes.io/dockerconfigjson` Secret managed securely in the Pod's namespace with valid registry pull creds.

Pull secrets can also live on a `ServiceAccount` so Pods using it inherit `imagePullSecrets` via admission defaulting:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: approved-image-puller
  namespace: image-security-lab
imagePullSecrets:
  - name: approved-registry-pull
automountServiceAccountToken: false
```

**Never confuse credential types:**

| Credential | Used By | Purpose |
| --- | --- | --- |
| `imagePullSecrets` / kubelet credential provider | Kubelet/container runtime on pull path | Authenticating to the **container registry**. |
| Projected ServiceAccount token inside Pod | Application (only if calling Kubernetes API or federation) | Authenticating to the **Kubernetes API / target audience**. |
| CI registry push credential | CI runner/publisher | Pushing/tagging/signing artifacts into authorized repos. |
| Signing key / keyless CI identity | Signer/attestor | Issuing digest evidence—not image pull authorization. |

Granting a container's `ServiceAccount` RBAC `get secrets` is **not how kubelet pulls private images**, and pull secrets never grant applications access to read Kubernetes Secrets via the API.

### 7.4 Protecting Pull Credentials

- Prefer **read-only pull permissions** scoped to specific registries/repos, separate from push/delete rights.
- Use short-lived tokens or node cloud/registry credential providers where supported.
- Avoid sharing one cluster-wide admin robot token; scope by namespace, node pool, or workload.
- Plan credential rotation carefully; node caches and active tokens affect when failures surface.
- Never commit `.dockerconfigjson` to Git, plaintext Helm values, tickets, or logs.
- Base64 encoding inside Kubernetes Secrets **is not encryption**; enable encryption-at-rest/KMS and strict RBAC.
- Grant Secret read access strictly where needed—never give every Pod `list secrets` for pulling.
- Monitor registry `401`/`403` errors, pull failures, and push/pull audit events.
- If using node credential provider plugins, harden node configs, kubelet flags, and metadata service access per platform runbooks.

### 7.5 TLS and Insecure Registries

Image pulls require clean network paths and valid TLS trust chains. **Never** fix `x509` errors by enabling insecure registries or disabling TLS checks cluster-wide just to pull an image.

Instead check:

1. Are the registry hostname and DNS resolution accurate?
2. Do node/runtime CA trusts and certificate SANs align?
3. Did a proxy, firewall, mTLS appliance, or registry gateway alter TLS?
4. Are the pull Secret or credential provider valid?
5. Does the registry allow fetching **that manifest digest** and media type?
6. Did an admission policy block the Pod before kubelet even attempted a pull?

## 8. Admission Policies: From Syntax Checks to Signature Verification

Multiple enforcement mechanisms exist; be clear about **what each actually proves**.

### 8.1 Enforcement Layers

| Layer | Example | Limitation |
| --- | --- | --- |
| CI lint / static scan | Enforces approved registry prefix and `@sha256`. | Users bypassing CI to call the Kubernetes API directly skip it. |
| GitOps policy/review | PRs promote only scanned/signed digests. | Live drift or direct-apply users bypass it unless admission guards the cluster. |
| `ValidatingAdmissionPolicy` (CEL) | Checks Pod image strings against patterns/allowlists using API data. | Cannot contact registries over the network or verify Cosign cryptography natively. |
| Gatekeeper/OPA/Kyverno policies | Restricts registries/digests and (via supported engines/extensions) verifies signatures. | Requires installation, trust roots, caching/network tuning; behavior varies by version. |
| Image-verification admission webhook | Fetches signatures/attestations and validates trust rules pre-admission. | Needs careful HA, TLS, timeout, fail-open/closed, caching, and race-condition design. |
| Kubelet/container runtime pull | Pulls declared manifests/blobs and checks content hashes per implementation. | Does not enforce organizational supply-chain policies by itself. |
| Runtime observability | Tracks `imageID`, namespaces, behavior, CVE exposure. | Post-facto detection; cannot block unsafe startups up front. |

**Never advertise a regex checking `@sha256:` as "signature verification."** Regex checks string formatting only; real cryptographic signature/provenance verification requires a dedicated verifier/engine.

### 8.2 Conceptual CEL Policy Example

On clusters supporting it, `ValidatingAdmissionPolicy` can require Pods to reference an approved registry and SHA-256 digest:

```yaml
# TRAINING EXAMPLE ONLY — never apply cluster-wide unreviewed.
# Validates image string FORMAT only; does NOT verify cryptographic signatures.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: example-image-reference-policy
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: >-
        object.spec.containers.all(c,
          c.image.startsWith('registry.example.test/') &&
          c.image.matches('^.+@sha256:[0-9a-f]{64}$'))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            c.image.startsWith('registry.example.test/') &&
            c.image.matches('^.+@sha256:[0-9a-f]{64}$')))
        &&
        (!has(object.spec.ephemeralContainers) ||
          object.spec.ephemeralContainers.all(c,
            c.image.startsWith('registry.example.test/') &&
            c.image.matches('^.+@sha256:[0-9a-f]{64}$')))
      message: "Image reference must come from approved registry and include sha256 digest."
```

**Warnings on sample limits:**

- Validates **prefix/format only** on Pods. It never contacts the registry, verifies signatures/attestations, confirms digest existence, or checks CVEs.
- Never apply blindly to `kube-system` or cluster-wide; system Pods, init/debug containers, and bootstrap flows could break. Binding scopes must be engineered, tested, and approved.
- Requires a matching **`ValidatingAdmissionPolicyBinding`** to take effect; weigh `Warn`/`Audit`/`Deny` and `namespaceSelector` carefully before enforcing.
- CEL engine versions vary in handling optional fields, subresources/updates, and matching. Check live schema docs and test with server dry-run on **compliant and invalid Pods in a test namespace** prior to prod.
- `startsWith` is illustrative prefix matching, not full parser protection against tricky DNS/port/canonical registry paths. Production policies need strict parsers and anti-spoofing rules.
- If a mutating webhook modifies image references after validation, verify **admission ordering and final mutated state**—no single check is tamper-proof in isolation.

To avoid disrupting clusters, the lab below **does not apply** this sample policy to the API server.

### 8.3 Signature Verification via Admission Controllers

A real signature-verifying controller typically needs to:

1. Parse canonical image references and extract digests.
2. Discover signature/attestation artifacts via OCI layout/referrers.
3. Cryptographically verify signatures against trust roots.
4. Check signer identity/OIDC issuer, repository, workflow, and branch.
5. Check subject digest, provenance/SBOM/scan policies, and approved exceptions.
6. Decide `Deny`, `Warn`/`Audit`, or allow by environment.
7. Log auditable reasons and evidence **without leaking secrets**.
8. Handle short-TTL caching or fallback rules during registry/PKI/transparency-log outages.

**Fail-open vs. fail-closed:** When webhooks become unreachable, fail-closed blocks unverified images at the risk of blocking valid Pod launches during outages; fail-open favors availability while relaxing enforcement temporarily. Decide deliberately from threat models, system Pods, SLOs, and recovery steps—never leave defaults blindly.

### 8.4 Do Not Confuse Signature Policy with Pod Security Admission

Pod Security Admission (`restricted`/`baseline`/`privileged`) governs Pod runtime posture like privilege escalation, capabilities, host access, and seccomp. It **does not verify image signatures or registry provenance**.

Thus a Pod with `runAsNonRoot: true` and `readOnlyRootFilesystem: true` can still pull from untrusted sources without supply-chain admission controls. Conversely, a validly signed image still requires Pod Security, NetworkPolicy, RBAC, and Secret protections.

## 9. Hands-On Lab: Inspect Metadata → Verify → Deploy Pinned Image

> **Scope:** Operate solely inside an authorized lab cluster; avoid admin Docker commands unless needed; never push/overwrite production tags; avoid heavy scans against public registries; never upload credentials to tickets. **Real digests, signatures, and trust roots are not shipped in this text**, so manifests contain placeholders and may be applied only after replacing them with **platform-approved artifacts**. If no registry/tooling/credentials are provisioned, stop after read-only/analysis steps—never fabricate passing verification outputs.

### 9.1 Step 1 — Confirm Cluster, Namespace, and Registry Policy

Read-only checks:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl get namespace image-security-lab
kubectl auth can-i create deployments.apps -n image-security-lab
kubectl auth can-i create serviceaccounts -n image-security-lab
kubectl auth can-i get pods -n image-security-lab
kubectl get nodes -L kubernetes.io/arch,kubernetes.io/os
```

Create the namespace only on an **approved lab cluster** when absent:

```bash
# WRITE COMMAND on lab cluster:
kubectl create namespace image-security-lab
```

Confirm beforehand:

- Approved registry and repository.
- Target release version/commit for the lab.
- Whether the image works with non-root `securityContext`, container port, and readiness probe.
- Which client tools (`crane`, `skopeo`, `cosign`/scanners) are installed and permitted.
- Which public key or keyless identity/issuer policy trusts.
- Who manages registry pull Secrets or node credential providers.
- Permissions to create deployments and pull images in this namespace.

**Never start by picking a random public image and declaring it "trusted."**

### 9.2 Step 2 — Resolve Real Digest from the Registry

Assuming the platform team provided an approved release tag:

```bash
# EXAMPLE: crane is an optional helper CLI; use only if installed/approved.
# Replace tag/repository with your platform-approved artifact.
crane digest registry.example.test/platform/web:1.4.2
```

Typical real output format:

```text
sha256:<64 hexadecimal characters>
```

**Note:** this reports which digest the tag **currently points to** via the accessed registry/credentials/platform. It **does not prove** signer or source. Mutable tags can resolve differently later—record timestamp, registry/repo/tag/digest in release logs and cross-check against signed CI outputs.

Alternative read-only tools if available (check auth/version first):

```bash
# Read raw manifest via skopeo:
skopeo inspect --raw docker://registry.example.test/platform/web:1.4.2

# Or inspect multi-arch metadata via docker buildx:
docker buildx imagetools inspect registry.example.test/platform/web:1.4.2
```

Do not post full manifest payloads into public tickets if internal metadata exists. For private registries, use approved credential helpers/cloud identities rather than passing passwords directly in shell-logged CLI flags.

### 9.3 Step 3 — Match Platform and Digest

Identify whether the resolved digest belongs to:

- A multi-arch **image index / manifest list**, or
- A **platform-specific image manifest**.

Inspect OCI metadata via approved tools and verify:

| Item | Check |
| --- | --- |
| `digest` | Is it 64 hex chars from the approved repository? |
| Media type | OCI index / Docker manifest list vs. single image manifest? |
| `os/architecture` | Does it match node pools (`linux/amd64`, `linux/arm64`, etc.)? |
| Labels/revision | Metadata hints only; verify provenance independently. |
| Base/dependencies | Do SBOM/scan records match this exact artifact? |
| Registry availability | Are manifest, index, and layers still served and pullable? |

**Never take an `amd64`-only manifest digest and expect it to run on `arm64`.** Pick a verified multi-arch index digest if policy permits and needed platforms exist.

### 9.4 Step 4 — Verify Signature and Provenance

Choose **one** platform-configured trust method—never download arbitrary public keys from unverified URLs.

Key-based example:

```bash
cosign verify \
  --key /trusted/keys/release-signing.pub \
  "registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST"
```

Keyless example:

```bash
cosign verify \
  --certificate-identity="https://github.com/EXAMPLE_ORG/EXAMPLE_REPO/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com" \
  "registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST"
```

**Record:** success/failure, tool/version, trust policy reference, checked identity/issuer, subject digest, timestamp, and CI release link. Redact internal metadata before sharing publicly.

**Provenance and SBOMs require separate verification** if mandated by policy. Never claim "SLSA provenance verified" from an image signature `cosign verify` alone. Run attestation verification matching your cosign version and supported schema, checking subject digest, signer identity, and policy payload rather than trusting filenames like `sbom.json`.

### 9.5 Step 5 — Vulnerability Scan Under Policy

If a scanner is approved, scan the verified digest:

```bash
# Example with Trivy if installed and approved by platform.
# Scanning may fetch CVE databases/images and consume resources.
trivy image registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST
```

Review:

- Scanner tool, version, and DB timestamp.
- Scanned artifact digest and platform.
- Severity, exploitability, and reachability/context.
- Affected packages and base layers.
- Available fixed versions or mitigations.
- Approved exceptions, TTLs, and tracking tickets.
- Alignment with SBOM/provenance records.

**Never extract private registry tokens to "run quick scans" on untrusted laptops.** Air-gapped environments need governed CVE DB syncs tracking database freshness.

### 9.6 Step 6 — Deploy Digest-Pinned Deployment and ServiceAccount

Save section 7.2's YAML as `verified-web.yaml`, substituting **every placeholder** with verified values:

- `registry.example.test/platform/web` → approved registry/repo;
- `REPLACE_WITH_VERIFIED_64_HEX_DIGEST` → verified digest from registry;
- `approved-registry-pull` → existing Secret in that namespace, or remove `imagePullSecrets` if unnecessary;
- `/ready` and port `8080` → actual app probe path and port;
- `securityContext` and resources → settings tested for the real image.

Proceed only once release evidence is complete and within lab budget:

```bash
# Before writing to the API:
kubectl apply --dry-run=server -f verified-web.yaml
kubectl diff -f verified-web.yaml

# WRITE COMMAND, only in authorized lab cluster/namespace:
kubectl apply -f verified-web.yaml
```

**Security note:** server dry-run checks schema/admission at request time, **not** whether the registry pull succeeds, volumes mount cleanly, or signatures were verified if the cluster lacks a verification engine.

### 9.7 Step 7 — Confirm Pods Run the Pinned Image/Digest

```bash
kubectl get deployment verified-web -n image-security-lab
kubectl rollout status deployment/verified-web \
  -n image-security-lab --timeout=180s

kubectl get pods -n image-security-lab \
  -l app=verified-web -o wide
kubectl describe deployment verified-web -n image-security-lab
kubectl get events -n image-security-lab \
  --sort-by=.metadata.creationTimestamp
```

Pick **one actual Pod name** from output and inspect:

```bash
# Replace <real-pod-name> with observed Pod name.
kubectl get pod <real-pod-name> -n image-security-lab \
  -o jsonpath='{.spec.containers[*].image}{"\n"}'

kubectl get pod <real-pod-name> -n image-security-lab \
  -o jsonpath='{.status.containerStatuses[*].imageID}{"\n"}'

kubectl describe pod <real-pod-name> -n image-security-lab
```

Meaning:

- `spec.containers[].image` shows the **desired image reference** (digest-pinned).
- `status.containerStatuses[].imageID` shows the **runtime-reported identifier** for the loaded image; format depends on runtime/driver and may show the platform-specific manifest digest.
- The Pod still needs pulls, volumes/network, probes, and healthy app logic to turn `Ready`.
- `imageID` helps investigate drift, yet **does not** prove signatures/provenance were checked—correlate with manifests/indexes and CI evidence.

**Never fabricate sample `imageID` strings and pretend they came from a lab run.** If architecture mismatches or policy denies arise, record the exact failure and cause.

### 9.8 Step 8 — Clean Up Lab Objects Only, Not Registry Artifacts

Only if these resources belong strictly to your lab:

```bash
# WRITE COMMAND inside lab namespace:
kubectl delete deployment verified-web -n image-security-lab \
  --ignore-not-found
kubectl delete serviceaccount verified-web -n image-security-lab \
  --ignore-not-found
```

Never delete platform-provided pull Secrets, registry repositories, tags/digests, ClusterRoles, admission policies, or shared namespaces. If GitOps manages the Deployment, remove source manifests first so the controller doesn't recreate it.

## 10. Diagnosing Image Failures: Which Layer Broke?

Similar symptoms often stem from entirely different layers:

| Symptom | Common Layer / Cause | Check Next |
| --- | --- | --- |
| `InvalidImageName` | Syntax error, unreplaced placeholder, or digest not 64 hex chars. | `PodSpec`, admission error, image parser. |
| `ErrImagePull` / `ImagePullBackOff` | Registry unreachable, unauthorized, missing digest, DNS/TLS, or wrong arch. | `kubectl describe pod` Events; registry logs/creds/network. |
| `pull access denied` / `401`/`403` | Missing/expired pull Secret/token or wrong repo ACLs. | `imagePullSecrets`, SA, registry scopes, credential provider. |
| `manifest unknown` / `not found` | Tag or digest missing/deleted/unmirrored. | Check digest existence and registry retention. |
| `x509: certificate signed by unknown authority` | Node/runtime doesn't trust registry CA or wrong TLS endpoint. | Trusted CAs, SANs, proxies, DNS; never disable TLS checks. |
| `no matching manifest for ... platform` | Image lacks node OS/architecture. | OCI index platforms, node labels, image arch. |
| Admission webhook/policy deny | Disallowed registry, missing digest, invalid signature/provenance. | Admission reason, policy source, signer identity/issuer, artifact. |
| `cosign verify` fails | Missing signature, wrong key/issuer/identity, mirror stripped referrers, network/trust-root error. | Exact digest, key/cert identity, registry layout, verifier version. |
| Pod Running on unexpected image tag | Mutable tag, default pull policy/cache, incomplete rollout. | `PodSpec` vs. `imageID`, ReplicaSet rollout, registry tag log. |
| Deployment healthy yet Pods run old image | Desired digest unchanged, rollout un-triggered, GitOps lag, stale Pods. | Template hash, rollout history, Pod creation timestamps. |
| Scan flags new CVEs | Updated CVE DB surfaced fresh base/package risk. | SBOM/digest, risk triage, rebuild/rollout. |
| Signed image runs dangerous code | Signature proves signer only, not safe logic. | Provenance, scans, source/runner audit, runtime controls. |
| Multi-arch digest differs from `imageID` | Index vs. per-platform manifest digest. | Check OCI index/child manifests and node OS/arch. |
| Pod fails `Ready` post-pull | App/probes/resources/network/permissions issue separate from image identity. | Container logs, events, probes, `securityContext`—don't randomly change digest. |

### 10.1 Ordered Diagnostic Runbook

```bash
# 1. Cluster and workload:
kubectl config current-context
kubectl get deployment verified-web -n image-security-lab -o yaml
kubectl get pods -n image-security-lab -o wide

# 2. Pod details, pull status, and admission events:
kubectl describe pod <real-pod-name> -n image-security-lab
kubectl get events -n image-security-lab \
  --sort-by=.metadata.creationTimestamp

# 3. Desired image field and runtime imageID:
kubectl get pod <real-pod-name> -n image-security-lab \
  -o jsonpath='{.spec.containers[*].image}{"\n"}'
kubectl get pod <real-pod-name> -n image-security-lab \
  -o jsonpath='{.status.containerStatuses[*].imageID}{"\n"}'

# 4. SA/pull credential references (NEVER print Secret payloads):
kubectl get serviceaccount verified-web -n image-security-lab
kubectl get pod <real-pod-name> -n image-security-lab \
  -o jsonpath='{.spec.imagePullSecrets[*].name}{"\n"}'
```

During `ImagePullBackOff`, exact causes normally appear in **Events**, never from the status label alone. If admission blocks Pod creation, **no Pod object exists** to describe—inspect `kubectl apply` output or ReplicaSet/Deployment controller Events instead.

### 10.2 Admission Errors vs. Pull Errors

**Admission failure:** Kubernetes API refuses to create/update the Pod due to policy violation. Kubelet may never reach image pull. Example: policy requires a digest, yet Pod specifies a tag.

**Pull failure:** Pod object exists and is scheduled to a node, yet kubelet/runtime cannot fetch the image. Example: digest purged from registry or pull credential expired.

**Runtime/startup failure:** Image pulled fine, yet container crashes or fails readiness due to entrypoint, architecture, `securityContext`, filesystem permissions, networking, or app dependencies. Never switch an image to `:latest` as an unapproved workaround.

### 10.3 Registry Credentials and ImagePullBackOff

When a private registry returns Unauthorized:

1. Verify the Pod uses the right namespace and `ServiceAccount`.
2. Confirm `spec.imagePullSecrets` points to a real Secret or a working node credential provider.
3. Check Secret type and metadata **without printing `.dockerconfigjson`**.
4. Verify credentials carry pull scope only and haven't expired.
5. Verify repository path, registry host/port, CA, and TLS.
6. Test connectivity from the node (not only from inside a Pod), checking proxies and egress rules.
7. Confirm the manifest digest still exists in the registry.
8. Once fixed, use approved rollout/retry flows—never mass-delete production Pods to "force pulls."

**Key detail:** Image pulls run from kubelet on the node, so **application Pod egress `NetworkPolicy` does not usually govern the node→registry path**. Investigate node/cluster network routing.

### 10.4 What Is the "Actual Running Image"?

Reference points:

| Input | Meaning |
| --- | --- |
| Deployment/Pod template `image` | Desired reference when template was created. |
| Pod `spec.containers[].image` | Reference kubelet was instructed to pull. |
| Pod `status.containerStatuses[].imageID` | Runtime-reported identifier of the running image once status exists. |
| Registry digest for a tag | Manifest/index the tag points to **at query time**—may differ from Pod startup time. |
| CI artifact provenance | Build claims and subject digest; verify signatures/attestations. |
| Admission audit | Policy allow/deny decision at create/update time, if logged. |
| Runtime/cloud registry audit | Pull/push/delete trail per repo/digest, depending on provider. |

When `imageID` differs from an index digest, inspect the multi-platform manifest hierarchy first. If a `PodSpec` tag never changed yet older and newer Pods show different `imageID`s, investigate tag mutability and rollout/pull timing.

## 11. Canary, Rollout, Rollback, and Vulnerability Updates

### 11.1 Promote Digests, Never Floating Tags

Clean promotion sequence:

```text
Source commit A
  -> build artifact digest D1
  -> scan/sign/attest D1
  -> staging runs D1, smoke tests PASS
  -> production PR updates D0 to D1
  -> canary / progressive rollout D1
  -> monitor SLOs + readiness + security signals
  -> keep D1 or roll back to D0 (if D0 remains policy-compliant)
```

**Never commit a tag to source of truth hoping runtime still resolves to D1.** Manifests should pin approved digests.

### 11.2 Rollbacks Require Retained Artifacts and Compatible Policies

During an app incident:

- GitOps reverts digest back to known-good **D0**.
- Ensure the registry still retains **D0** and all its layers.
- Confirm **D0** still passes policy: an older digest might recently have been blocked for critical CVEs, making blind rollbacks unsafe.
- Re-verify manifests, `PodSpec`, `imageID`, readiness, and live traffic post-rollback.
- Never confuse rolling back an image with rolling back **database schemas, PV data, external APIs, or Secrets**; stateful changes require dedicated recovery steps.

**Digest pinning makes rollbacks reproducible**, though it cannot prevent registry deletion or magically reverse stateful schema migrations.

### 11.3 Rebuilding When Base Images Hit CVEs

Upon a critical CVE disclosure:

1. Inventory workloads running affected digests via release records and Pod `imageID`.
2. Check SBOMs and actual package/layer presence.
3. Triage severity, exploitability, exposure, and interim mitigations.
4. Update base images/dependencies; **build a brand-new digest**.
5. Scan, sign, and attest the new digest.
6. Test in canary/staging; submit GitOps PR bumping digest.
7. Roll out deliberately; confirm old digests drain completely.
8. Retain/revoke older artifacts per policy and update audit/exception logs.

**Never mutate contents under an existing SHA-256 digest** to "hot-patch" an image. When bytes change, the digest must change so audits reflect exactly what ran.

### 11.4 Revoking Compromised Images or Signing Identities

If a pipeline, signing key, or registry is suspected compromised:

- **Halt new promotions** from affected sources immediately.
- Inventory affected digests and live workloads running them.
- Revoke/rotate keys and tokens at issuance; audit trust roots and registry ACLs.
- Add digest denylists/revocations in admission/image policies where supported.
- Rebuild and re-sign from recovered trusted runners—never merely re-sign suspect artifacts.
- Roll out clean replacements post-review and log evidence and blast radius.
- Assess traffic/data exposure since older Pods may have executed tampered code.

**Note:** registry/admission denylists block **new Pods**, not **already-running containers**. Coordinate active incident response, rollouts, and controlled workload isolation.

## 12. Auditing and Release Evidence Without Leaking Secrets

### 12.1 Secret-Free Change Record Example

```yaml
# EVIDENCE TEMPLATE — NOT A KUBERNETES CONFIG TO APPLY.
changeId: CHG-IMAGE-EXAMPLE
environment: lab
clusterRef: training-cluster
namespace: image-security-lab
workloadRef: deployment/verified-web
image:
  registry: registry.example.test
  repository: platform/web
  tagAtBuildTime: "1.4.2"
  digest: "sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST"
  manifestKind: "OCI_INDEX_OR_IMAGE_MANIFEST"
  platformsReviewed:
    - linux/amd64
source:
  repositoryRef: "APPROVED_SOURCE_REPO_REFERENCE"
  commit: "APPROVED_SOURCE_COMMIT_ID"
build:
  workflowRef: "APPROVED_BUILD_WORKFLOW"
  provenanceRef: "VERIFIED_ATTESTATION_REFERENCE"
security:
  signerPolicyRef: "APPROVED_SIGNER_IDENTITY_AND_ISSUER"
  signatureVerified: "TO_BE_RECORDED_AFTER_REAL_VERIFY"
  sbomRef: "VERIFIED_SBOM_REFERENCE"
  vulnerabilityScanRef: "SCAN_RESULT_REFERENCE_AND_DB_TIMESTAMP"
  exceptionRef: "NONE_OR_APPROVED_EXCEPTION"
release:
  approvalRef: "APPROVAL_RECORD"
  gitCommitRef: "GITOPS_COMMIT"
  canaryResult: "ACTUAL_CANARY_RESULT"
  deployedImageIdRef: "RUNTIME_IMAGEID_EVIDENCE"
  rollbackDigest: "PREVIOUS_APPROVED_DIGEST"
  reviewerRef: "SECURITY_AND_PLATFORM_REVIEWER"
```

**Never mark `signatureVerified: true` before actually running verification.** This template simply illustrates required fields. Store full diffs, CI logs, and scan summaries in an RBAC/retention-controlled evidence store linked by ID—never upload raw registry tokens, private keys, or application Secrets.

### 12.2 What Each Piece of Evidence Proves

| Evidence | Proves | Does Not Prove Alone |
| --- | --- | --- |
| PR/commit with `image@sha256` | Desired state names an exact artifact. | Pod started cleanly or artifact is trustworthy. |
| Registry manifest digest | Manifest/index bytes match reference. | Signer, source, or scans are safe. |
| Signature verification log | Signed by key/identity matching checked trust policy. | Image is free of CVEs or backdoors. |
| Verified provenance | Source/build workflow/materials match attestation and policy. | Build runner wasn't compromised outside assurance scope. |
| SBOM/scan report | Point-in-time dependency/CVE snapshot. | Zero undisclosed flaws or zero runtime exploits. |
| Admission decision/audit | Policy evaluated allow/deny at request time. | All older running Pods pass the latest policy. |
| Pod `imageID` / Ready state | Runtime reported running image ID and startup status. | Signature was verified unless linked to verification logs. |
| Release inventory / digest map | Which clusters/workloads intend and run each digest. | All live process behavior/data are safe. |

### 12.3 Access Reviews Across the Image Pipeline

Protecting images requires auditing every identity capable of altering artifacts or policies:

- Who can push, delete, or re-tag in the registry?
- Who can edit Dockerfiles and build workflows?
- Who controls KMS signing keys or OIDC signer identities?
- Who can edit admission policies, grant exceptions, or disable webhooks?
- Who holds `kubectl` rights to create Pods/Deployments outside GitOps?
- Who merges production Helm values and manifests?
- Who can read `imagePullSecrets` and CI registry push credentials?
- Who approves CVE/scan exceptions and tracks expirations?

Checking registry push permissions alone fails if someone can disable admission policies or tamper with trust roots. This links **RBAC, workload security, and supply-chain governance**.

## 13. Common Pitfalls

### 13.1 "Digest Pinning Proves Trusted Origin"

False. Digests prove only "bytes match hash." Even attacker-crafted images have SHA-256 digests. Trusted signers, provenance, scans, and policies are still needed.

### 13.2 "Private Registries Are Automatically Safe"

False. Private registries can receive poisoned pushes from leaked CI keys, broad push rights, compromised base images, or hijacked accounts. Lock down ACLs, publish policies, and verification.

### 13.3 "Semver Tags Are Inherently Immutable"

False. Semver is only a naming convention; registries can still overwrite `:1.4.2`. Enforce immutability in the registry and/or pin digests.

### 13.4 "`imagePullPolicy: Always` Stops Unknown Code"

False. It checks no signatures and readily fetches updated mutable tags. With pinned digests, `Always` adds registry lookups without improving provenance guarantees.

### 13.5 "Index SHA-256 Must Match `imageID` String Everywhere"

False. Runtimes often report the architecture-specific manifest digest or driver-formatted ID. Inspect the OCI index/platform hierarchy before flagging drift.

### 13.6 "`cosign verify` Passing Means Ready to Deploy"

Insufficient. Verify exact signer identity/issuer, provenance/source, scan compliance, target environment approvals, and runtime readiness.

### 13.7 "An SBOM Is a Safety Certificate"

False. SBOMs are inventories that can be incomplete and must tie cryptographically to a digest/signer; they do not evaluate exploitability or runtime exposure.

### 13.8 "Blocking `:latest` Is Enough"

Banning `:latest` still leaves every other tag mutable. Pin digests for reproducibility, covering init containers, ephemeral containers, Pod templates, and admission bypasses.

### 13.9 "`ValidatingAdmissionPolicy` Verifies Cosign Automatically"

False. Pure CEL policies inspect API object fields—they **do not reach out to registries for cryptographic verification**. Use dedicated verifiers/engines for signatures.

### 13.10 "`imagePullSecrets` Are Container Tokens for the Kubernetes API"

False. Kubelet uses pull creds exclusively for container registries; Pod API tokens serve a separate path and should usually set `automountServiceAccountToken: false`.

### 13.11 "`ImagePullBackOff` Always Means an Unsafe Image Was Blocked"

False. Common causes include DNS, TLS, registry ACLs, pruned digests, architecture mismatch, or rate limits. Check Events and admission responses.

### 13.12 "Rolling Back the Manifest Restores Application Data"

False. Reverting an image digest never restores PVs, database schemas, or Secrets; keep dedicated migration and disaster-recovery procedures.

### 13.13 "Adding a Digest Denylist Kills Running Pods"

False. Admission evaluates **create/update requests**. Already-running Pods need deliberate incident response and controlled rollouts/evictions.

### 13.14 "Running Signed Images Eliminates Need for Pod Security or RBAC"

False. Trusted images still need privilege limits, disabled token automounts, egress controls, read-only filesystems, seccomp, and runtime monitoring.

## 14. Operational Scenarios

### Scenario A — Tag Overwritten Between Rollouts

Two Pods both declare `registry.example.test/web:stable`, yet display different `imageID`s after someone re-pushed the tag.

**Question:** Can you prove both Pods run the exact same release?  
**Analysis:** No. Audit registry tag history/digests, transition desired state to approved digests, and enforce tag immutability.

### Scenario B — Valid Digest With Missing Signature

CI obtained a digest from the registry, yet no matching signature artifact/identity exists.

**Question:** Promote or block?  
**Analysis:** Digests alone don't prove origin. When policy requires signatures, halt promotion and inspect signing steps, mirroring behavior, and trust roots.

### Scenario C — Valid Signature from the Wrong Workflow

An image is cryptographically signed by a test repository identity rather than the protected release workflow.

**Analysis:** Cryptography succeeded, yet **identity/issuer/source policy** mismatched. Reject per trust policy—never weaken rules just to hit a deadline.

### Scenario D — Mirroring Changes Digests or Drops Signatures

After mirroring to a private registry, the digest differs from upstream and signatures/attestations are missing.

**Analysis:** Inspect manifest serialization/media types, digest preservation, and OCI referrer/signature copy behavior. Re-verify full provenance and only promote once artifacts and signatures align cleanly.

### Scenario E — Signed Multi-Arch Index Fails on `arm64` Nodes

An index digest is signed and pinned, yet only `linux/amd64` manifests exist inside.

**Analysis:** Pinning an index doesn't conjure missing architectures. Check node labels against index platforms and build/sign true multi-arch images.

### Scenario F — `ImagePullBackOff` After Registry Token Rotation

CI pushes succeed, while cluster nodes fail pulling private images.

**Analysis:** Push credentials differ from pull credentials; `ServiceAccount` `imagePullSecrets` or node credential providers may still hold expired tokens. Audit registry ACLs, pull Secret references/rotation, and node→registry TLS—never mount CI push creds in Pods.

### Scenario G — Cluster-Wide Digest-Only Enforcement Breaks Control Plane

Enabling `Deny` cluster-wide prevents system controllers from creating new Pods.

**Analysis:** Policies need staged `audit`/`warn`/canary rollout, reviewed system exemptions, coverage of init/ephemeral containers, and tested rollbacks—never enforce cluster-wide without assessing blast radius.

### Scenario H — Critical CVE Found in Previously Signed Image

Digest `D1` was signed and deployed a week ago; today's scanner DB flags a critical CVE.

**Analysis:** Signing doesn't grant immunity from future CVEs. Trace affected workloads via SBOM/digests, triage risk, build a patched digest `D2`, scan/sign/roll out with full evidence.

### Scenario I — Admitted Signed Image Fails Readiness

Image digest and signature pass, yet Pods hit `CrashLoopBackOff` because non-root execution cannot write image log paths.

**Analysis:** Supply-chain verification is separate from runtime hardening. Check `securityContext`, writable `emptyDir` mounts, app logs, and probes rather than disabling supply-chain policies.

### Scenario J — Compromised Signing Private Key

An attacker can sign arbitrary digests with a trusted key even though the build runner itself wasn't breached.

**Analysis:** Halt promotions, revoke/rotate keys across policies/CI/KMS, inventory potentially affected artifacts, rebuild from verified runners, and audit retroactively; trust roots require full lifecycle management.

### Scenario K — Rollback Digest Purged by Retention

GitOps reverts `D2` to `D1`, yet registry retention already garbage-collected `D1`.

**Analysis:** Digest pinning aids reproducibility, not perpetual storage. Align release retention windows with rollback SLAs, storage quotas, and registry backups/mirrors.

### Scenario L — User Bypasses GitOps With Direct `kubectl apply`

CI enforces digest/signature checks, yet someone with `create pods` deploys directly from an unapproved registry.

**Analysis:** CI-only checks are bypassable. Pair CI checks with cluster admission enforcement, least-privilege RBAC, and API audit alerts.

### Scenario M — Main Container Pinned, Init Container Uses `:latest`

A validating policy inspects `containers[]` only, leaving `initContainers[]` unchecked.

**Analysis:** Enforce image policies across **all** container fields and Pod templates (`containers`, `initContainers`, `ephemeralContainers`), verifying with invalid test manifests in a lab namespace.

### Scenario N — On-Call Sets Insecure Registry to Fix TLS Error

To bypass an `x509` failure quickly, someone disables registry TLS verification across a node pool.

**Analysis:** Weakens pull integrity and authenticity for every workload on those nodes. Restore TLS verification, fix CA/SAN/DNS/proxy issues properly, and audit whether untrusted artifacts were pulled meanwhile.

### Scenario O — Evidence Lists Tag and CVE Count Only

A release sign-off reads `"web:1.4.2, 0 Critical"` with no digest, scanner version, or DB timestamp.

**Analysis:** With mutable tags, that report cannot bind to an exact artifact. Record digest/index, platform, scan DB timestamp, signer identity, provenance, approvals, and runtime `imageID`.

## 15. Production Checklist

### 15.1 Before Selecting or Publishing an Image

1. Confirm registry/repository owner, ACLs, and TLS configuration.
2. Select protected source repos/branches and policy-approved base images.
3. Ensure build runners carry verified identities without shared long-lived keys.
4. Pin dependencies/base images or use controlled update workflows.
5. Scan secrets, dependencies, and container layers; generate SBOMs.
6. Push artifacts and record registry-confirmed digests.
7. Generate schema-compliant provenance/attestations and sign the digest.
8. Verify signatures against approved trust roots, identities, and issuers.
9. Triage CVEs/exceptions for the intended environment.
10. Save release records with retention/rollback digests and reviewer sign-off.

### 15.2 Before Applying a Deployment

1. Verify `kubectl config current-context` and target namespace.
2. Review manifests/Helm values/GitOps diffs for **real digests**, no placeholders.
3. Audit every image reference: app, init, ephemeral, sidecars, Jobs, and CronJobs.
4. Match image platforms against target node pool architectures.
5. Confirm `imagePullSecrets` or credential providers use pull-only scope—never push/admin creds.
6. Verify admission/policy engines are healthy with defined recovery paths.
7. Verify Pod Security, disabled SA automounting, RBAC, resources, probes, and NetworkPolicies.
8. Run server dry-run and canary/progressive rollout, observing pulls and `Ready` status.
9. Reconcile `PodSpec`, runtime `imageID`, and CI evidence.
10. Maintain tested digest/data rollback plans, cluster capacity, and artifact retention.

### 15.3 Upon CVE Discovery, Compromise, or Rollback

1. Identify affected artifact digests, sources, and signing identities.
2. List all namespaces, Deployments, and Pods running affected digests.
3. Assess vulnerability exploitability and prioritize remediation.
4. If compromised, isolate registry/CI/keys immediately and preserve audit logs.
5. Rebuild from clean trusted sources into a new digest; scan, sign, and attest.
6. Promote new digest via PR/GitOps, testing canary rollouts against SLOs.
7. Confirm running Pods transitioned to clean digests and passed readiness.
8. Revoke/quarantine compromised artifacts balancing retention and rollback safety.
9. Update allow/deny policies, exceptions, and trust roots as needed.
10. Archive evidence, timelines, root causes, and preventive actions.

## 16. Self-Check Questions

1. How do an image registry and an image repository differ?
2. How do tags and digests differ in stability and what they reference?
3. What does an OCI manifest/index SHA-256 digest uniquely identify?
4. Why does having a matching digest fail to prove a trusted source?
5. Why isn't `:1.4.2` inherently immutable?
6. Do immutable tags replace signatures and provenance?
7. What does `image@sha256:...` mean?
8. When both a tag and digest appear in one reference, which determines pulled content?
9. How does an OCI index differ from a single-platform image manifest?
10. Why can runtime `imageID` differ from an index digest in `PodSpec`?
11. Does `imagePullPolicy: Always` verify image signatures automatically?
12. Does `IfNotPresent` guarantee cached node images are trusted?
13. Why check `imagePullPolicy` explicitly when switching tags to digests in Pod templates?
14. In what ways can a private registry source be compromised?
15. Why must CI pin base images and isolate build runners?
16. Which trust roots distinguish key-based from keyless signing?
17. In keyless Cosign verification, why validate both identity and OIDC issuer?
18. Does a valid signature guarantee zero CVEs?
19. How should attestations/provenance bind to an artifact's subject digest?
20. How do SBOMs help when new CVEs drop?
21. Do SBOMs replace vulnerability scans?
22. Why record scanner version and CVE database timestamp?
23. What fields belong in a CVE exception record?
24. Which Kubernetes component consumes `imagePullSecrets`?
25. Is a registry pull Secret the same as a Kubernetes API `ServiceAccount` token?
26. Can you set `automountServiceAccountToken: false` and still pull from private registries?
27. Why shouldn't CI push credentials serve as shared cluster pull secrets?
28. When hitting registry `x509` TLS errors, should you enable insecure registries?
29. Why don't application Pod egress `NetworkPolicy` rules typically govern kubelet image pulls?
30. Which Pod image fields beyond `containers[]` must policies validate?
31. Does Pod Security Admission verify image signatures?
32. Can native `ValidatingAdmissionPolicy` CEL query registries directly to verify Cosign?
33. Why isn't an `@sha256` regex sufficient as a supply-chain verifier?
34. What availability risk accompanies a fail-closed image verification webhook?
35. When admission denies a Pod, can you always run `kubectl describe pod` on it?
36. At which workflow steps do `ImagePullBackOff` and admission denial differ?
37. Why can a digest-pinned manifest still hit `ImagePullBackOff`?
38. When a mutable tag updates to a new digest, do running Pods auto-switch images?
39. During rollout verification, which runtime status field pairs with `PodSpec` image?
40. With multi-arch workloads, why verify node architectures?
41. Does pinning a digest guarantee the registry retains that artifact for rollbacks?
42. Why doesn't rolling back an image digest revert database schemas?
43. Must scans on an image signed last week be refreshed periodically?
44. Does enabling a digest denylist policy kill running Pods automatically?
45. How can CI-only image verification be bypassed?
46. When GitOps reconciles an unintended image, where must the fix occur?
47. After a signing key leaks, is re-signing images with the same key enough?
48. What minimum evidence constitutes a safe release?
49. Why keep `.dockerconfigjson` out of support tickets?
50. In labs where you lack deployment rights, which read-only verification steps can still run?

**Summary Answers:** (1) Registry hosts/serves artifacts; repository namespaces images inside it. (2) Tags are mutable aliases; digests address exact content bytes. (3) Hashed manifest or index bytes. (4) Hashes don't prove who built/signed contents or that code is clean. (5) Registries may permit tag overwrites. (6) No. (7) Pins exact manifest/index by digest. (8) The digest. (9) Indexes point to multiple per-platform manifests. (10) Runtime may report a child platform manifest digest or runtime-specific ID format. (11) No. (12) No. (13) Always set explicitly and check PodSpec defaulting behavior. (14) Leaked creds, compromised CI, broad push rights, poisoned base images. (15) Prevent dependency/pipeline drift and injection. (16) Key-based relies on public key trust; keyless validates cert identity/OIDC issuer and trust roots. (17) To reject untrusted/wrong signers. (18) No. (19) Bind subject to released digest, verify cryptographic signatures and policies. (20) Trace affected packages/images rapidly. (21) Not completely. (22) Scan findings depend on DB freshness. (23) Owner, risk, TTL, mitigation, approval. (24) Kubelet / node pull path. (25) No. (26) Yes, given valid `imagePullSecrets` or node credential providers. (27) Over-privileged push rights and shared blast radius. (28) No; fix TLS/CA/SANs properly. (29) Node runtimes pull before Pods start. (30) `initContainers`, `ephemeralContainers`, Pod templates. (31) No. (32) No natively; requires verifier engines/extensions. (33) Checks syntax only. (34) Blocks new Pods during webhook outages. (35) No, rejected Pods aren't persisted. (36) Admission happens pre-Pod creation; pulls happen post-scheduling on nodes. (37) Pruned digest, bad creds, TLS/network/architecture mismatch. (38) No; Pod spec and lifecycle/rollouts dictate updates. (39) `status.containerStatuses[].imageID` alongside index/platform context. (40) Ensure index covers node OS/arch. (41) No. (42) Persistent data/migrations are independent. (43) Yes, as CVE DBs update. (44) No. (45) Direct API applies if RBAC permits. (46) GitOps source and policies, not just live patches. (47) No; rotate/revoke trust keys and investigate. (48) Digest, source/CI provenance, verified signer identity/issuer, scan/SBOM, approvals, live `imageID`, audits. (49) Holds sensitive creds; Base64 isn't encryption. (50) Context/API/PodSpec/`imageID` inspection, registry metadata reads, signature verification, authorized scans.

## Official References

- [Kubernetes: Images](https://kubernetes.io/docs/concepts/containers/images/) — image names, tags, digests, `imagePullPolicy`, pull credentials, and multi-architecture images.
- [Kubernetes: Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/) — `imagePullSecrets` and registry Secret setup.
- [Kubernetes: Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — `ServiceAccount` `imagePullSecrets` and token automounting.
- [Kubernetes: Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL admission, bindings, validation actions, and scope.
- [Kubernetes: Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — request admission pipeline and policy governance.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — runtime security posture, independent of image signatures.
- [Kubernetes: Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — Pod events and runtime/image troubleshooting.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifests, indexes, descriptors, digests, and platform metadata.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry push/pull, manifests, and content addressing.
- [OCI Artifacts and Referrers](https://github.com/opencontainers/distribution-spec/blob/main/spec.md) — versioned registry support for artifacts and referrers.
- [Sigstore Cosign](https://docs.sigstore.dev/cosign/verifying/verify/) — signature, identity/issuer, and key/keyless verification.
- [SLSA Framework](https://slsa.dev/spec/) — provenance, builders/sources, and software supply-chain integrity.
- [in-toto Attestation Framework](https://in-toto.io/) — attestations binding artifacts to build steps.
- [SPDX](https://spdx.dev/) and [CycloneDX](https://cyclonedx.org/) — standard SBOM formats.
- [Kubernetes: RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) — least privilege, bypass prevention, and credential hygiene.

## Conclusion

**Image protection requires defending publishing sources, content identity, and verification gates together.** Approved registries/repositories and least-privilege push/pull credentials shrink origin risk; **pinning SHA-256 digests in `PodSpec`/GitOps** ensures Kubernetes references exact manifests/indexes rather than mutable tags; **signatures, provenance attestations, and SBOM/vulnerability policies** establish whether an artifact is trusted and authorized to deploy. `imagePullPolicy: Always` never replaces digest pinning or signatures; CEL regexes matching `@sha256` never verify cryptography; Pod Security, NetworkPolicy, and RBAC remain separate defense layers. At rollout, cover app, init, and ephemeral containers, keep pull credentials distinct from Kubernetes API tokens, verify multi-architecture compatibility, monitor admission/registry events, and track runtime `imageID`. **Canaries, rollbacks to known digests, periodic CVE rescans, credential/key rotation, GitOps, and release evidence** form an accountable operational loop. Never declare an image "completely safe" from a hash or signature alone—pair trusted-source policies, live verification, and continuous incident readiness to keep Kubernetes workloads safely aligned with desired state.
