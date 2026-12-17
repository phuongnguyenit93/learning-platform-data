# Promoting the Same Image Digest Across Environments

## 1. Opening scenario: testing one image, running another in production

A payments service team uses a CI pipeline to build container images. In development, `payments:latest` passes unit tests. In staging, the team rebuilds from the same Git commit, yet picks up a newer base image. In production, a CI job builds a third time and tags `payments:release`. Across those three builds, differences can emerge in base images, package versions, timestamps, toolchains, dependency resolution, or build arguments—even when the repository and commit are identical.

When production suffers an outage, operations says, "We tested that exact release in staging." Yet **same tag name, same app version, or same commit does not prove identical OCI image bytes**. Security also struggles to correlate SBOMs, CVE scans, signatures, and staging test results with the running image when separate builds produced different digests.

The solution pattern is **build once, promote the same verified image digest**: CI creates one immutable artifact, verifying and signing evidence bound to that digest; development, staging, pre-production, and production all deploy **that exact confirmed digest**. Environments may differ in ConfigMaps, Secrets, resource quotas, ServiceAccounts, traffic, databases, or operational policies, but **container image bytes must never silently change** during promotion.

This lesson belongs to the **Updates and Remediation** chapter of **DEVSECOPS_CONTAINER_SECURITY**. The module's overall goal is securing containers from design/build, image scanning, SBOMs, and registries to Linux privilege limits, secrets, Pods/Kubernetes, runtime monitoring, and incident response. This lesson dives into **"Promoting the Same Image Digest Across Environments"** to eliminate drift and raise confidence in vulnerability patching and releases.

> **Key distinction:** Preserving a digest proves **identical image manifest/index bytes** when checking the full content-addressed graph. It **does not** prove identical application behavior, equivalent security posture across environments, or absence of CVEs. Each environment still requires its own authorization, configuration, policy gates, and runtime validation.

### 1.1. Learning outcomes

After this lesson, learners can:

1. Explain why rebuilding in staging/production differs from promoting the same artifact.
2. Distinguish tags, Docker local image IDs, OCI manifest digests, OCI index digests, config/layer digests, and CRI workload `imageID`s.
3. Design a `build → test → sign → scan → staging → production` pipeline preserving the exact OCI digest across all required platforms.
4. Verify raw manifest/index digests before/after registry copies and detect re-compression, media-type conversion, or registry mutation.
5. Bind SBOMs, SLSA/in-toto provenance, image signatures, vulnerability reports, test results, and promotion attestations to the exact subject digest.
6. Enforce release states via GitOps, policy-as-code, registry promotion RBAC, digest pinning, admission, and auditing.
7. Decouple immutable images from environment-specific configuration/credentials without rebuilding images.
8. Distinguish build integrity, vulnerability freshness, image authorization, runtime security, and rollout availability.
9. Execute canary/blue-green strategies, rollbacks to previously approved digests, and schema migration handling.
10. Perform safe labs using the Python standard library/fixtures and authorized read-only or dry-run Kubernetes commands.

## 2. Defining "promotion" and the immutable unit

### 2.1. Build, deploy, promote

- **Build:** transforms source and dependency inputs into OCI image/index artifacts; this step can change bytes.
- **Test:** verifies a specific artifact via unit/integration/security/performance tests.
- **Promote:** admits **the exact same OCI digest** into a higher trust/environment tier after clearing required gates—by adding a reference tag, copying the raw manifest/index/blob graph to another repository/registry, and recording signed approval.
- **Deploy:** updates Kubernetes/controller desired state to the approved `registry/repo@sha256:digest` reference.
- **Rollback:** shifts desired state back to a **previously verified and currently allowed digest**, never automatically re-running an old build or retargeting a mutable tag.

A valid promotion may create new **metadata, tags, or approvals**, yet "same image digest" demands **unchanged OCI root manifest/index bytes**. If a registry/tool alters manifest bytes and changes the digest, flag **digest drift**, investigate, and treat it as a different artifact—never quietly call it the same artifact.

### 2.2. A standard for success

~~~text
Release ID: REL-EXAMPLE-042
Source OCI root index digest: sha256:<64 hex chars>
Development reference: registry.dev.example.invalid/team/payments@sha256:<same root>
Staging reference:     registry.stage.example.invalid/team/payments@sha256:<same root>
Production reference:  registry.prod.example.invalid/team/payments@sha256:<same root>
Platform descriptors:  linux/amd64 + linux/arm64, exact child manifest digests
Build provenance subject: source root digest
SBOM and signatures: linked to source root / declared platform subjects
Promotion approvals: independent records referencing same exact digest
Runtime image refs: deployed from approved internal registries
~~~

URLs/digests with `<...>` are **placeholders** and cannot be deployed verbatim. Do not assume different repository hostnames yield different digests: identical raw root manifest/index bytes preserve the exact digest when copied properly. However, **never assume** every tool/registry preserves digests during mirroring.

### 2.3. "Right digest" and "right environment" are two separate axes

Keeping the image digest identical does not mean production config matches staging. Production may use more replicas, different CPU requests, different databases, separate TLS/Secrets, stricter network controls, and tighter workload identities. Manage those differences as **environment configuration** under policy review rather than baking them into images via build args.

## 3. From mutable tags to immutable digests

### 3.1. Tags can shift targets

~~~text
08:00  registry.example.invalid/payments:release-42 -> sha256:AAA...
10:00  pipeline accidentally re-pushes :release-42   -> sha256:BBB...
11:00  staging still runs old :release-42 (cached); production pulls the new one
~~~

The tag name stays identical while the OCI manifest/index digest changes. `imagePullPolicy: Always` does not fully solve this because it still resolves the tag **at pull time**, and tags can move. Registry tag immutability lowers risk but does not replace digest pinning in release manifests.

### 3.2. Docker image ID is not always the registry digest

Docker's local `Image ID` typically corresponds to the **hash of the image config JSON**, whereas Kubernetes/registries use OCI manifest/index digests to identify distributed artifacts. A multi-platform tag can point to an OCI **index digest**, from which nodes select a platform-specific **manifest digest**. Kubernetes `.status.containerStatuses[*].imageID` uses a format dependent on the container runtime/CRI, not necessarily the root index digest.

### 3.3. Hashes of different objects

| Object | Example | Verification meaning |
|---|---|---|
| Mutable tag | `payments:1.6.2` | Convenient alias that can point to different digests |
| OCI image index digest | `repo@sha256:INDEX` | Hash of raw index bytes listing manifests/platform descriptors |
| OCI image manifest digest | `repo@sha256:MANIFEST` | Hash of raw manifest bytes referencing config/layers |
| OCI config digest | `sha256:CONFIG` | Hash of OCI image config bytes |
| Compressed layer digest | `sha256:LAYER` | Hash of distributed compressed layer blob bytes |
| Rootfs diffID | `sha256:UNCOMPRESSED` | Hash of **uncompressed** layer contents, distinct from compressed blob digest |
| Docker image ID | `sha256:CONFIG` in many workflows | Does not replace OCI registry root index proof |
| `sha256(export.tar)` | Hash of tar bundle file | File-transfer integrity; does not prove OCI graph unchanged |

### 3.4. Digests and formatting

Digests rely on content addressing: changing **one byte** in raw manifest JSON changes the digest (setting aside theoretical hash collisions). Tools that convert OCI media types to Docker schemas or re-compress layers alter the digest even when the app sees an equivalent filesystem. **Behavioral equivalence** never justifies copying an old signature onto a new digest as if the bytes matched.

## 4. OCI index, manifests, and multi-architecture

### 4.1. Minimal structure

~~~mermaid
flowchart TD
  I["OCI Index @ sha256:INDEX"] --> A["linux/amd64 Manifest @ sha256:AMD64"]
  I --> B["linux/arm64 Manifest @ sha256:ARM64"]
  A --> AC["Config amd64"]
  A --> AL["Layer blobs amd64"]
  B --> BC["Config arm64"]
  B --> BL["Layer blobs arm64"]
  S["SBOM / signature / attestations"] -.->|"subject digest references"| I
~~~

A multi-architecture release can use the **index digest as root identity** while recording child manifests/digests per architecture. When ARM/AMD nodes schedule a Pod, they pull the matching child manifest. **Do not treat the diagram as a guarantee** that all signing/SBOM tools default to signing root index vs. children identically; verify actual subject binding.

### 4.2. "Same image digest" in multi-platform releases

When using a root OCI index digest, you must:

1. Verify the destination index digest via raw bytes/descriptor.
2. Verify the list of platform descriptors matches, including `os`, `architecture`, and `variant` where set.
3. Verify child manifests and referenced config/layer blobs exist with matching sizes/hashes.
4. Verify signature/SBOM/provenance artifacts bind to the root or per-platform subjects as required by policy.
5. Test pulling/running on target platform nodes, not just a CI laptop.

### 4.3. What easily causes digest drift?

| Operation | Can preserve root digest? | Risk |
|---|---|---|
| Raw manifest/index+blobs mirror, no rewrite | Yes, if bytes stay identical | Registry/tool compatibility, referrer transfer |
| `docker pull/tag/push` through daemon | **Never assume** | Platform selection, media-type conversion/recompression |
| `skopeo copy` with right multi-arch options | Possible; verify afterward | `--all` may not copy signatures/referrers |
| Rebuild from same Git commit | Not guaranteed | Base image, timestamps, dependencies, toolchain |
| Edit OCI config env/entrypoint | No | Config/manifest digest changes |
| Recompress layer with different algorithm/level | No | Blob digest and manifest bytes change |
| Attach separate OCI referrer | Does not necessarily alter root manifest | Registry artifact discovery/retention still needed |
| Add descriptor into index itself | **Changes root index digest** | Some build/attestation workflows modify the index |

### 4.4. What must provenance pin?

For releases with a root index digest, provenance may carry subjects for the root and/or each platform artifact depending on the workflow. Release records must define **exact** expected digests for each gate; never accept a signature for an amd64 child as proof that arm64 content is signed.

## 5. Build once: the trust chain begins at source

### 5.1. Inputs that must be controlled

Container images can depend on:

- Git repo/commit/tag and protected branches.
- Dockerfile/Containerfile, compiler toolchain, and build arguments.
- Base image **pinned by digest**, never merely `ubuntu:latest`.
- Package manager indexes, package versions, and checksum/lockfiles.
- Remote build scripts, binary downloads, CI plugins, and secrets.
- BuildKit/Buildx/runner version, CPU architecture, and BuildKit cache.
- Build timestamps, locales, and file metadata.

A pipeline that rebuilds in production can pull a newer base image even with an unchanged source commit; that yields a **new release artifact**. Build-once eliminates this entire class of drift.

### 5.2. Signing and provenance are properties of the artifact

CI should record source commit, builder identity, workflow/run ID, materials, build toolchain, artifact root digest, and signatures/provenance. Signatures derive from trusted keys or keyless identities per policy; a signature **does not itself** prove the app has zero vulnerabilities or that the builder was uncompromised.

### 5.3. Placing artifacts in an immutable release record

~~~text
releaseId: REL-EXAMPLE-042
sourceRepo: trusted.example.invalid/org/payments
sourceCommit: <approved commit SHA>
builder: protected-ci-pipeline-id
rootIndexDigest: sha256:<64 hex>
architectures: linux/amd64, linux/arm64
provenanceRef: <signed attestation digest>
sbomRefs: <one or more signed SBOM subjects>
scanReportRef: <scanner/db snapshot and policy result>
signatureRef: <signing identity and verification bundle>
buildTime: <trusted timestamp>
promotionState: candidate
~~~

This is a conceptual format, not a directly parseable SLSA/in-toto/OCI standard. Metadata must be bound via signed attestations/audit records per policy—**never** trust a YAML file simply because it says `approved=true`.

## 6. End-to-end architecture from dev to production

~~~mermaid
flowchart TD
  G["Git approved commit"] --> CI["Protected CI build ONCE"]
  CI --> D["Resolve and lock OCI index digest"]
  D --> SB["SBOM + CVE scan + provenance + signatures"]
  SB --> DV["Dev integration / functional tests"]
  DV --> QA{"Security and quality gate"}
  QA -->|"PASS"| ST["Promote exact digest to staging registry/repo"]
  QA -->|"FAIL"| REJ["Hold, remediate, rebuild new digest"]
  ST --> STT["Staging tests on exact digest"]
  STT --> PR{"Production risk, freshness and approval gate"}
  PR -->|"PASS"| PROD["Copy/promote exact digest to production"]
  PR -->|"FAIL"| REJ
  PROD --> R["Verify destination root and platform digests"]
  R --> GIT["Signed GitOps change pins repo@sha256"]
  GIT --> DEP["Canary / rollout / runtime admission"]
  DEP --> OBS["Post-release telemetry and SLO/CVE monitoring"]
  OBS -->|"Recovery required"| RB["Rollback to prior approved digest"]
~~~

### 6.1. Responsibility boundaries

| Step | Producer | Verifier/approver | Required evidence |
|---|---|---|---|
| Build | CI builder | Supply-chain/security policy | Commit, workflow, image digest, provenance |
| Dev testing | App CI/tests | CI gate | Test outcome bound to digest |
| Stage intake | Artifact promoter | Registry/platform verifier | Destination digest, child manifests, signature refs |
| Staging tests | QA/SRE | Release manager | Integration/performance/security reports |
| Prod promotion | Registry automation | Security/change approvers | Signed promotion decision and trust policy |
| GitOps deployment | GitOps controller | Admission/cluster policy | PR, commit, manifest `repo@digest` |
| Runtime | Kubelet/CRI | SRE/SOC monitoring | Pod UIDs, `imageID`, rollout history, telemetry |

### 6.2. Never rebuild when changing tiers

Dev → staging → prod represents **advancing the trust level of one artifact**, not an invitation to "rebuild source again." Fixing a new CVE, swapping base images, patching dependencies, or editing a Dockerfile requires producing a **new digest**, re-testing, and moving through gates under a new release record.

## 7. Release identity is not a version tag

Every promotion must reference the exact OCI root digest in an immutable release record; tags, commits, or version strings do not replace content identity.

### 7.1. A shared release record

~~~text
releaseId: REL-042
displayVersion: v4.8.2
sourceCommit: <approved commit SHA>
rootIndexDigest: sha256:<64 hex characters>
platforms: linux/amd64, linux/arm64
buildProvenance: signed attestation subject = rootIndexDigest
sbomReferences: signed, subject-matched records
scanDbVersion: <snapshot identifier and scan date>
developmentTestVerdict: PASS / FAIL
stagingTestVerdict: PASS / FAIL
productionApproval: PENDING / APPROVED / REVOKED
lastVerifiedProductionDigest: sha256:<same root digest>
rollbackDigest: sha256:<previous approved artifact>
~~~

This is an illustrative schema, not an OCI/in-toto standard. Multi-image apps require a **component → digest map**; a single digest does not represent the entire system. Approvers must not mutate immutable subject records without revision history/auditing.

### 7.2. Who is authorized to create state?

CI builds publish only candidates and provenance; QA signs test outcomes; Security verifies signatures, SBOMs, and CVEs; release approvers approve targets; automation copies digests; GitOps controllers deploy. If one unchecked principal holds all permissions, approval chains can be bypassed even when using digests.

## 8. Registries and repositories: same digest, different paths

| Model | How promoted | Trade-offs |
|---|---|---|
| Single shared registry | All environments pull same `repo@digest` | Fewer copies, shared availability/trust zone |
| Tiered repositories | Candidate → staging → approved repositories | Clear RBAC; must verify raw digest on copy |
| Regional registries | Mirror OCI graph to stage/prod | Network/credential boundaries; rewrite risk |
| Air-gapped | Export + signed inventory → quarantine → import | Custody, offline verification, DB freshness |

Expected references once **verified**:

~~~text
registry.ci.example.invalid/team/api@sha256:<D>
registry.stage.example.invalid/approved/api@sha256:<D>
registry.prod.example.invalid/approved/api@sha256:<D>
~~~

`<D>` placeholders represent **the exact same real root OCI digest**, not valid command syntax. Digests hash content bytes without hostname or repository path. Still, repository names can affect how signatures/legacy tags are discovered and how permissions apply.

### 8.1. Copying images does not automatically copy evidence

OCI signatures, SBOMs, provenance, and test attestations may be stored as **OCI referrers** or legacy signature tags. Image-graph copy tools do not guarantee transferring all metadata. Inventory evidence pre-copy, transfer per transport/registry support, re-check at destination, and verify subjects/identities.

### 8.2. Tag immutability helps but does not replace digest pinning

Locking tag `release-042` against overwrites aids auditing, yet GitOps/Pods should still pin `repo@sha256:<D>`. Do not rely on tags alone because privileged principals, replication, or uncontrolled rollbacks can still introduce drift.

## 9. Copying while preserving exact OCI digests

~~~bash
# REFERENCE ONLY; do not run directly. SOURCE_DIGEST must be 64 real hex chars.
skopeo --version
skopeo inspect --raw docker://registry.ci.example.invalid/team/api@sha256:SOURCE_DIGEST
skopeo copy --all \
  docker://registry.ci.example.invalid/team/api@sha256:SOURCE_DIGEST \
  docker://registry.stage.example.invalid/approved/api:release-042
skopeo inspect --raw docker://registry.stage.example.invalid/approved/api:release-042
~~~

`skopeo copy --all` copies multi-image/multi-platform manifests when supported by the tool version, yet **does not guarantee signatures/SBOMs/referrers are copied**. Tools/registries can convert OCI → Docker media types, re-compress layers, re-serialize manifests, or drop platforms. Exit code 0 does not prove the destination digest equals the source digest.

### 9.1. Mandatory verification mode

- Resolve the root source manifest/index digest pre-copy, not just the tag name.
- Copy the raw OCI manifest/index graph using a rehearsed mode/tool.
- Resolve **destination root digest from the live target registry**, never guess from source.
- Compare child platform descriptors, configs, layer blobs, sizes, and hashes.
- List/verify signatures, attestations, and subject bindings at destination.
- On digest mismatch: **`HOLD_DIGEST_DRIFT`**; do not promote or deploy.

Docker `pull/tag/push`, `crane`, `oras`, `regctl`, and native registry replication behave differently across versions. Never mix flags across tools. On TLS `x509` errors, fix the CA/trust chain—never use `--tls-verify=false` to bypass registry protection.

## 10. Verifying exact bytes and full OCI graph completeness

### 10.1. Two PASS verdicts that must never be conflated

| Verdict | Requirements | Not yet proven |
|---|---|---|
| `CONTENT_IDENTITY_PASS` | Source/dest root digests match; expected platform descriptors and blobs complete | Trusted build, fresh scan, production approval |
| `RELEASE_PROMOTION_PASS` | Content identity + trusted signatures/provenance, scan freshness, tests, change approval, target policy | Runtime guaranteed error-free |

An index with the right digest yet missing a referenced config/layer blob will still fail Pods with `ImagePullBackOff`. Thus digest comparison alone is **insufficient** without verifying descriptor closure. In multi-arch releases, staging PASS on amd64 does not confirm arm64 children pull/run in production.

### 10.2. Verification record

~~~text
source repository / root media type / root digest:
source platforms / child manifest digests / blob presence:
destination repository / raw root digest:
destination platforms and child manifests:
source == destination root digest?:
all expected blobs retrievable and correct?:
required referrers and signatures verified?:
copy tool/version/options and timestamp:
verifier identity/policy and result:
~~~

### 10.3. Digest drift

| Drift source | Symptom | Decision |
|---|---|---|
| Rebuild | Same commit, different image digest | New release, re-test, re-sign |
| Registry rewrite | Docker schema vs. OCI media type | HOLD; fix transport/restore raw copy |
| Re-compression | Blob digests changed | HOLD; inspect contents and regenerate release if needed |
| Multi-arch loss | Destination retains amd64 only | HOLD; copy full index/platforms |
| Tag race | Tag moved to newer digest during copy | Resolve/copy source `@digest` |
| Registry tampering | Unexpected digest/manifest | Quarantine and security investigation |

The lesson requirement is **same digest**: if policy allows an intentional conversion, record it as a distinct artifact identity, generate mappings/new attestations, re-validate, and approve as a requirement exception. **Never report same-digest PASS when `source != destination`**.

## 11. SBOMs, signatures, and provenance must bind to the exact subject

### 11.1. Four distinct forms of evidence

| Evidence | Question | Verification |
|---|---|---|
| SBOM SPDX/CycloneDX | Which components exist within scanner coverage? | Signed subject digest + generator/schema |
| CVE scan/VEX | Which risks are known at a given DB snapshot? | Subject digest, scanner version, DB age, exception policy |
| SLSA/in-toto provenance | Who built it, from which source/commit, workflow/materials? | Builder identity, signed envelope, subject |
| Cosign/Sigstore or equivalent signature | Which signer vouches for the artifact? | Signature cryptography **and** signer authorization |

A mathematically valid signature from an arbitrary public key is **insufficient**: the key/issuer/identity must be allowlisted for that repository, workflow, and production environment. An `sbom.json` file lacking signed subject-binding cannot prove it describes the deployed digest.

### 11.2. Build provenance differs from promotion attestation

Build provenance describes **how the image was created**. Promotion attestation/approval records **the decision to advance** an existing digest to the target environment—for example:

~~~text
subject: sha256:<same root digest>
sourceTier: staging
targetTier: production
stagingTests: signed evidence references
securityGate: approved scan/policy verdict
approver: authorized-release-principal
changeId: CHANGE-042
decisionTime/expiry: trusted timestamps
signedBy: production promotion authority
~~~

This is conceptual, not a complete JSON/in-toto schema. Never re-sign a build statement to make the production approver look like the builder. Keep roles and authorities separate.

### 11.3. When evidence spans different registries

OCI referrers/legacy signatures may be discovered per repository. Identical root digests across source and destination **do not guarantee** signatures/SBOMs appear automatically at destination. When workflows use detached signature bundles, preserve the bundle and verify offline/internally against the proper key/certificate/identity/policy.

## 12. Vulnerabilities can change risk level even when bytes stay unchanged

### 12.1. Scenario

Image digest `D` scanned PASS at build time and passed staging tests. Three days later, a critical CVE is disclosed in a library inside `D`. The artifact **still has digest D**, yet production promotion may require HOLD under security policy.

### 12.2. Freshness gate

~~~text
Root image digest:
Scanner tool and version:
Vulnerability database provider/snapshot ID and age:
Severity/exploitability/asset exposure:
VEX exceptions with trusted signer and justification:
Latest approved CVE/advisory cut-off:
Risk acceptance owner and expiry:
Production decision: APPROVE / HOLD / REJECT:
~~~

A "0 critical" scan from an old database does not prove an image is currently safe. In air-gapped environments, update DBs through trusted channels and record freshness uncertainty explicitly.

### 12.3. Right-way remediation

When a CVE requires fixing, **build a new digest** with base/dependency patches, generate new SBOM/provenance/signatures, and run tests and promotion gates from the start. Never `exec` into a production Pod to install packages and claim runtime still matches an immutable OCI release.

## 13. Separating permissions across CI, promotion, registry, and GitOps

~~~text
CI builder -> push candidate artifacts + build provenance
QA/SRE -> signed test evidence, read candidate/stage
Security verifier -> validate signatures/SBOM/CVE/policy, issue verdict
Artifact promoter -> copy only approved digest to target registry
Release approver -> sign environment-specific decision
GitOps controller -> reconcile approved manifests only
Node credential -> pull approved repository, no push
Application Pod -> runtime workload; no CI key or registry admin
Auditor -> read immutable releases, approvals, telemetry
~~~

Never share a single registry-admin account across all stages, never bake CI signing keys into images/ConfigMaps, and never let developers add a `verified=true` label to bypass admission. Permissions over Kubernetes workloads, registry repositories, and signing trust policies are distinct attack surfaces.

## 14. Different configurations, unchanged image

### 14.1. Two principles

1. **Immutable app artifact:** entrypoint, executables, libraries, and OCI config/layers/index of the release never change across environments.
2. **Versioned/approved environment configuration:** ConfigMaps, Secrets, resource limits, ServiceAccounts, DNS, ingress, network policies, and endpoints may differ, yet must remain auditable.

| Attribute | Should it differ between staging/prod? | Method |
|---|---|---|
| OCI image root digest | **No** for the same release | Pin `repo@sha256:D` |
| Replicas, HPA, PDB | Yes | K8s overlays/Helm values/GitOps |
| DB hostname, feature gates | Conditionally | Separate ConfigMap/Secret, schema review |
| Registry hostname | Yes | Mirror **same raw digest**, verify |
| ServiceAccount/RBAC | Yes, production usually tighter | Dedicated SA, minimal roles |
| CPU/memory requests/limits | Yes | Resource governance; performance tests |
| NetworkPolicy/Ingress/TLS | Yes | Environment-specific network/security manifests |
| Application binary, OS packages | **No** | Rebuild a new release if changes are needed |
| Secrets/private keys | **Must be separate** | Secret manager/KMS; never bake into image |

### 14.2. App behavior can still differ

Preserving the digest does not guarantee identical application behavior when feature flags, external dependencies, database schema versions, or production traffic volumes differ. Promotion tests must validate **target-environment assumptions** rather than declaring "staging passed so everything is guaranteed OK."

### 14.3. Never pass credentials via Dockerfile build args

`ARG`/`ENV` in Dockerfiles or build logs can leak secrets through OCI history/layers/metadata and create per-environment builds. Use runtime secret injection with proper scoping, TTLs, TLS, and rollback strategies. Never commit plaintext Secrets to a GitOps repo.

## 15. GitOps: promoting by PR instead of rebuilding

### 15.1. Per-environment desired state

A GitOps repository may hold `environments/dev`, `environments/staging`, `environments/prod`, and a release lock file. A promotion PR updates only the reference from old digest to approved digest (plus independently reviewed config changes where required). Never put "build image" inside a production deployment job.

### 15.2. Illustrative Deployment template

~~~yaml
# TEMPLATE — do not apply verbatim; digest and registry do not exist.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments
  labels:
    app.kubernetes.io/name: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      serviceAccountName: payments-sa
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.prod.example.invalid/team/payments@sha256:VERIFIED_64_HEX_DIGEST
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
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          env:
            - name: API_MODE
              valueFrom:
                configMapKeyRef:
                  name: payments-settings
                  key: mode
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 128Mi
~~~

`VERIFIED_64_HEX_DIGEST` is an intentionally **invalid** placeholder; namespace, ServiceAccount, registry, ConfigMap, and readiness probes remain unverified. `automountServiceAccountToken: false` fits apps needing no API token; if needed, design projected tokens with proper audiences/RBAC. `IfNotPresent` is a conditional caching choice, not a substitute for digest trust. Use `Always` if operational policy requires registry pull/resolution; the digest remains an immutable reference.

### 15.3. Behavior of GitOps controllers

Flux/Argo CD or other reconcilers enforce desired state; they do not perform every supply-chain check by themselves. If an approved Git commit contains a mutable tag, the controller will deploy that tag. Admission must enforce image refs/evidence per target policy.

## 16. Kustomize and Helm: pinning digests in the right places

### 16.1. Kustomize (conceptual example)

~~~yaml
# Kustomization illustration; verify supported syntax in installed version.
resources:
  - deployment.yaml
images:
  - name: registry.ci.example.invalid/team/payments
    newName: registry.prod.example.invalid/team/payments
    digest: sha256:VERIFIED_64_HEX_DIGEST
~~~

Kustomize `images[].digest` support depends on version; test rendered manifests and verify final images across all containers. If the source Deployment image name does not match `images[].name`, rewriting will silently skip it. This is not a ready-to-run command.

### 16.2. Helm values

~~~yaml
# Values are chart-specific; no universal Helm field semantics.
image:
  repository: registry.prod.example.invalid/team/payments
  digest: sha256:VERIFIED_64_HEX_DIGEST
  tag: ""
~~~

Helm does not standardize `image.repository`/`digest` structures: chart templates must concatenate `repository@digest` accurately. Verify via `helm template` in an authorized lab with an approved chart; prevent `latest` tags from overriding or blocking digest fields.

### 16.3. Rendered manifests are the review target

CI/GitOps policies should inspect image refs across **`initContainers`, `containers`, and `ephemeralContainers` (where applicable)** after all mutations/templating. Never inspect `values.yaml` alone and assume no tags remain. Mutating webhooks can also alter image refs; final admission must inspect the effective object.

## 17. Admission: forcing production to use approved digests only

### 17.1. Rule groups

~~~yaml
# CONCEPTUAL POLICY DESIGN, NOT a real Kubernetes API resource.
productionImagePolicy:
  approvedRegistries: [registry.prod.example.invalid]
  requireRepoDigestSyntax: true
  requireVerifiedPromotionRecord: true
  requireTrustedImageSigner: true
  requireApprovedSourceBuilderAndCommit: true
  requireCurrentVulnerabilityVerdict: true
  rejectUnknownSubjects: true
  rejectMutableTagOnlyReferences: true
  protectInitAndEphemeralContainerImages: true
  failClosedOnVerificationError: true
~~~

Admission can be implemented with an appropriate policy engine (Kyverno, OPA/Gatekeeper, ValidatingAdmissionPolicy with matching checks, custom webhooks...). **Do not** assume every engine includes built-in signature/referrer verification. Review versions, registry access, trust roots, caching, timeout/failure policies, and policy modification permissions.

### 17.2. Signing verdict and promotion approval differ

An image validly signed by a builder without release-manager production approval must still be denied. An image approved for staging does not automatically carry production approval. Promotion gates must bind `digest + target environment + expiry/constraints`.

### 17.3. Never trust developer-set annotations

`metadata.annotations: verified=true` can be set by anyone permitted to patch workloads. If annotations carry metadata, require signed/trusted producers and independent policies; never treat client-owned boolean strings as cryptographic truth.

## 18. Distinguishing desired configuration from running images

### 18.1. Four data sources

| Source | What it observes | Limitation |
|---|---|---|
| GitOps release lock | Approved/committed digest | Does not prove cluster reconciled |
| Deployment/PodSpec | `spec.template.spec.containers[].image` / `spec.containers[].image` | Does not prove Pod pulled/ran it |
| Pod `containerStatuses[].imageID` | Runtime-reported reference/ID of running image | CRI-dependent format; not necessarily root OCI index |
| Internal registry manifest/index | Existing artifact bytes and descriptors | Does not prove Pods run that digest |

When investigating drift, cross-check all four. Deployment revision numbers or chart versions do not replace image content identity.

### 18.2. Read-only Kubernetes example

~~~bash
# Run only on an authorized lab cluster and namespace.
kubectl config current-context
kubectl -n training get deployment payments-api \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{" "}{.image}{"\n"}{end}'

kubectl -n training get pods -l app=payments-api -o wide
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" "}{.image}{" "}{.imageID}{"\n"}{end}'
~~~

Pod status `Running` does not prove image signers/attestations are valid, and `imageID` sometimes reflects a child platform manifest or config identifier. Verifying the root index requires combining registry/CRI metadata and release records—not merely comparing two `imageID` strings.

### 18.3. Guarding against accidental post-admission changes

Kubernetes `imagePullPolicy`, node caches, and registry availability determine pull behavior. Digest pinning eliminates tag races, yet nodes still require exact content availability and pull credentials. Containers also have writable layers/runtime state; "same image" **does not mean identical filesystem state, environment variables, or database contents**.

## 19. Controller lifecycle and rollout strategies

### 19.1. Deployment rolling updates

When GitOps updates the digest, Kubernetes creates a new ReplicaSet/template. `maxSurge`, `maxUnavailable`, readiness/health probes, resource quotas, image pull times, and related PDBs determine availability. Even with the right pinned digest, missing Secrets/ConfigMaps or incompatible APIs can keep Pods unready.

### 19.2. Canary on the exact same digest

Canaries do not require rebuilding image `D`: canary and prod deployments share `D` while receiving different traffic splits, scale, and exposure. Compare error rates, p95/p99 latency, CPU/memory, crash loops, business transactions, and security telemetry.

### 19.3. Blue-green

Blue keeps previously approved digest `D0`; green deploys stage/production-approved `D1`. Switch routes in controlled steps after health tests; still plan session draining, DB compatibility, persistent data, and rollback strategies. **Never** confuse blue-green with two tags pointing to unverified images.

### 19.4. Rollout verification

~~~text
change ID / approver:
expected digest D1:
source and destination registry digest verified:
rollout strategy and expected replica counts:
Pod spec images and imageIDs:
startup/readiness and SLO metrics:
runtime security policy results:
time and conditions to rollback to D0:
~~~

Passing health probes serves as operational evidence, not a supply-chain signature.

## 20. Stateful systems and schema migrations

### 20.1. Same image digest, yet data changes

Release D1 running a DB migration can alter the schema. Rolling back the image to D0 may **fail to roll back the database** or break compatibility. Therefore, release rollback is more than swapping image digests: plan expand/contract schemas, data backups, migration ownership, forward/backward compatibility, and tests.

### 20.2. Migration categories

- **Backward-compatible expand:** adds columns/tables/indexes compatible with both D0 and D1; generally supports gradual traffic shifts.
- **Data-transforming migration:** requires idempotency, checkpoints, and backups; may lose clean rollback capability.
- **Destructive contract:** drops/renames columns or breaks schema compatibility; requires multi-release planning or restricts rollback.

### 20.3. Practical promotion criteria

Staging tests on D1 with synthetic data cannot prove compatibility with every production state. Production approval may require DB migration rehearsals, data-loss risk assessments, restore tests, and feature-toggle strategies. **Never rebuild D1** to alter migration logic; fix logic to create D2 and pass through all gates.

## 21. Proper rollback: re-selecting a known-good digest

### 21.1. A rollback record

~~~text
Current production D1: sha256:<64hex>
Previous approved D0: sha256:<64hex>
Reason: error rate / incident / policy failure
Known-good status of D0 at current time:
CVE, signer revocation, approval expiry re-evaluated:
DB/schema backward compatibility:
Registry retained root and child blobs:
GitOps PR/change and approver:
Traffic/replica/SLO verification:
~~~

### 21.2. Never rely on an unverified `previous` tag

If `payments:previous` was overwritten or revoked, rolling back runs the wrong artifact. Use exact digest D0 from signed history and ensure registry retention preserves its graph/referrers.

### 21.3. Rollback is not a remediation for every CVE

Reverting to an old image can reintroduce previously patched CVEs. Evaluate D0's current security posture—especially during vulnerability or credential-leak incidents. Sometimes the safer choice is a forward-fix D2 or temporary traffic throttling rather than reverting to D0 automatically.

## 22. Resources, availability, and performance differ across environments

### 22.1. Artifact invariants do not guarantee SLO invariants

Staging might run one replica under light load with 2 CPU cores; production serves multiple tenants with HPA and PVC I/O. The same image D1 can pass staging yet fail under production concurrency or memory pressure. Promotion must test representative workloads and deployment constraints rather than promising "same digest means identical performance."

### 22.2. Metrics to monitor

| Phase | Metrics | Why |
|---|---|---|
| Pull/startup | Pull latency, image size, startup/Ready, registry 401/403 | Multi-arch/registry/credentials |
| Health | `CrashLoopBackOff`, readiness failures, `OOMKilled` | Config/resource mismatch |
| Business | Success rate, queue backlog, transaction latency | User impact |
| Security | Unexpected syscalls/privilege escalations, network/identity anomalies | Runtime posture |
| Deployment | desired/updated/ready/available replicas, rollout time | Availability/rollback |
| Supply chain | Missing signatures/SBOMs, CVE DB age, promotion drift | Evidence/policy freshness |

There are no fixed universal Prometheus metric names for this table; implement telemetry using your organization's tooling.

### 22.3. Controlled recovery

Place health gates on canaries and staged rollouts. When thresholds fail, halt traffic expansion and decide rollback vs. forward-fix based on data and security risk. Never disable admission or switch to mutable tags merely because registry pulls are slow.

## 23. When adding sidecars and init containers

### 23.1. One release can consist of multiple images

A Pod may run app image D1, init migration image M1, sidecar proxy S1, and telemetry agent T1. Promote each image by its own subject digest; release records should maintain a **component digest map** with overall approval/audit. Never call an entire Pod "same digest" if a sidecar updates via mutable tags.

~~~text
payments-api: sha256:<D1>
db-migrate-init: sha256:<M1>
service-mesh-proxy: sha256:<S1>
logging-sidecar: sha256:<T1>
base-node-system-images: governed separately by Platform
~~~

### 23.2. Sidecar injection

Mutating admission webhooks can inject sidecar images after CI renders a Deployment. Final policies must inspect the **effective PodSpec** post-mutation and verify injected images/provenance against approvals. Never assume app image D1 defines the entire Pod's runtime supply chain.

### 23.3. Ephemeral debug containers

Users authorized to update `pods/ephemeralcontainers` can attach different debug images. That is a distinct surface for image authorization policy; enforce RBAC, signer/digest rules, and auditing. Never grant broad debug permissions just to "check digests."

## 24. Clusters with mixed architectures and registry replication

### 24.1. Where platforms diverge

Dev amd64 nodes run image index D1; production includes arm64. Root index D1 remains identical, yet the arm64 child may be untested or missing blobs. Require platform smoke tests and signature/scan coverage per **each child image** per policy.

### 24.2. Retention and garbage collection

Registries may purge blobs no longer referenced by tags, breaking pulls even though release records cite the root digest. Ensure retention pins approved release and rollback digests, config/layer blobs, signatures/referrers, and SBOMs/provenance alongside backups. Test restores and GC rules for your registry version.

### 24.3. Cross-region distribution

Replication/mirroring across regions is eventually consistent; GitOps deploying ahead of registry sync can hit `manifest unknown`. Deployment gates should confirm destination digests and blobs **are present** in target regions before rolling out, rather than trusting only that a CI mirror job succeeded.

## 25. Difference between digest integrity and trust/authorization

### 25.1. Verification steps

~~~text
Digest mathematical match
  -> OCI graph complete
  -> Trusted image signature
  -> Authorized signer/build workflow
  -> SBOM/provenance exact subject
  -> Vulnerability policy freshness
  -> Staging test result bound to digest
  -> Production approval for same digest
  -> Actual production registry + Pod image ref verified
~~~

An attacker can build a malicious image with a completely valid SHA-256; hashes carry no origin semantics. Likewise, an image may be **signed by CI** from a hijacked build workflow; protect CI identities, repo permissions, provenance, and signing workflows.

### 25.2. Revoking signers and images

Upon signing key/CI compromise, update denylists/revocations and audit all promoted subject digests, running Pods, release approvals, and downstream credentials—do not just block future promotions. Quarantine and rebuild trusted releases as required.

### 25.3. Time-bound approvals

Production approvals carry expiries, environment scopes, and policy versions. If a new CVE crosses thresholds, digest D1 can lose deployment authorization even though its bytes did not change. That is an **authorization change**, not digest drift.

## 26. Failure runbook: staging passes, yet production digest differs

### 26.1. Symptoms

Staging stores `sha256:D1`; production registry returns `sha256:D2` after a mirror job. The GitOps PR expects D1. Some production nodes run arm64.

### 26.2. Actions

1. **HOLD production rollout** and lock release record D1 under change control.
2. Verify source/stage/prod root index media types/digests via registry APIs or approved tools.
3. Inventory child manifests, platform descriptors, and missing blobs; distinguish media rewrites, tag races, or malicious modifications.
4. Inspect tool/version/options, registry signature/referrer compatibility, and mirror logs.
5. Never change GitOps expected D1 to D2 just to make the pipeline green without approval/re-evaluation.
6. Re-copy using a byte-preserving graph transfer where possible; verify D1 and all referenced blobs exist in prod.
7. If preservation is impossible, treat D2 as a new artifact identity and rerun full tests/signing/provenance/policies rather than claiming same digest.
8. Open the deployment gate only after destination/approval checks PASS.

### 26.3. What to avoid

Never accept `:release` tags without comparing digests, enable insecure TLS, wipe registry logs, edit old signatures, or ignore missing platforms just because one amd64 canary node became Ready.

## 27. Remediation runbook when a CVE emerges before production

### 27.1. Inputs

Image `D1` passed staging with valid SBOM and signature. A new security advisory discloses a critical CVE with active exploitation in a base OS/package. The release manager proposes proceeding because the digest is still D1.

### 27.2. Resolution steps

1. Identify package/component version, SBOM coverage, image subject D1, timestamps, and scanner DB version.
2. Assess exploitability, service exposure, severity, policy SLA, and any valid VEX.
3. If risk exceeds gate thresholds, **HOLD D1 production approval**; never patch images inside the cluster.
4. Open a remediation change in Dockerfile/dependencies/base image and rebuild as **D2** in a protected CI workflow.
5. Generate SBOM/provenance/signatures/reports **bound to D2**.
6. Run unit/integration/security tests on D2 and promote D2 `dev → staging → prod` through the pipeline.
7. Create a new promotion record; update the GitOps PR from approved D1 (or D0) to D2.
8. Monitor rollout/SLOs and verify runtime images.

### 27.3. Conditional risk acceptance

If business requests an exception, Security must define compensating controls, expiry, approval signatures, and scope by digest/environment. Never declare D1 safe merely because an offline CVE DB lags behind.

## 28. Responding to registry or signing infrastructure compromise

### 28.1. Unexplained registry drift

Freeze push/promote permissions per incident response; preserve source/destination manifest bytes, audit logs, and registry access tokens with chain of custody. Audit release IDs sharing the affected repository/identity. Never delete logs/blobs before forensic review or attempt recovery via `docker push --force`.

### 28.2. Compromised CI signer

Update revocations/denylists and provenance policies per trust governance; review image releases signed during the exposure window, compare source commits/build workflows, and redeploy from trusted builders as needed. **Retain old digests** in audits while marking approvals revoked; never rewrite historical metadata.

### 28.3. Exposed production credentials

Image D1 may hold the exact right digest while runtime ServiceAccount/cloud API tokens leaked. Rotate/revoke credentials at the provider, audit downstream sessions and RBAC, and apply network containment if needed. **Same-digest promotion does not replace incident response** and does not guarantee runtime Pod safety.

## 29. Measuring promotion pipeline reliability

### 29.1. Operational signals

| Metric | Goal |
|---|---|
| % releases sharing verified root digest across dev/stage/prod | Catch rebuilds/drift |
| % images with subject-bound SBOM/provenance/signatures | Supply-chain coverage |
| % image/sidecar refs pinned by digest in effective PodSpec | Prevent tag-only creep |
| Promotion failures due to missing blobs/referrers/platforms | Registry transfer fidelity |
| Lead time from CVE advisory to D2 release and deploy | Remediation SLA |
| Time-to-Ready and canary error budget | Availability assurance |
| Registry retention of rollback digests | Rollback readiness |
| Admission denials for untrusted signers/expired approvals | Governance verification |
| Unauthorized image/policy changes | Drift/bypass detection |

Metric names in the table are **conceptual**, not out-of-the-box Prometheus standard names; implement telemetry per your platform tools/versions.

### 29.2. Tamper-evident evidence

For every release, retain an audit trail spanning build/scan/sign outcomes, destination digest verification, approvers, GitOps commits, Kubernetes admission, and rollout observations. Never retain only a CI console message saying `All green`.

## 30. Scope and safety rules for labs

Labs A–H are **Python standard-library simulations** running no real Docker/Kubernetes/registries. Lab I checks deployment YAML using synthetic data; Lab J inspects Kubernetes metadata **read-only** if authorized; Lab K is an **optional** server-side dry-run in a lab namespace; Lab L is an incident tabletop. Learners do not need private registry credentials, production kubeconfigs, `cluster-admin`, or signing keys.

**Do not do the following:**

- Do not rebuild/push/overwrite production images or tags.
- Do not run `kubectl set image`, `kubectl rollout undo`, or `helm upgrade` against production.
- Do not create/edit real registry admin tokens, trust roots, or admission policies.
- Do not disable TLS/Sigstore verification or edit release records to force a digest PASS.
- Do not download real OCI blobs/Secret contents/customer data onto personal machines.
- Do not delete registry blobs, run garbage collection, or drain nodes to test rollbacks.
- Do not run pipelines from unapproved commits/URLs.
- Do not use Python fixtures to claim a real cryptographic signature was verified.

Each exercise reports `PASS` / `FAIL` / `NOT_EXECUTED` explicitly alongside **what was checked** and **what was not checked**. Without a Kubernetes lab environment, mark Labs J/K `NOT_EXECUTED` rather than requesting `cluster-admin`.

## 31. Lab A — SHA-256 and identity of synthetic bytes

### 31.1. Objective

Observe that identical raw manifest bytes yield identical SHA-256 digests, while changing a single byte yields a different digest. **Do not** pull images or contact registries. This demonstrates byte-level hashing only, not signer authentication.

~~~python
from hashlib import sha256

source_manifest = b'{"schemaVersion":2,"config":"fixture-A"}'
destination_copy = bytes(source_manifest)
destination_mutated = b'{"schemaVersion":2,"config":"fixture-B"}'

def digest(data):
    return "sha256:" + sha256(data).hexdigest()

source_digest = digest(source_manifest)
copy_digest = digest(destination_copy)
mutated_digest = digest(destination_mutated)

assert source_digest == copy_digest
assert source_digest != mutated_digest
assert len(source_digest.split(":")[1]) == 64
print("LAB_A_PASS_BYTE_IDENTITY_FIXTURE")
~~~

### 31.2. Takeaways

Raw JSON whitespace and key order are bytes: two manifests with identical semantics serialized with different spacing or key ordering change the digest. Never parse and re-serialize JSON before comparing OCI registry digests; compare raw manifest bytes/OCI descriptors using approved tools.

### 31.3. Limitations

Sample JSON is not a valid OCI manifest; this hash is purely simulated. Expected digests are computed locally without signers/trust roots, registries, or live images; an adversary can craft a malicious image with a valid SHA-256.

## 32. Lab B — Comparing source/staging/prod digests and detecting drift

### 32.1. Objective

Enforce a strict gate: **PASS only if every environment's root digest equals the expected digest**. Values are fixtures, not signed images.

~~~python
expected = "sha256:" + "a" * 64
release = {
    "id": "REL-042",
    "subject": expected,
    "targets": {
        "development": expected,
        "staging": expected,
        "production": expected,
    },
}

def check_identity(record):
    subject = record["subject"]
    results = {}
    for environment, actual in record["targets"].items():
        results[environment] = (
            "PASS_SAME_DIGEST_FIXTURE"
            if actual == subject
            else "HOLD_DIGEST_DRIFT"
        )
    return results

assert all(v == "PASS_SAME_DIGEST_FIXTURE"
           for v in check_identity(release).values())

drifted = {
    **release,
    "targets": {**release["targets"], "production": "sha256:" + "b" * 64},
}
assert check_identity(drifted)["production"] == "HOLD_DIGEST_DRIFT"
assert check_identity(drifted)["staging"] == "PASS_SAME_DIGEST_FIXTURE"
print("LAB_B_PASS_CROSS_ENVIRONMENT_IDENTITY")
~~~

### 32.2. Analysis

Never pass tag names into the gate instead of digests. `PASS_SAME_DIGEST_FIXTURE` shows only string equality against `expected`; real pipelines must **resolve digests reliably** from each registry and inspect raw manifests/indexes + blobs. A valid 64-hex hash string does not prove an artifact exists.

### 32.3. Exercise

If staging and production share the exact same root digest while staging uses `repo/stage` and prod uses `repo/prod`, does that violate "same digest"? **No, provided raw root manifest/index bytes and graph match**; registry hostnames/paths lie outside the digest. However, signature/referrer discovery and authorization must be verified separately.

## 33. Lab C — Synthetic OCI index and platform closure

### 33.1. Objective

Simulate a root index referencing two child manifests and detect a missing arm64 blob. No real OCI image built.

~~~python
from hashlib import sha256
import json

def raw_json(data):
    return json.dumps(data, separators=(",", ":"), sort_keys=True).encode()

blobs = {}

def store(payload):
    identity = "sha256:" + sha256(payload).hexdigest()
    blobs[identity] = payload
    return {"digest": identity, "size": len(payload)}

platforms = {}
for arch in ("amd64", "arm64"):
    config = store(raw_json({"architecture": arch, "os": "linux"}))
    layer = store(("fixture-layer-" + arch).encode())
    manifest = raw_json({"config": config, "layers": [layer]})
    desc = store(manifest)
    platforms["linux/" + arch] = desc

index = raw_json({"manifests": [
    {"platform": platform, **desc}
    for platform, desc in sorted(platforms.items())
]})
root = store(index)

def valid_blob(desc):
    payload = blobs.get(desc["digest"])
    return (payload is not None
            and len(payload) == desc["size"]
            and "sha256:" + sha256(payload).hexdigest() == desc["digest"])

assert valid_blob(root)
assert all(valid_blob(d) for d in platforms.values())
assert set(platforms) == {"linux/amd64", "linux/arm64"}

missing = platforms["linux/arm64"]["digest"]
backup = blobs.pop(missing)
assert not valid_blob(platforms["linux/arm64"])
blobs[missing] = backup
print("LAB_C_PASS_SYNTHETIC_GRAPH_CLOSURE")
~~~

### 33.2. Notes

This script illustrates **content-addressed references**, not an OCI spec parser: it omits `schemaVersion`, media types, platform variants, and real layer formats. Production requires tested OCI-aware tooling to verify root index, child manifests, configs, and layers; a matching root digest can still suffer from missing blobs.

## 34. Lab D — Signer authorization and promotion decision

### 34.1. Objective

Distinguish **valid signature** from **authorized signer** and **approved target environment**. The lab uses boolean/verifier verdicts **assumed to originate from a trusted system** rather than verifying real digital signatures.

~~~python
policy = {
    "expectedSubject": "sha256:" + "a" * 64,
    "allowedBuilder": "protected-ci",
    "allowedSigner": "APPROVED-KEY-FINGERPRINT-FIXTURE",
    "target": "production",
}

verdict = {
    "cryptographicSignatureVerified": True,  # MOCK result
    "subject": "sha256:" + "a" * 64,
    "builder": "protected-ci",
    "signer": "APPROVED-KEY-FINGERPRINT-FIXTURE",
    "target": "production",
    "promotionApproved": True,  # MOCK, not from client YAML
}

def policy_findings(rule, result):
    reasons = []
    if result["cryptographicSignatureVerified"] is not True:
        reasons.append("SIGNATURE_UNVERIFIED")
    if result["subject"] != rule["expectedSubject"]:
        reasons.append("SUBJECT_MISMATCH")
    if result["builder"] != rule["allowedBuilder"]:
        reasons.append("BUILDER_UNAUTHORIZED")
    if result["signer"] != rule["allowedSigner"]:
        reasons.append("SIGNER_UNAUTHORIZED")
    if result["target"] != rule["target"]:
        reasons.append("WRONG_ENVIRONMENT")
    if result["promotionApproved"] is not True:
        reasons.append("NO_PROMOTION_APPROVAL")
    return reasons

assert policy_findings(policy, verdict) == []
assert "SIGNER_UNAUTHORIZED" in policy_findings(
    policy, {**verdict, "signer": "UNKNOWN"})
assert "NO_PROMOTION_APPROVAL" in policy_findings(
    policy, {**verdict, "promotionApproved": False})
assert "SUBJECT_MISMATCH" in policy_findings(
    policy, {**verdict, "subject": "sha256:" + "b" * 64})
print("LAB_D_PASS_POLICY_REASONING_NOT_SIGNATURE_VERIFICATION")
~~~

### 34.2. Simulation boundary

If a system trusts user-editable `cryptographicSignatureVerified: true` or `promotionApproved: true` inside a manifest, that is a critical authorization flaw. Real verdicts must come from trusted verifier/approval services over authenticated, audited channels—never from client-controlled labels/annotations.

## 35. Lab E — CVE DB freshness during promotion

### 35.1. Objective

Demonstrate that artifact D1 retains an unchanged digest yet scan evidence from an old DB is insufficient for production approval. Uses synthetic UTC timestamps and **performs no real CVE scan**.

~~~python
from datetime import datetime, timezone, timedelta

review_time = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
max_age = timedelta(days=7)  # example only, organization-specific

scans = [
    {"id": "new-db", "dbTime": review_time - timedelta(days=2),
     "signatureTrusted": True, "openCritical": 0},
    {"id": "stale-db", "dbTime": review_time - timedelta(days=30),
     "signatureTrusted": True, "openCritical": 0},
    {"id": "critical", "dbTime": review_time - timedelta(days=1),
     "signatureTrusted": True, "openCritical": 1},
]

def gate(scan):
    if scan["signatureTrusted"] is not True:
        return "HOLD_UNTRUSTED_SCAN"
    age = review_time - scan["dbTime"]
    if age < timedelta(0):
        return "HOLD_CLOCK_OR_TIMESTAMP_REVIEW"
    if age > max_age:
        return "HOLD_STALE_DB"
    if scan["openCritical"] > 0:
        return "HOLD_CRITICAL_FINDING"
    return "PASS_SCAN_POLICY_FIXTURE_ONLY"

results = {s["id"]: gate(s) for s in scans}
assert results == {
    "new-db": "PASS_SCAN_POLICY_FIXTURE_ONLY",
    "stale-db": "HOLD_STALE_DB",
    "critical": "HOLD_CRITICAL_FINDING",
}
print("LAB_E_PASS_FRESHNESS_AND_RISK_GATES", results)
~~~

### 35.2. Limitations

`max_age=7 days` is a learning threshold, **not a universal standard**. `openCritical=0` does not prove zero risk due to scanner coverage, false negatives, source-code flaws, zero-days, and advisory delays. Real systems verify DB snapshot/source, SBOM, exploitability/VEX, and policies/clocks. CVE exceptions require reviewers and expiries.

## 36. Lab F — Promotion state machine must fail closed

### 36.1. Objective

Practice designing release progression: a FAIL/HOLD step cannot "jump straight" to production. The model manages state dictionaries only and grants no registry or deployment access.

~~~python
STATES = ("BUILT", "DEV_VERIFIED", "STAGE_APPROVED",
          "PRODUCTION_APPROVED", "DEPLOYED")
PROMOTION_GATES = {
    "DEV_VERIFIED": ("buildSignature", "unitTests"),
    "STAGE_APPROVED": ("sameDigestAtStage", "stageTests", "sbomMatches"),
    "PRODUCTION_APPROVED": (
        "sameDigestAtProd", "freshCveVerdict", "releaseApproval"),
    "DEPLOYED": ("admissionPassed", "healthyRollout"),
}

def promote(current, target, checks):
    if current not in STATES or target not in STATES:
        return "HOLD_UNKNOWN_STATE"
    if STATES.index(target) != STATES.index(current) + 1:
        return "HOLD_INVALID_TRANSITION"
    if not all(checks.get(name) is True
               for name in PROMOTION_GATES[target]):
        return "HOLD_MANDATORY_GATE"
    return target

all_checks = {key: True
              for requirements in PROMOTION_GATES.values()
              for key in requirements}
assert promote("BUILT", "DEV_VERIFIED", all_checks) == "DEV_VERIFIED"
assert promote("BUILT", "PRODUCTION_APPROVED", all_checks) == (
    "HOLD_INVALID_TRANSITION")
assert promote("STAGE_APPROVED", "PRODUCTION_APPROVED",
               {**all_checks, "sameDigestAtProd": False}) == (
    "HOLD_MANDATORY_GATE")
assert promote("STAGE_APPROVED", "PRODUCTION_APPROVED", all_checks) == (
    "PRODUCTION_APPROVED")
print("LAB_F_PASS_FAIL_CLOSED_STATE_MACHINE")
~~~

### 36.2. Limitations

This model omits concurrency, signed approvals, expiries, rollback states, and DB transactions. Real CI/CD requires atomic release locks, idempotent promotion, concurrency controls, and auditing—never accepting `checks=True` from clients. To patch an artifact after a gate, create a new release instead of rewriting state history.

## 37. Lab G — One digest, two environment configurations

### 37.1. Objective

Distinguish **same artifact** from **different runtime config**. Lab creates no Kubernetes resources and writes no Secrets.

~~~python
image = "sha256:" + "a" * 64
envs = {
    "staging": {
        "imageDigest": image,
        "replicas": 1,
        "dbHost": "staging-db.internal",
        "serviceAccount": "payments-staging",
        "configVersion": "config-stage-v4",
    },
    "production": {
        "imageDigest": image,
        "replicas": 5,
        "dbHost": "prod-db.internal",
        "serviceAccount": "payments-prod",
        "configVersion": "config-prod-v8",
    },
}

assert envs["staging"]["imageDigest"] == envs["production"]["imageDigest"]
assert envs["staging"]["replicas"] != envs["production"]["replicas"]
assert envs["staging"]["dbHost"] != envs["production"]["dbHost"]
assert envs["staging"]["serviceAccount"] != envs["production"]["serviceAccount"]

# Misconfiguration: image digest has changed while moving environments.
broken = {**envs["production"], "imageDigest": "sha256:" + "b" * 64}
assert broken["imageDigest"] != envs["staging"]["imageDigest"]
print("LAB_G_PASS_ARTIFACT_VS_CONFIGURATION")
~~~

### 37.2. Discussion

In real environments, per-environment values live in ConfigMaps/Secrets, resource policies, and external dependencies. **Never** bake DB passwords or production certificates into images. Secret names/versions/rotations also affect runtime behavior, so configurations must be tested and approved separately.

### 37.3. Avoid over-claiming

This code only compares provided digest strings; it does not verify registries, API authorization, config schemas, network connectivity, or DB migrations. An app sharing the exact same digest can still exhibit different bugs under different feature flags.

## 38. Lab H — Digest-based rollback and current policy

### 38.1. Objective

Recognize that rolling back to D0 is valid only if D0 remains in the registry, holds valid approval, and **has not been revoked or flagged known-unsafe** at rollback time.

~~~python
releases = {
    "D0": {"digest": "sha256:" + "0" * 64,
           "approved": True, "revoked": False,
           "registryGraphAvailable": True, "schemaCompatible": True},
    "D1": {"digest": "sha256:" + "1" * 64,
           "approved": True, "revoked": True,
           "registryGraphAvailable": True, "schemaCompatible": True},
    "DOLD": {"digest": "sha256:" + "2" * 64,
             "approved": True, "revoked": False,
             "registryGraphAvailable": False, "schemaCompatible": False},
}

def rollback_gate(item):
    if item["approved"] is not True or item["revoked"] is True:
        return "HOLD_UNAUTHORIZED_OR_REVOKED"
    if item["registryGraphAvailable"] is not True:
        return "HOLD_MISSING_IMAGE_BLOBS"
    if item["schemaCompatible"] is not True:
        return "HOLD_SCHEMA_RISK"
    return "PASS_ROLLBACK_PRECONDITIONS_FIXTURE"

assert rollback_gate(releases["D0"]) == "PASS_ROLLBACK_PRECONDITIONS_FIXTURE"
assert rollback_gate(releases["D1"]) == "HOLD_UNAUTHORIZED_OR_REVOKED"
assert rollback_gate(releases["DOLD"]) == "HOLD_MISSING_IMAGE_BLOBS"
print("LAB_H_PASS_ROLLBACK_POLICY")
~~~

### 38.2. Limitations

`approved`/`revoked` are synthetic booleans and do not replace a trusted approval service. Kubernetes rollbacks may not revert ConfigMaps, Secrets, PVC data, DB migrations, or user sessions. Use GitOps changes/approvals with exact D0 digests and verify readiness/SLOs post-rollback.

## 39. Lab I — Static release map checking images and init containers

### 39.1. Objective

Catch a tag-only init image slipping through while the main app image is pinned. Lab processes **synthetic data** rather than parsing real YAML/Helm.

~~~python
approved_registry = "registry.prod.example.invalid/"
approved_digests = {"a" * 64, "b" * 64, "c" * 64}

containers = [
    {"kind": "container", "name": "api",
     "image": approved_registry + "team/api@sha256:" + "a" * 64},
    {"kind": "initContainer", "name": "migrate",
     "image": approved_registry + "team/migrate:latest"},
    {"kind": "sidecar", "name": "proxy",
     "image": approved_registry + "team/proxy@sha256:" + "b" * 64},
]

def validate_ref(ref):
    if not ref.startswith(approved_registry):
        return "UNAPPROVED_REGISTRY"
    if ref.count("@sha256:") != 1:
        return "TAG_ONLY_OR_INVALID_REF"
    suffix = ref.split("@sha256:", 1)[1]
    if len(suffix) != 64 or any(ch not in "0123456789abcdef" for ch in suffix):
        return "INVALID_DIGEST_FORMAT"
    if suffix not in approved_digests:
        return "DIGEST_NOT_APPROVED"
    return "PASS_REFERENCE_FORMAT_AND_ALLOWLIST_FIXTURE"

results = {c["name"]: validate_ref(c["image"]) for c in containers}
assert results["api"].startswith("PASS_")
assert results["migrate"] == "TAG_ONLY_OR_INVALID_REF"
assert results["proxy"].startswith("PASS_")
print("LAB_I_PASS_INIT_IMAGE_DRIFT_DETECTION")
~~~

### 39.2. Limitations

Simple `startswith` parsing is not a production image-reference parser; OCI repository/digest formats require standardized validators to avoid ambiguity. This lab also skips signatures, registry existence, trusted authorities, and mutating webhook injection. Real pipelines must inspect the **rendered/effective PodSpec** covering init/sidecar/ephemeral images rather than trusting `values.yaml` alone.

## 40. Lab J — Read-only Kubernetes image reference inspection

### 40.1. Prerequisites

Run only on a lab cluster/namespace with `get`/`list` permissions. Without Kubernetes or permissions, mark `NOT_EXECUTED`; never request `cluster-admin`. Commands make zero changes to Deployments, Pods, registries, or tags.

~~~bash
kubectl config current-context
kubectl version --client

# Replace 'training' and DEPLOYMENT_NAME with an authorized test workload.
kubectl -n training get deployment DEPLOYMENT_NAME \
  -o jsonpath='{range .spec.template.spec.initContainers[*]}{"init "}{.name}{" "}{.image}{"\n"}{end}{range .spec.template.spec.containers[*]}{"app "}{.name}{" "}{.image}{"\n"}{end}'

# Compare with actual Pod spec after mutation and container runtime report.
kubectl -n training get pods -o wide
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .spec.containers[*]}{.name}{" spec="}{.image}{"\n"}{end}'
kubectl -n training get pod POD_NAME \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" imageID="}{.imageID}{"\n"}{end}'
~~~

### 40.2. Valid conclusions

PodSpec reveals **what was declared**; `containerStatuses`/`imageID` reflects runtime in a CRI-dependent format. You cannot look at `imageID` alone and conclude it equals the root OCI index; combine source/staging/prod registry manifest evidence and release records. Never read Secret data, kubeconfigs/private registry tokens, or runtime credentials.

### 40.3. Submission sheet

~~~text
Context/namespace: AUTHORIZED_TEST
Deployment template images: OBSERVED / NOT_EXECUTED
Init/sidecar images: OBSERVED / NOT_EXECUTED
Actual Pod images after admission: OBSERVED / NOT_EXECUTED
Runtime imageID: OBSERVED / NOT_EXECUTED
OCI root manifest/index digest at registry: NOT_VERIFIED
Signature/provenance/scan and promotion approval: NOT_VERIFIED
No live cluster changes: YES
~~~

## 41. Lab K — Server-side dry-run of a digest-pinned Pod

### 41.1. Prerequisites and interpretation

Optional lab in an authorized test namespace `training` and context. `--dry-run=server` sends the object through API validation/admission without persisting the Pod if the cluster/webhooks properly support dry-run; **it pulls no images, proves no digest exists, and creates no real workload**. Use only when admission webhooks/`sideEffects` are platform-reviewed.

~~~bash
kubectl config current-context

kubectl -n training create --dry-run=server -f - <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: digest-promotion-dryrun
  labels:
    app: digest-promotion-dryrun
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      imagePullPolicy: IfNotPresent
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML
~~~

`aaaaaaaa...` is a **64-hex synthetic placeholder digest**, and the hostname holds no real image. This is not an image-pull or registry-readiness test. If admission rejects with `digest not allowlisted`, that can indicate a **working** policy gate. If dry-run succeeds, it proves only that server validation/admission accepted the PodSpec in the current context—not that signatures verified or production deployment succeeded.

### 41.2. Results table

| API response | Conclusion | Cannot conclude |
|---|---|---|
| Created (server dry run) | Validation/admission request PASS | Image exists or is pullable |
| Forbidden by RBAC | Principal lacks Pod creation permission | Image/digest is insecure |
| Denied by image policy | Cluster gate rejects this reference | Registry digest drift |
| Dry-run webhook error | API admission/webhook config needs investigation | Runtime app failed |

Do not delete the Pod after dry-run because no Pod was created. Never change policies to fail-open just to pass a fixture.

## 42. Lab L — Tabletop: staging shares digest, prod copy changed

### 42.1. Synthetic scenario

~~~text
RELEASE-IR-TRAINING-042
08:00 CI build payments image root digest D1; signs provenance/SBOM.
09:00 D1 passes development tests and stage integrity checks.
10:00 Staging D1 passes integration/security tests.
11:00 Production mirror job reports success.
11:02 Production manifest index digest observed = D2, not D1.
11:03 Registry reports schema conversion and only linux/amd64.
11:04 Operator suggests editing release record expected digest to D2.
11:05 Security CVE update flags a new critical advisory in base layer.
11:06 Product owner requests immediate production promotion due deadline.
~~~

This is a **tabletop drill**, not real copy/deployment commands.

### 42.2. Team roles

| Role | Decision to report |
|---|---|
| CI/release engineer | D1 source digest, build provenance, and root index/platforms |
| Registry/Platform | Root cause of D2: rewrite, missing child, wrong tool/options |
| Security | Signature/subject integrity, new CVE risk, exception policy |
| QA | Whether staging test results apply to D2 |
| SRE | Rollout readiness, canary SLO, rollback D0 |
| Incident/change lead | HOLD/REJECT, approve retry or create new release |

### 42.3. Core answer

**HOLD production**. Do not edit the source digest in the release record to "pass." D2 is a different digest from D1; staging test evidence does not cover D2. Fix mirroring to preserve D1 + platform graph, or generate a new artifact and re-run all evidence/gates if business accepts changing requirements. The new CVE advisory also requires policy review even if D1 is preserved. Maintain audit trails and inform the product owner of recovery timing/steps per SLO without bypassing security controls.

### 42.4. Submission

~~~text
Source D1 and build provenance:
Stage D1 raw manifest/index and platform descriptors:
Prod D2 raw manifest/index and platform descriptors:
Difference root cause + tool/registry versions:
Signature/SBOM/CVE subject binding:
New CVE DB/advisory status:
Decision HOLD/REJECT/APPROVE_NEW_RELEASE:
Required remediation and retest:
Approved rollback D0 and DB compatibility:
Owner/change ticket/audit/evidence gaps:
~~~

## 43. Checklist for enforcing same-OCI-digest promotion

### A. Source/build integrity

- [ ] Recorded reviewed source repository/commit, protected CI workflow, and builder identity.
- [ ] `FROM` base image pinned by digest; dependencies/lockfiles and toolchain version governed.
- [ ] No separate image rebuilt for staging or production from the same commit.
- [ ] CI outputs an **immutable root OCI manifest/index digest** after building.
- [ ] Multi-platform releases list child manifest digests/architectures/variants to deploy.
- [ ] Release record contains a per-component artifact map (app/init/sidecar/worker), not just a chart name.
- [ ] Image signing/provenance/SBOM/scan evidence binds to the exact subject and builder, not just filenames.
- [ ] CI builder keys and registry credentials absent from app images and public logs.
- [ ] Build sources/scripts avoid mutable `latest` tags or unreviewed remote dependencies.

### B. Digest and registry graph

- [ ] Source digest resolved with OCI/registry-aware tooling; raw manifest/index media type recorded.
- [ ] Copy tool/version/options rehearsed, especially multi-architecture handling.
- [ ] Destination root digest **read back from the target registry** post-copy.
- [ ] Source/destination root digests match exactly, not merely matching tags.
- [ ] All platform descriptors, child manifests, and config/layer blobs exist and verify.
- [ ] Zero unapproved OCI schema/media conversions or re-compressions.
- [ ] Registry replication confirmed complete in target region before GitOps rollout.
- [ ] Signatures/SBOMs/provenance/attestations/referrers transferred and verified independently.
- [ ] Registry TLS/CA/SAN/credentials valid; never disable TLS verification to work around errors.
- [ ] Tag immutability and repository RBAC aid auditing while runtime pins `@digest`.
- [ ] Retention/garbage collection preserves verified release/rollback blobs and evidence.

### C. Security verification

- [ ] Trusted signature verifier enforces public key/issuer/identity/target repo allowlists.
- [ ] Signature is mathematically valid **and** signer is authorized—never trust arbitrary signers.
- [ ] SLSA/in-toto provenance includes approved source commit, builder, and subject digest.
- [ ] SPDX/CycloneDX SBOM subject/coverage verified, including platform artifacts per policy.
- [ ] CVE scan tool/DB snapshot age and security policy freshness meet promotion rules.
- [ ] VEX/exceptions have trusted producers, justifications, expiries, and risk owners.
- [ ] New critical CVEs addressed **before** production even when image digest is unchanged.
- [ ] Admission blocks unapproved digests, tag-only refs, and unknown images/signers.
- [ ] Developers cannot alter security policies/trust roots to force gates to PASS.
- [ ] Revocation/signer-compromise workflow and deployed release inventory exist.

### D. Environment approvals and GitOps

- [ ] Staging tests and production approvals bind to exact subject digest, not version strings alone.
- [ ] Production approver holds proper authority, separated from CI builder/push principal.
- [ ] Signed promotion record captures source tier, target tier, change ID, time/expiry, approvals.
- [ ] GitOps PR points only to target internal `repo@sha256:<verified>` without rebuilding.
- [ ] Rendered Helm/Kustomize manifests inspected post-templating, mutations, and webhook injection.
- [ ] Images in init/sidecar/ephemeral containers all carry verified digests.
- [ ] Environment-specific ConfigMaps/Secrets/RBAC/NetworkPolicies managed separately rather than baked into images.
- [ ] No production secrets/kubeconfigs printed in PRs/tickets/labs.
- [ ] Production admission gate checks digest, signatures/provenance, and promotion authorization.
- [ ] GitOps drift detection and manual changes audited; no out-of-process `set image` commands.

### E. Kubernetes runtime and availability

- [ ] Kubelet/nodes hold scoped pull access to internal registries; nodes cannot push to production.
- [ ] Effective PodSpec carries exact digest references after all admission mutations.
- [ ] Runtime `imageID` interpreted per CRI and platform; never confuse Docker config ID with OCI index.
- [ ] Node pools using amd64/arm64 tested with matching child artifacts.
- [ ] Readiness/startup/probes, PDBs, rollout strategy, and resource quotas verified.
- [ ] Canary/blue-green tests run on the **same digest**, never building a special canary image.
- [ ] Error rates, latency, memory, startup, backend compatibility, and security telemetry monitored.
- [ ] External environment configs versioned/approved and compatible with the release.
- [ ] ServiceAccount/RBAC, secrets, `imagePullSecrets`, TLS, NetworkPolicy, and runtime hardening governed.
- [ ] Never claim same digest = identical app behavior or identical database state.

### F. Rollback and data compatibility

- [ ] Previous known-good D0 remains in registry with full OCI graph/evidence.
- [ ] D0 remains permitted under current CVE/signature/revocation policies.
- [ ] DB schema/data migrations maintain backward compatibility or have a clear restore strategy.
- [ ] Rollback executed via GitOps PR/change with exact D0 digest and approver.
- [ ] Plan exists for canary rollback, traffic drain, SLO checks, and failure thresholds.
- [ ] Never use mutable tag `previous` as source of truth.
- [ ] Registry GC/retention preserves blobs/referrers per release policy.
- [ ] Audit records D1 → D0, reason, credential state, and open vulnerabilities.

### G. Recovery on drift/incidents

- [ ] Production mirror digest differs from expected D1 ⇒ HOLD; never edit record to match.
- [ ] Missing platform or blob ⇒ re-copy/verify OCI graph; never ignore because one node works.
- [ ] Missing signature/referrer ⇒ transfer signed evidence and verify subject at destination.
- [ ] New critical CVE ⇒ HOLD/re-evaluate; build new D2 when needed, test, and promote end-to-end.
- [ ] Registry/CI signer compromised ⇒ lock permissions, preserve audits, revoke trust, check running artifacts.
- [ ] Registry x509/401/403 ⇒ fix TLS/RBAC/credentials instead of insecure bypasses.
- [ ] Escalation paths defined across release owner, SRE, Security, and incident commander.
- [ ] Telemetry and root-cause records kept; never delete raw manifests/logs prior to IR retention policy.

### H. Reporting and auditing

- [ ] Every gate records PASS/HOLD/REJECT, input subject digest, and versioned policy.
- [ ] Source root manifest/index, child digests, destination roots, and copy tool/config versions recorded.
- [ ] SBOM/provenance/signatures, security scan DB, staging tests, and approvals recorded.
- [ ] GitOps commit/PR, rendered Pod refs, rollout evidence, and `imageID` observations recorded.
- [ ] Owner, expiry, approval, and residual risk recorded for every exception.
- [ ] Unverified gaps separated clearly from what fixtures/labs actually checked.
- [ ] Forbidden from recording `PRODUCTION_VERIFIED` solely because Python string hashes matched.

## 44. Thirty real-world scenarios and decision calls

### Scenario 1 — Same commit, built three times

Development/staging/production share a `git SHA` yet use three image digests. **Decision:** build-once not achieved; lock one CI artifact, pass through gates, and promote the same root digest. Never substitute commit identity for content identity.

### Scenario 2 — Tag `release-042` overwritten

The registry tag changed after staging pulled. **Decision:** pin `@sha256:D` in release records/manifests, enable tag immutability, and audit registry push identities.

### Scenario 3 — Docker image ID differs from OCI index digest

An operator compares local image ID (config digest) against root index and reports tampering. **Decision:** distinguish hashed object types; inspect raw registry manifests/index and child digests.

### Scenario 4 — Mirrored amd64 only

CI used `skopeo copy` without copying all platforms; production arm64 hits `ImagePullBackOff`. **Decision:** mirror root index plus child graphs for target platforms, verify destination, and test on target architecture.

### Scenario 5 — Root digest matches, yet a layer is missing

Registry holds index D yet lacks a referenced blob. **Decision:** incomplete image graph; HOLD, repair mirror/storage/retention, and verify descriptor closure.

### Scenario 6 — Registry re-compresses a layer

App runs equivalently, yet the destination manifest digest is new. **Decision:** same-digest invariant FAILS; do not apply D1 staging tests/approvals to D2; fix byte-preserving copy or create a new release identity.

### Scenario 7 — OCI → Docker media type conversion

Registry rewriting yields a digest differing from the original root OCI index. **Decision:** check copy options/registry support; preserve raw original content or HOLD for re-evaluation under separate policy.

### Scenario 8 — Mirror job succeeds, signatures missing

`skopeo copy --all` transfers the image without Sigstore referrers. **Decision:** recognize `--all` does not guarantee copying every referrer; inventory/copy/verify signatures, SBOMs, and attestations separately.

### Scenario 9 — Valid signature, unauthorized signer

Image is signed by a test key. **Decision:** cryptographic validity ≠ production authorization; deny and check trusted key/issuer/identity allowlists.

### Scenario 10 — Unprotected builder workflow

Provenance subject matches D1, yet built from an unreviewed branch. **Decision:** signer alone is insufficient; enforce source/commit/builder workflow policies before promotion.

### Scenario 11 — SBOM bound to wrong digest

D0's SBOM is attached to release D1. **Decision:** reject evidence subject mismatch; generate/verify an SBOM for D1 rather than hand-editing signed statements.

### Scenario 12 — Critical CVE appears after stage PASS

D1 bytes stay identical while risk changes. **Decision:** check scan freshness/advisory/exception policy; HOLD or conditionally approve per authority, usually requiring a patched D2 build.

### Scenario 13 — VEX `not_affected` from untrusted source

A self-declared JSON exempts a CVE. **Decision:** verify signed producer/subject/justification and authority; never exempt merely because a file exists.

### Scenario 14 — Manual hotfix inside a Pod

An operator `exec`s into a production container to install a package. **Decision:** writable runtime diverged from the immutable artifact; incident remediation must build/test/promote a new image digest rather than claiming the same release state.

### Scenario 15 — Dockerfile embeds production key env var

Build args embed passwords, causing per-environment builds. **Decision:** remove secrets from images, rotate keys, and adopt runtime secret management; do not ignore supply-chain exposures.

### Scenario 16 — Stage and prod DB schemas differ

D1 passes staging integration tests, yet production migration breaks backward compatibility with D0. **Decision:** plan expand/contract, backups, release ordering, and rollback risk assessments; same digest does not solve data compatibility.

### Scenario 17 — Canary image differs from production image

Canary rebuilt from the same branch as C1 while production runs D1. **Decision:** measure canary on D1 itself with segmented traffic rather than treating C1 results as guaranteeing D1.

### Scenario 18 — Helm values set digest, yet template outputs tag

Rendered Pod image remains `:latest`. **Decision:** inspect rendered/effective PodSpec, fix chart template/version, and have admission block tag-only refs.

### Scenario 19 — Kustomize rewrite misses source image name

`images[].name` does not match the old Deployment image name. **Decision:** rendered object keeps the original image; fail CI, fix `kustomization`, and inspect output pre-merge.

### Scenario 20 — Mutating webhook injects mutable-tag sidecar

App D1 pins a digest, while the service mesh sidecar uses `proxy:latest`. **Decision:** evaluate the full Pod supply chain; enforce policy on all init/sidecar/ephemeral images post-mutation.

### Scenario 21 — User patches image directly in cluster

GitOps source specifies D1 while live Deployment specifies D2. **Decision:** drift; identify principal/audit, reconcile back to approved release, and never rubber-stamp by editing Git afterward.

### Scenario 22 — Production mirror replication incomplete

Registry A has D1 while region B returns `manifest unknown`. **Decision:** deployment gates must verify readiness/digest/blob closure in every target region, not just one mirror job's success.

### Scenario 23 — Registry x509 failure

A release engineer enables `--tls-verify=false`. **Decision:** fix CA/SAN/certificates/clocks/trust chains rather than turning an availability failure into a credential interception risk.

### Scenario 24 — CI builder holds production push permissions

A compromised pipeline could self-promote. **Decision:** separate publisher, security verifier, approver, promoter, and GitOps roles; audit changes and revoke leaked tokens.

### Scenario 25 — Artifact signed, yet promotion unapproved

CI signer is valid, yet QA has no staging results. **Decision:** trusted build subject ≠ production authorized; HOLD pending test/approval evidence.

### Scenario 26 — `imagePullPolicy: IfNotPresent` and node cache

Pod runs from node cache. **Decision:** digest pinning preserves content identity, yet verify cache/CRI behavior and registry/attestation policies; cache never grants authorization.

### Scenario 27 — `:previous` rollback tag shifted

Old tag now points to a revoked digest. **Decision:** specify exact D0 digest, check current CVE/signature policies, registry retention, DB schema, and change approval.

### Scenario 28 — Rolling back image D0 does not roll back database

D1 dropped a column that D0 requires. **Decision:** do not merely swap Deployment images; execute data recovery/migration plans, considering forward-fix vs. backward-compatible releases.

### Scenario 29 — Signer compromised after releases deployed

Security updates the trust denylist while production still runs images signed by that key. **Decision:** inventory running releases and revocation scope, execute incident response, rebuild/re-approve from trusted digests rather than only blocking future promotions.

### Scenario 30 — Same digest, yet business logic still fails

Staging and prod share D1; production fails due to a feature flag or permissions. **Decision:** image identity invariant PASS while environment/runtime checks FAIL; fix configs, secrets/RBAC/traffic/dependencies, and separate release gates.

### Quick check

1. Does the same Git commit guarantee the same OCI digest? **No.**
2. Is a tag an immutable identity? **No.**
3. Does a Docker image ID always equal the OCI index digest? **No.**
4. Can changing JSON key order in a raw manifest change the digest? **Yes.**
5. Does matching root index digest guarantee all blobs are stored completely? **No.**
6. Does `skopeo copy --all` automatically copy all signatures/referrers? **Never assume so.**
7. Does "same digest" allow different image contents across environments? **No.**
8. Can ConfigMaps/Secrets differ per environment even with the same image? **Yes.**
9. Is a mathematically valid image signature enough for production authorization? **No.**
10. Do D1 staging tests apply directly to a rewritten D2? **No.**
11. Can a new CVE change the risk verdict even if D1 is unchanged? **Yes.**
12. Does patching a CVE inside a running container create a new immutable release? **No.**
13. Must admission check init/sidecar container images? **Yes.**
14. Does `--dry-run=server` actually pull images? **No.**
15. Does Pod `Running` prove valid SBOMs and signers? **No.**
16. Should rollbacks specify an exact previously approved digest? **Yes.**
17. Does rolling back an OCI image roll back schemas/PVCs? **No.**
18. Can registry replication success still be incomplete if a platform is missing? **Yes.**
19. Can a signed promotion attestation replace build provenance? **No.**
20. Does the same image digest guarantee production SLOs match staging? **No.**

## 45. Evaluation rubric and evidence submission sheet

### 45.1. Passing criteria

| Criterion | Meets standard when | Wrong or incomplete when |
|---|---|---|
| Build once | Single OCI release subject per release | Rebuilding images per environment |
| Tag vs. digest | Distinguishes mutable tags from immutable OCI content identity | Trusting `:release` as fixed content |
| Root vs. child digest | Distinguishes index/manifest/config/layer and multi-arch | Equating Docker image ID with index digest |
| Raw manifest hashing | Hashes raw bytes per OCI descriptor/registry | Parsing/re-serializing JSON and assuming unchanged digest |
| Graph closure | All child manifests/config/layer blobs present | Root index matches while arm64 layer is missing |
| Registry mirror | Reads back destination digest and media type | Treating copy success as digest match |
| Referrers | Verifies SBOM/signatures/provenance at destination | Assuming `--all` transfers all attestations |
| Build provenance | Exact builder/source/commit/workflow/subject verified | Trusting an unsigned string `trusted-builder` |
| SBOM | Subject/coverage and signed identity verified | Attaching D0's SBOM to D1 |
| Signer authorization | Trusted signer/issuer/repository scope | Accepting any valid signature |
| CVE freshness | Verifies DB version/age/exceptions at promotion | Treating stale scans as permanent PASS |
| Promotion authority | Environment approval separated from builder | CI alone pushes and approves production |
| GitOps | PR/change pins exact `repo@digest` | Tag-only refs or out-of-band manual patches |
| Config separation | Image identical; runtime config/Secrets separate | Rebuilding image to inject DB password |
| Effective PodSpec | Checks init/sidecar/mutated image references | Checking `values.yaml` alone |
| Admission | Verifies artifact + signed approval, fail-closed | Trusting client annotation `verified=true` |
| Runtime identity | Reconciles PodSpec/CRI `imageID` with proper semantics | Calling every `imageID` an OCI index digest |
| Rollout | Canary/blue-green uses same D and measures SLOs | Canary tests a different image |
| DB/state compatibility | Migration/rollback planning exists | Blindly undoing Deployment image |
| Rollback | Selects allowed, available, schema-compatible D0 | Using mutable `previous` tag |
| Incident readiness | HOLDS on drift/revocation/critical CVE | Editing expected digest to bypass gate |
| Lab A/B | Accurately compares bytes and cross-env digest strings | Claiming real OCI registries were checked |
| Lab C | Detects missing platform/blob | Ignores graph closure |
| Lab D | Separates crypto verdict from signer authority | Trusts untrusted client booleans |
| Lab E/F | Enforces DB freshness + fail-closed state machine | Skips gates under production urgency |
| Lab G/H | Separate env config and rollback preconditions | Confuses same digest with same DB data |
| Lab I | Detects tag-only init container | Checks app container only |
| Lab J/K | Read-only/dry-run within permissions and limits | Claims deployed/verified from dry-run |
| Lab L | HOLDS on stage D1/prod D2 mismatch | Rewrites release record to D2 |
| Reporting | Honest PASS/FAIL/NOT_EXECUTED and unknowns | Fabricates signatures/production registry evidence |

### 45.2. Submission template

~~~text
Module: DEVSECOPS_CONTAINER_SECURITY
Lesson: updates-remediation-004
Topic: Promoting the Same Image Digest Across Environments
Scope: synthetic fixtures / authorized Kubernetes test cluster
Production Docker/registry/Kubernetes changes: NONE

Artifact release:
  release ID:
  approved source repo + commit:
  builder/workflow:
  OCI root manifest/index digest:
  root media type:
  platforms and child manifest digests:
  SBOM / signed provenance / signature references:
  scanner and vulnerability database snapshot:
  source test evidence:

Transfer:
  source registry and digest:
  staging registry and observed digest:
  production registry and observed digest:
  copy tools/versions and preservation settings:
  child blobs/platform completeness:
  signatures/SBOM/provenance at destination:
  content identity: PASS / HOLD / NOT_VERIFIED

Environment approval:
  staging test evidence bound to subject:
  production signature and signer authorization:
  CVE freshness, open findings, exceptions:
  release approver, target, scope, expiry:
  GitOps PR/commit and image reference:
  rendered PodSpec images incl init/sidecars:
  runtime imageID observations:
  config/secrets/schema compatibility risks:

Lab results:
  A raw bytes SHA256: PASS / FAIL / NOT_EXECUTED
  B cross-environment digests: PASS / FAIL / NOT_EXECUTED
  C synthetic OCI graph: PASS / FAIL / NOT_EXECUTED
  D signer/promotion policy: PASS / FAIL / NOT_EXECUTED
  E CVE DB freshness: PASS / FAIL / NOT_EXECUTED
  F promotion state machine: PASS / FAIL / NOT_EXECUTED
  G environment config separation: PASS / FAIL / NOT_EXECUTED
  H rollback prerequisites: PASS / FAIL / NOT_EXECUTED
  I static init/sidecar reference: PASS / FAIL / NOT_EXECUTED
  J Kubernetes read-only: PASS / FAIL / NOT_EXECUTED
  K Kubernetes dry-run: PASS / FAIL / NOT_EXECUTED
  L incident tabletop: PASS / FAIL / NOT_EXECUTED

Deployment/recovery decision:
  current approved digest and target:
  rollout strategy, SLO/error budget:
  D0 rollback digest and current security status:
  DB migration/PVC compatibility:
  PASS / HOLD / REJECT / NOT_VERIFIED:
  evidence gaps, owner, approval and next actions:
~~~

### 45.3. Honest grading

Without a registry/cluster lab, record `NOT_EXECUTED` for J/K; Python labs do not verify real cryptographic signatures. Write `CONTENT_IDENTITY_PASS_FIXTURE` rather than "production has been verified." Forensic records may include sensitive registry URLs, access IDs, image digests, and CI metadata; redact per policy and never attach raw private keys/tokens/kubeconfigs.

### 45.4. Environment cleanup

Labs A–I run in Python memory and create no image/registry objects; J is read-only; K is server-side dry-run creating no Pods; L is tabletop. Never "clean up" by deleting namespaces, running registry garbage collection, or running `docker system prune`. If extending into an isolated integration lab, modify/delete only owned objects with approval and preserve audit trails.

## 46. References and version verification

Examples in this lesson are illustrative and do not prove options/formats across all versions. Consult exact release documentation for the OCI tooling, registry, Kubernetes, CI/CD, GitOps, and policy engines used by your organization before changing production.

### 46.1. OCI and container image digests

1. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests/indexes/configs/layers, content descriptors.
2. [OCI Image Manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md) — OCI manifest media types, config/layer references.
3. [OCI Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md) — multi-platform manifests and platform descriptors.
4. [OCI Image Layout](https://github.com/opencontainers/image-spec/blob/main/image-layout.md) — `oci-layout`, `index.json`, `blobs`.
5. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry APIs, digests, referrers, content transfer.
6. [OCI Artifacts Guidance](https://github.com/opencontainers/image-spec/blob/main/artifacts-guidance.md) — artifact manifests and attached evidence.
7. [Skopeo](https://github.com/containers/skopeo) — `copy`, `inspect`, multi-arch, and image transports.
8. [containers/image Transports](https://github.com/containers/image/blob/main/docs/containers-transports.5.md) — `docker://`, OCI archive/layout, and transport behavior.
9. [go-containerregistry / crane](https://github.com/google/go-containerregistry) — registry digest/manifest tooling.
10. [ORAS](https://oras.land/) — OCI artifacts/referrers handling.
11. [Docker Image Digest documentation](https://docs.docker.com/dhi/core-concepts/digests/) — digests, pins, and distribution concepts; check per Docker release.

### 46.2. Supply chain, scanning, evidence

12. [Sigstore Docs](https://docs.sigstore.dev/) — image signatures, keyless identity, and trust materials.
13. [Cosign](https://github.com/sigstore/cosign) — verification and signature subjects per exact release.
14. [SLSA Framework](https://slsa.dev/) — build integrity, provenance, and levels/requirements.
15. [SLSA Provenance v1](https://slsa.dev/spec/v1.0/provenance) — builders, subjects, and source.
16. [in-toto](https://in-toto.io/) — supply-chain statements and signed attestations.
17. [SPDX](https://spdx.dev/) — standard Software Bill of Materials.
18. [CycloneDX](https://cyclonedx.org/) — SBOM formats and dependency evidence.
19. [Syft](https://github.com/anchore/syft) — generating SBOMs for container images.
20. [Grype](https://github.com/anchore/grype) — vulnerability scanning/database considerations.
21. [Trivy](https://github.com/aquasecurity/trivy) — vulnerability/SBOM scans and DB lifecycle.
22. [NIST SSDF SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — release integrity and secure development.

### 46.3. Kubernetes, GitOps, admission, and rollback

23. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — tags, digests, pull policy, image references.
24. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — ReplicaSets, rolling updates, rollbacks.
25. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — container statuses, Pod readiness.
26. [Kubernetes — Pull from Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/) — `imagePullSecrets`/credentials.
27. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — API admission pipeline.
28. [Kubernetes — ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — validation capabilities and limitations.
29. [Kubernetes — Dynamic Admission Webhooks](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — dry-run, `failurePolicy`, and side effects.
30. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — runtime hardening still required.
31. [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests/limits and memory.
32. [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — PDBs and availability controls.
33. [Kustomize](https://kustomize.io/) — overlays and image transformations per tooling version.
34. [Helm Documentation](https://helm.sh/docs/) — templates and environment values (chart-specific).
35. [Argo CD](https://argo-cd.readthedocs.io/) — GitOps reconciliation and drift monitoring.
36. [Flux CD](https://fluxcd.io/flux/) — GitOps deployment and optional image automation.
37. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — admission, RBAC, network/security policies.

### 46.4. Checklist before copying commands into pipelines

~~~text
Release lock and source OCI digest:
Image copy tool + exact version:
OCI media types/registries and multiarch support:
Source/destination root and child digests:
Signature/attestation storage and referrer support:
Verifier trust roots/identity policy:
SBOM/schema and CVE DB snapshot freshness:
GitOps renderer, chart and admission engine versions:
Kubernetes/CRI/runtime imageID semantics:
Rollback/DB migration and SLO approval:
~~~

Never copy a production command from a tutorial without running it in an authorized staging environment first. When packages/OCI specs/APIs change across releases, consult official documentation and run CI integration tests with exact versions.

## 47. Summary: identical bytes are the foundation; shared trust needs multiple gates

**Promoting the same image digest** transforms releasing from "rebuild in every environment" into **advancing the trust level of one immutable artifact**. Carrying the exact same root OCI manifest/index digest from development through staging to production eliminates drift, ties evidence cleanly to artifacts, and simplifies investigation, rollback, and auditing—provided you verify **raw digests, full OCI graphs, signature/provenance/SBOM/CVE evidence, target environment configs, and actual Kubernetes runtime state**.

Ten rules to remember:

1. **Build once:** one approved source commit yields one OCI artifact digest; any patch or Dockerfile edit creates a new release/digest.
2. **Pin exact root:** GitOps/Pods specify `repo@sha256:D` without relying on tags; distinguish OCI index/manifests, child platform digests, and Docker local image IDs.
3. **Verify destination:** read back the raw root digest after staging/prod copies and ensure descriptor graph/blob closure; copy job success alone is not PASS.
4. **Preserve multi-arch:** index and per-platform manifests/layers must exist; verify target node architectures and matching signature/scan subjects.
5. **Carry evidence:** signatures, SBOMs, provenance, CVE scans, test results, and promotion approvals bind to **the exact same subject**; OCI referrers may need explicit transfer.
6. **Time-bound security gates:** digests stay constant while new CVEs, revoked signers, or expired approvals can still trigger production HOLD.
7. **Separate configuration:** Secrets, ConfigMaps, RBAC, NetworkPolicies, resources, and DBs vary across environments while the image stays identical; that is a separate trust/configuration boundary.
8. **Control promotion authority:** builder, verifier, approver, registry promoter, GitOps, and cluster admission maintain separated permissions; never trust client-supplied metadata.
9. **Roll out and roll back with evidence:** canary/blue-green, observability, SLOs, and known-good D0; image rollbacks do not revert databases.
10. **Never rationalize drift:** if production root digest D2 differs from staging D1, HOLD, investigate, restore byte-preserving transfer, or run full release gates for the new artifact—**never report same-digest PASS**.

In **DEVSECOPS_CONTAINER_SECURITY**, the final question of every release is not **"Did we use the same tag across dev, stage, and prod?"**—it is **"Did each environment genuinely receive the exact same OCI root digest with a complete platform/blob graph, what evidence binds to that exact artifact, are approvals still valid, what images are Pods actually running, and how is rollback controlled if something fails?"**
