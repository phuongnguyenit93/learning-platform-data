# Recording Image Origin, Ownership, and Intended Use

> **Context:** Part of the **Image Design** chapter in module **DEVSECOPS_CONTAINER_SECURITY**, where learners practice container security spanning image builds, CVE scanning, SBOMs, registries, Linux privileges, secrets, Kubernetes, runtime monitoring, and incident response. The focus is **every image must have an explicit identity, traceable origin, reachable owner, and approved intended use**.

An image may build from clean source, scan free of critical vulnerabilities, and run non-root, yet still expose the organization if nobody knows who owns patching, which CI built it, who may sign it, or which clusters run it. Therefore, **image design** includes designing governance metadata across the artifact's lifecycle.

**Key point:** Metadata can be self-asserted by any builder. An `org.opencontainers.image.source` label does not prove the image actually came from that repository; reconcile digests, provenance, signatures, builder identities, catalogs, and runtime observations.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **origin**, **provenance**, **owner**, **intended use**, and **artifact identity**.
2. Design tracking records covering source commits, base images, pipelines/build runs, digests, SBOMs, signers, owners, and deployment targets.
3. Attach OCI labels/annotations for non-sensitive data without leaking secrets.
4. Explain tags, config digests, platform manifest digests, and OCI index digests.
5. Define responsibilities across product owner, technical maintainer, pipeline/registry team, security approver, and runtime operator.
6. Translate intended use into enforceable gates across CI, registries, admission, and runtime.
7. Analyze incidents involving repointed tags or unverified images reaching production.

## 2. Opening Scenario: Same Tag, Different Image

A hypothetical registry holds:

~~~text
registry.example.invalid/team/orders-api:prod
registry.example.invalid/team/orders-api:release-2026-12
registry.example.invalid/team/orders-api@sha256:<actual-digest>
~~~

Security notes `:prod` passed scanning last week, yet a new Pod exhibits strange behavior. What must be verified: was the tag repointed to a new digest? Which digest did the scan bind to? Does the `source` label match the CI run? Who holds push or retag rights? Was the artifact approved as **production runtime** or only a **builder/test image**?

The goal is not "stick an email in a LABEL," but answering with evidence: *Which artifact is this? Who built it and from what source? Is it permitted to run here? Who is accountable during an incident?*

## 3. Terms That Must Never Be Equated

| Concept | Question Answered | Examples | Not Equivalent To |
|---|---|---|---|
| **Origin** | Where did components come from? | VCS repo, commit, base publisher, language packages | Self-declared source label |
| **Build provenance** | How and by whom was the artifact built? | Builder identity, CI run, recipe, materials | A SHA pasted into a Dockerfile |
| **Artifact identity** | Which exact object is this? | Digest of OCI index/manifest | Mutable tag |
| **Ownership** | Who holds rights and duties to patch, approve, revoke? | Technical/product owner, on-call | Last entity to push image |
| **Intended use** | What is the image authorized to be used for? | Production API runtime, non-root | Technically able to start |
| **Verification evidence** | What evidence and policy results exist? | Valid signature, SBOM, matching provenance subject | Merely having a signature file |

### 3.1. Origin Is a Graph

~~~mermaid
flowchart TD
    S["Source repo + revision"] --> B["Protected CI workflow"]
    I["Base image by digest"] --> M["Build materials"]
    L["Dependencies + lockfile"] --> M
    T["Toolchain/builder"] --> B
    M --> B
    B --> D["OCI image index/manifest digest"]
    D --> R["Registry"]
    D --> P["Provenance attestation"]
    D --> Q["SBOM + scan"]
    D --> K["Signature"]
    R --> W["Deployment / workload"]
    W --> X["Observed runtime imageID"]
    P --> V["Trust/policy verification"]
    Q --> V
    K --> V
    X --> V
~~~

An image may be built by a CI service account, signed by a release workflow identity, owned by a product team, approved by Security, and operated by SRE. **Those five identities can all differ.** Verify each edge in the graph using digests and trusted system records.

## 4. Identity by Digest, Not by Name

### 4.1. Tags Can Change

`orders-api:prod` and `orders-api:v2.4.0` are reference names. Subject to registry permissions, users can repoint tags to different manifests/indexes. Tag immutability curbs accidental retagging, yet **does not verify safe builders or source code**.

### 4.2. Digests to Distinguish

| Object | Role | Caveat |
|---|---|---|
| **OCI index digest** | Multi-platform index | Not the config digest |
| **Manifest digest** | Single-platform manifest such as `linux/amd64` | Differs from arm64 manifest |
| **Config digest** | Image metadata and configuration | Commonly shown by `docker image inspect .Id` |
| **Layer digest** | Filesystem blob | Not a release identity |
| **Attestation/SBOM subject digest** | Image referenced by evidence | Must match expected subject object type |

~~~text
OCI index:             sha256:<INDEX>
linux/amd64 manifest:  sha256:<AMD64>
linux/arm64 manifest:  sha256:<ARM64>
amd64 config digest:   sha256:<CONFIG>
~~~

These digests are placeholders, not valid hashes. An amd64 node may report an `imageID` referencing the amd64 manifest while release records store the index digest. **Two differing strings are not proof of error**; confirm the index contains that manifest's descriptor.

### 4.3. Source Commits Do Not Uniquely Determine Digests

Identical commits can still yield different digests due to base tags, package versions, build timestamps, compiler flags, toolchains, architectures, and metadata. Store **source revision + build recipe/materials + output digest**.

### 4.4. Crossing Registries

If a mirror preserves exact manifest/index bytes, that object's digest remains identical. If format, annotations, compression, or manifest layout change, digests can change. Record **source registry/digest → target registry/digest** and re-verify associated signature/provenance evidence. Never assume public images become trustworthy just by mirroring into an internal registry.

## 5. Image Inventory Records: Required Fields and Evidence Sources

| Group | Field | Example | Preferred Source |
|---|---|---|---|
| Identity | Registry/repository | `registry.example.invalid/team/orders-api` | Registry/catalog |
| Identity | Index/manifest digest, media type | `sha256:<digest>` | OCI descriptors |
| Identity | Platform(s) | `linux/amd64`, `linux/arm64` | Image index |
| Release | Version, tag, release ID | `2.4.0`, `rel-241` | CI/release |
| Source | Repo, commit, protected ref | URL + full SHA | VCS/provenance |
| Build | Workflow/run ID, builder identity | `ci/release.yml`, `run-10425` | CI audit |
| Materials | Base digests, package sources | Upstream artifacts | Build provenance/lockfile |
| Verification | Signature, signer, trust policy | PASS/FAIL/UNKNOWN | Independent verifier |
| SBOM | Reference, format, subject | SPDX/CycloneDX | Attestation/artifact |
| Risk | CVE results, VEX/exceptions, scan time | Report/ticket | Scanner and risk system |
| Ownership | Business/product owner | `orders-product` | Service catalog |
| Ownership | Technical maintainer/on-call | `orders-platform` | Team directory |
| Ownership | CI/security/registry owners | Responsibility matrix | RACI |
| Intended use | Image role | `runtime-api`, `builder-only` | Approval/policy |
| Intended use | Allowed environments/platforms | Production amd64/arm64 | Release policy |
| Intended use | Required/forbidden runtime controls | Non-root, no privileged | Threat model |
| Lifecycle | Supported/EOL/patch SLA | Service policy | Vendor and owner |
| Deployment | Cluster/namespace/workload | Observed `imageID` | Runtime inventory |
| Retention | Approved/quarantine/retired | State + reason | Registry governance |

**Do not force every field into the Dockerfile.** Mutable operational fields like current owner/on-call, deployment targets, exceptions, and CVE statuses belong in auditable catalogs and reports; stable, non-sensitive descriptive info fits OCI metadata.

### 5.1. Illustrative Record (Not Directly Applicable as a Manifest)

~~~yaml
artifact:
  repository: registry.example.invalid/team/orders-api
  indexDigest: "sha256:<index-digest>"
  manifests:
    linux/amd64: "sha256:<amd64-digest>"
    linux/arm64: "sha256:<arm64-digest>"
  releaseVersion: "2.4.0"
source:
  repository: https://git.example.invalid/team/orders-api
  revision: "<source-commit>"
  approvedRef: refs/tags/v2.4.0
build:
  workflow: ci/release.yml
  runId: run-10425
  builderIdentity: trusted-ci-builder
  provenanceReference: "artifact://provenance/10425"
ownership:
  productTeam: orders-product
  technicalTeam: orders-platform
  securityApprover: appsec
  onCallRoute: "catalog://orders-api"
intendedUse:
  role: runtime-application
  environments: [staging, production]
  platforms: [linux/amd64, linux/arm64]
  forbidden: [privileged-pod, host-runtime-socket]
  requirements:
    nonRoot: true
    readonlyRootfs: true
evidence:
  sbomReference: "artifact://sbom/10425"
  trustPolicy: approved-builder-and-source
  verifiedAt: "<timestamp>"
lifecycle:
  state: approved
  patchSla: "<policy>"
  reviewedAt: "<date>"
~~~

Hostnames, URIs, and digests are placeholders. **A complete catalog proves nothing** if pushers self-assert all fields unverified against release systems.

### 5.2. Fields Requiring Validation

Never mark "production approved" if digest, active owner, intended use, verified source/build identity, or trust-policy evidence is missing. Use `pending` or `unknown` statuses with assigned owners to resolve gaps rather than fabricating entries.

## 6. Defining Owners and Handing Off Responsibilities

### 6.1. Creator Differs from Accountable Owner

`org.opencontainers.image.authors` records who helped create the image, **not necessarily** the current product owner, technical maintainer, or incident contact. A CI bot can push images without authority to decide patches or rollbacks.

### 6.2. Sample RACI

| Activity | Product Owner | Maintainer | CI/Platform | Security | SRE |
|---|---|---|---|---|---|
| Define image intended use | **A** | R | C | C | C |
| Patch app/dependencies | C | **A/R** | C | C | I |
| Secure CI/registry/provenance | I | C | **A/R** | C | C |
| Trust/admission policies | C | C | R | **A** | C |
| Release/promotion | C | **A** | R | C | R |
| Operations, rollback | I | C | C | C | **A/R** |
| Deprecate/retire | **A** | R | C | C | R |

`R`: Responsible (executes); `A`: Accountable (final decision/ownership); `C`: Consulted; `I`: Informed. Table is illustrative and must map to your organization, with **one Accountable party per key decision**.

### 6.3. When Teams Rename or Ownership Transfers

Update the service catalog, on-call rotations, VCS/CI/registry permissions, signer identities, exceptions, CVE tickets, and running digest inventories. **Never modify an existing image just to edit an owner label**: altering bytes creates a new digest and invalidates prior signatures. Current owners live in an audited catalog; subsequent images can adopt updated metadata.

## 7. Intended Use Must Be Explicit and Enforceable

| Image Role | Primary Purpose | Must Not Be Used As |
|---|---|---|
| **Builder/toolchain** | Compile, package, test in CI | Production runtime unless approved |
| **Runtime application** | Run API/worker services | General-purpose build base or debug image |
| **Runtime base** | Dockerfile foundation | Standalone deployed service |
| **Debug image** | RBAC-scoped staging/lab investigation | Standing privileged production Pod |
| **Test fixture** | Mock/integration/load testing | Service handling live production data |
| **Node/security agent** | Run on designated node pools | Arbitrary public application |
| **Vendor image** | Licensed/supported capability | Mirrored/deployed outside allowed scope |

### 7.1. Sample Intended-Use Statement

> `orders-api` is a **runtime image** for the orders service in staging/production, supporting only tested `linux/amd64` and `linux/arm64`. Containers must run non-root, non-privileged, without host runtime socket mounts, using only approved secrets/networks. Releases require valid digests, signatures/provenance/SBOMs per policy. Never use as a builder or debug utility image.

A `purpose=production` label is **descriptive**, not access control. Enforcement requires CI gates, registry permissions, Kubernetes admission, and runtime inventory. A debug image packed with shells and network tools *can* technically run in production, yet must not be *permitted* to.

## 8. OCI Labels/Annotations for Non-Sensitive Information

### 8.1. Common Keys

| OCI Key `org.opencontainers.image.*` | Description | Note |
|---|---|---|
| `title` | Artifact name | Does not replace catalog |
| `description` | Description | Avoid sensitive details |
| `version` | Application version | Not a digest |
| `created` | Creation timestamp | Self-declared claim; check CI |
| `source` | Repository URL | Does not prove origin |
| `revision` | Source commit | Verify against provenance |
| `authors` | Creator person/team | Does not replace on-call |
| `vendor` | Provider | Verify publisher |
| `licenses` | License | Does not replace legal/license review |
| `documentation`, `url` | Docs/website | No credentials |
| `base.name`, `base.digest` | Referenced base image | Reconcile with build materials |

OCI annotations can live on manifests/indexes/descriptors, whereas Dockerfile `LABEL` sets **image configuration labels**. Even with matching keys, `docker image inspect .Config.Labels` does not display all annotations stored on an image index.

### 8.2. Illustrative Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1
# In production, replace base with an approved version/digest.
FROM gcr.io/distroless/static-debian12:nonroot

ARG BUILD_DATE
ARG SOURCE_REVISION
ARG APP_VERSION
LABEL org.opencontainers.image.title="orders-api" \
      org.opencontainers.image.description="Orders API runtime" \
      org.opencontainers.image.source="https://git.example.invalid/team/orders-api" \
      org.opencontainers.image.vendor="Example Engineering" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${SOURCE_REVISION}" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.documentation="https://docs.example.invalid/orders-api"

COPY --chown=0:0 ./dist/orders-api /orders-api
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/orders-api"]
~~~

`${APP_VERSION}`, `${SOURCE_REVISION}`, and `${BUILD_DATE}` expand the three `ARG`s passed by the build pipeline; Section 12.2 illustrates passing them from CI. Pipelines must supply commits/releases/timestamps from trusted sources and validate inputs; never treat `ARG` values as verification proof. A separate build stage must compile `dist/orders-api` with matching platform/runtime/CA/TLS and real licensing. Never put tokens into `ARG`, `ENV`, or labels.

### 8.3. Why Labels Alone Are Insufficient Evidence

~~~dockerfile
LABEL org.opencontainers.image.source="https://git.example.invalid/team/trusted" \
      org.opencontainers.image.revision="deadbeef" \
      org.opencontainers.image.authors="Trusted Team"
~~~

Anyone permitted to build an image can write those claims. Only when **provenance matches the exact subject digest, carries a trusted identity signature, and points to an approved source/workflow** does the organization have genuine verification.

**Never place into image metadata:** API tokens, private keys, registry passwords, URLs containing credentials/query tokens, personal data, or sensitive internal infrastructure details. Anyone authorized to pull the image can inspect metadata—publicly if the registry is public.

## 9. Read-Only Metadata Inspection Commands

For images existing in an engine or registry you are authorized to query:

~~~bash
# Replace <image-ref> with an actual approved reference.
docker image inspect <image-ref> \
  --format 'ID={{.Id}} OS={{.Os}} Arch={{.Architecture}}'
docker image inspect <image-ref> \
  --format '{{json .Config.Labels}}'
docker image inspect <image-ref> \
  --format '{{json .RepoDigests}}'

# Can query registry; requires permissions and buildx support.
docker buildx imagetools inspect <image-ref>
~~~

- `.Id` is usually the config digest, not equal to the OCI index digest.
- `RepoDigests` can be empty or incomplete depending on how the image was built/imported/pulled.
- `Config.Labels` reflects builder-declared metadata.
- `imagetools inspect` displays manifest/index/platform descriptors depending on tool/version capabilities.
- Redact internal hostnames before sharing outputs.

### 9.1. Metadata Lives Across Multiple Systems

| System | Value | Limitation |
|---|---|---|
| Config labels/index annotations | Bound to artifact content | Self-declared, format-dependent |
| Registry tags/descriptions | Easy discovery and release tracking | Mutable; requires IAM/audit |
| Build provenance | Builder, source, materials | Must verify identity/subject |
| SBOMs, scanners/VEX | Components and point-in-time risk | Coverage limits |
| Service catalog | Owner, intended use, approvals | Needs organizational upkeep |
| Runtime inventory | Which digest workloads actually run | Does not replace origin evidence |

## 10. Build Provenance and Trust Policies

Provenance typically records **subject digest**, builder identity, build definition/recipe, source materials (repo/commit/base), secret-free invocation parameters, and run metadata. Frameworks like **SLSA provenance** and **in-toto attestations** enforce versioned schemas/guarantees; never call a self-named JSON file "SLSA compliant."

~~~mermaid
flowchart LR
    S["Protected source/ref"] --> B["Trusted CI builder"]
    B --> D["Image digest"]
    B --> P["Provenance attestation"]
    D --> V{"Verifier: signature + identity + subject + policy"}
    P --> V
    V -->|"PASS"| R["Release/admission"]
    V -->|"FAIL"| Q["Block/quarantine"]
~~~

### 10.1. What to Verify?

1. Which digest does the attestation subject match: index or platform manifest?
2. Is the builder/signer identity organization-approved?
3. Do source repository, protected branch/tag, commit, and workflow match?
4. Are base/dependency materials recorded and reconciled?
5. Who can edit workflows, runners, or issue signing credentials?
6. Are key/identity rotation/revocation, timestamps, and evidence retention handled?
7. Can evidence still be fetched after registry migrations or tag deletions?

**A valid signature does not guarantee trustworthy provenance** if the builder was compromised or allowed to build from untrusted sources. Trust relies on source policies, builder isolation, and CI permissions together.

## 11. Signatures, SBOMs, and Scans Complement Each Other

| Evidence | Answers | Does Not Automatically Guarantee |
|---|---|---|
| Signature | Identity/key signed the digest | Safe code or authorized signer |
| Provenance | Claims regarding builder, source, inputs | Honest builder if untrusted |
| SBOM | Detected software components | Zero missed components |
| CVE scan/VEX | Vulnerabilities/impact at assessment time | Remains valid after new advisories |
| Runtime `imageID` | Image runtime reports running | Trusted image origin |

When using Sigstore/cosign or equivalent tools, verify **cryptographic validity, signer identity or key/certificate issuer, subject digest, and trust policy**, not merely "signature present." SPDX/CycloneDX SBOMs must bind to exact digests and platforms; static binaries or manually copied libraries can be missed by tools.

**CVE scans are point-in-time results.** The image stays static while new advisory databases shift risk status. Track digests, triage against real context, assign owners and deadlines, and never strip package metadata to make reports show fewer CVEs.

## 12. CI/CD Workflow: Recording Origin at the Right Moment

### 12.1. Step-by-Step Evidence

| Step | Action | Evidence to Retain |
|---|---|---|
| Source review | Approve commit/ref, dependencies, and Dockerfile | Repository, revision, protected ref, reviewer |
| Build | Pick base digest, toolchain, and platforms | Builder identity, CI run, recipe, materials |
| Package | Produce OCI manifest/index | Registry and digest by exact object type |
| Analyze | Generate SBOM, CVE/secret/license scans | Tool/version, subject digest, report timestamp |
| Sign/attest | Sign artifact and publish provenance | Signer identity, trust chain, subject |
| Publish | Push image to approved repository | Registry event, push identity, release record |
| Promote | Advance staging → production | Approval, source/target digests if mirrored |
| Deploy | Admission verification, launch Pods | Pod spec, observed `imageID`, environment |
| Operate | Re-scan, track advisories and usage | Owner, CVE status, workload inventory |
| Retire | Verify zero active usage, handle retention | State transition, evidence, approval |

~~~mermaid
flowchart TD
    A["Reviewed source commit"] --> B["Trusted CI builder"]
    B --> C["Image digest + SBOM + provenance"]
    C --> D["Sign/attest exact subject"]
    D --> E{"Owner, source, builder meet policy?"}
    E -->|"No"| Q["Quarantine / review"]
    E -->|"Yes"| F["Publish to registry"]
    F --> G{"Scans/licenses/exceptions pass?"}
    G -->|"No"| H["Fix or time-bounded exception"]
    G -->|"Yes"| I["Promote approved digest"]
    I --> J{"Admission verify?"}
    J -->|"No"| K["Block + notify owner"]
    J -->|"Yes"| L["Deploy + record observed digest"]
    L --> M["Runtime monitoring / updates"]
~~~

This is a **reference flow**, not mandating a fixed tool sequence across all CI systems. Some pipelines sign post-push; others attach SBOMs/attestations as OCI referrers; what matters is **matching subject digest, signer identity, source materials, and trust policy**.

### 12.2. Source Revisions Must Come from Trusted Workflows

Illustrative CI command using Docker buildx (do not run directly without appropriate permissions and registry):

~~~bash
# CI variables here must come from a protected pipeline;
# use non-secret values only.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --build-arg SOURCE_REVISION="$CI_COMMIT_SHA" \
  --build-arg APP_VERSION="$RELEASE_VERSION" \
  --build-arg BUILD_DATE="$BUILD_TIMESTAMP_RFC3339" \
  --tag registry.example.invalid/team/orders-api:"$RELEASE_VERSION" \
  --push .
~~~

**Required additions before production:**

1. Builder holds scoped push access inside an approved trust boundary.
2. Pin base image digests and lock dependencies via lockfiles.
3. Never pass CI tokens into `--build-arg`, `LABEL`, or build logs.
4. Capture the **real digest** post-build, not just the tag.
5. Emit SBOMs/provenance/signatures per builder/registry support and verify exact subjects.
6. Run multi-platform manifest checks, integration tests, and vulnerability policy gates.
7. Never let untrusted PRs trigger release jobs holding production signing/push credentials.

Flags like `--provenance` and `--sbom` vary in syntax/behavior by Docker Buildx/BuildKit version; **never assume** a pipeline emits full evidence automatically without inspecting output.

### 12.3. Sample Release Record

~~~text
Release ID:             rel-241
Source repository:      <approved-repository>
Source revision:        <reviewed-commit>
Workflow/build run:     <traceable-run>
Builder identity:       <trusted-CI-identity>
OCI index digest:       sha256:<index-digest>
Platform manifests:     amd64=sha256:<a>; arm64=sha256:<b>
SBOM/provenance refs:   <artifact-references>
Signature verification: PASS under policy <policy-version>
Business/technical owner: <owners>
Purpose:                production runtime API
Approval:               <identity-and-timestamp>
~~~

Records must be auditable, secret-free, and link to evidence remaining accessible even after tags shift. `PASS` is meaningful only alongside **policy version, identity, subject, and verification time**.

## 13. Identifying What Image Actually Runs on Kubernetes

### 13.1. Requested Image and Observed Image Are Two Views

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: app
          image: registry.example.invalid/team/orders-api@sha256:<approved-digest>
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

This YAML is **illustrative**; replace the placeholder digest with a valid digest. Production workloads also require readiness/probes, resources, seccomp, secrets/volumes, networking, storage, and admission policies per application.

Three layers to reconcile:

1. `spec.containers[].image` is the deployer's **requested** image.
2. `status.containerStatuses[].imageID` is **runtime-reported** info on the used image, formatted per CRI/runtime.
3. Registry/OCI release records store **index/manifest/platform digests** and provenance/SBOM/signature evidence.

Never declare a mismatch via naive string comparison when the OCI index digest differs from the platform manifest digest or when runtimes format `imageID` uniquely. Normalize digest types and match against descriptors.

### 13.2. Read-Only Inspection Commands

On an authorized cluster/namespace:

~~~bash
kubectl get deployment orders-api -n demo -o yaml
kubectl get pods -n demo -l app=orders-api -o wide

# Replace orders-api-example with a real Pod name.
kubectl get pod orders-api-example -n demo \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.image}{"\n"}{end}'

kubectl get pod orders-api-example -n demo \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.imageID}{"\n"}{end}'
~~~

If a Pod is pending/pulling, status fields may be absent. Remember to inspect `initContainers`, sidecars, debug ephemeral containers, and other workloads such as Jobs/CronJobs/DaemonSets. Those images also need ownership/provenance, not just the main container.

### 13.3. Admission Evaluates at Specific Lifecycle Points

Admission policies evaluate at Pod creation/update per cluster design. They **do not continuously re-scan images** when CVE databases update. With mutable tags, tag contents can shift between Pod creations; combine digest pinning, registry controls, and runtime inventory to catch drift.

**Combine:** pre-deploy trust/admission, live runtime `imageID` tracking, post-deploy re-scans/advisories, and automated reactions when digests are quarantined/deprecated.

## 14. Third-Party and Base Images: Who Is Accountable?

### 14.1. Upstream Evaluation Questions

- Do the publisher/registry/repository genuinely belong to the vendor?
- Are signer identity and provenance trustworthy per policy?
- Are the exact OS/runtime/platform versions vendor-supported?
- Are security advisories, SBOMs (or independent inventory), and patch cadences provided?
- Do licensing and mirror/redistribution rights fit?
- What host privileges, `hostPath`/sockets, secrets, or egress does the image demand?
- If the vendor drops support, who internally owns replacing it?

**A vendor-signed image still needs an internal owner** and reviews of intended use, runtime privileges, and CVEs.

### 14.2. Tracing Base Images Downstream

~~~text
Base image digest X
  |
  +-- orders-api digest A    [production]
  +-- payments-worker B     [staging]
  +-- reporting-api C       [deprecated]
~~~

When base X gets an advisory, catalogs/provenance must locate dependent images and downstream owners. Runtime SBOMs also help identify affected packages; **build dependencies** and **packages remaining in final images** can differ under multi-stage builds or static linking.

### 14.3. Mirroring Must Not Erase Origin Trails

When mirroring public images into internal registries, record upstream digest, target digest, copy method, verified signatures/provenance/SBOMs, and advisory feeds. Never replace the third-party publisher with an internal name merely because the registry hostname changed.

## 15. Threat Model for Metadata and Provenance

| Attack / Error Vector | Signal | Why Labels Are Not Enough | Control |
|---|---|---|---|
| Spoofed source/revision image | Label carries valid URL yet attestation mismatches | Builder sets labels freely | Verify source/build identity/subject |
| `:prod` tag repointed to rogue digest | Registry event outside release window | Tags are mutable pointers | Immutable tags, IAM, digest pinning |
| Tampered CI workflow | Signed provenance from unusual workflow | Signer may hold overly broad rights | Protected branches, workflow policies |
| Signed by unallowlisted account | Valid signature from strange signer | Valid ≠ trusted | Identity allowlists, key rotation |
| SBOM misses binaries/native libs | Scanner reports unusually few CVEs | Incomplete coverage | Independent inventories, scan coverage audits |
| Owner left the team | CVE tickets go unowned | Author labels go stale | Catalog/on-call governance |
| Builder image used in production | Runtime holds unneeded compilers/tools | Purpose labels do not enforce | CI/release/admission policies |
| Mirror changes digest | Verification fails after copy | Subject bound to old digest | Source-target mapping and re-verification |
| Same commit, different digests | Unpinned base/deps | SHA alone omits materials | Lockfiles, base pinning, provenance |
| Credentials inside metadata | Tokens in history/labels | Metadata is readable | Secret mounts, scanning, rotation |
| Old scan PASS, new advisory | CVE disclosed post-release | Scans are point-in-time | Re-scans, patch SLAs, runtime inventory |

**Concrete threat scenario:** if an actor can push tag `:prod` without holding the release builder's identity, they can push a malicious image bearing the exact `source` label of the genuine image. Admission checking only names/tags/labels misses it; admission verifying digests, signer identities, provenance subjects, sources/workflows, and intended uses can block it.

## 16. Lifecycle: Build Today, Patch and Retire Tomorrow

### 16.1. Artifacts Need Governance After Release

Even with fixed digests, advisories/CVE DBs evolve, owners change teams, intended uses expand, legacy clusters keep running deprecated digests, and registry GC can break rollbacks. Catalogs therefore track states and history such as:

~~~text
candidate -> approved -> deprecated -> retired
                |
                +-> quarantined (during incidents)
~~~

State transitions require an approver, rationale, timestamp, environment scope, and plans for active workloads.

### 16.2. Playbook for Replacing a Base Image on a CVE

1. Confirm advisory/package/version and vendor impact.
2. Trace provenance/SBOMs to find all potentially affected downstream digests.
3. Map digests to owners/on-call and runtime deployments.
4. Assess exploitability/severity, create tickets, deadlines, or bounded exceptions.
5. Rebuild from patched base/dependencies via trusted CI → **new digest**.
6. Generate SBOM, provenance, signatures/scans for the exact new artifact.
7. Validate in staging/canary and admission; roll out the new digest.
8. Identify Pods still running old digests and schedule replacements.
9. Retire/quarantine old builds per retention and recovery rules.

**Never "patch" by modifying running containers or slapping on `patched=true` labels**: any code/layer change creates a new artifact identity requiring fresh evidence.

### 16.3. Balanced Retention Policies

| Artifact | Strategy |
|---|---|
| Active production digests | Never delete while workloads reference them |
| Recent releases for rollback | Retain per approved SLO/retention windows |
| Suspected malicious images | Quarantine; preserve forensic evidence per policy |
| Preview/PR images | Short TTL, blocked from production, zero secrets |
| Bases feeding many downstreams | Keep linked inventory and investigation copies |
| SBOMs/signatures/provenance | Retain for full audit windows even after tags are removed |

Never let garbage collection purge images strictly by tag age without checking active deployments and evidence retention windows.

## 17. Turning Metadata into Enforceable Controls

### 17.1. Three Gates

| Gate | Example Controls | Role |
|---|---|---|
| CI/build | Reviewed sources only, explicit owner/purpose, SBOM/provenance | Blocks unready artifacts from release |
| Registry/release | Push/promote restricted to release identities, control retag/delete | Prevents out-of-band artifact tampering |
| Admission/runtime | Verify digest/signature/provenance/purpose per namespace | Blocks policy-violating deploys; detects drift |

### 17.2. Policy Pseudocode (Not Runnable YAML)

~~~yaml
# Conceptual illustration only; DO NOT kubectl apply.
policy:
  imageReference: "pinned-by-digest"
  trustedBuilder: "approved-ci"
  trustedSourceRepos: ["team/orders-api"]
  requireSignature: true
  requireProvenance: true
  requireSbom: true
  requireAccountableOwner: true
  requirePurpose: "production-runtime"
  denyIf:
    - "owner-unknown"
    - "signature-subject-mismatch"
    - "image-quarantined"
    - "builder-only-image"
~~~

Implement using version-appropriate admission/verification tools (Kyverno/Gatekeeper/ValidatingAdmissionPolicy and supported image-verification plugins); **never treat pseudocode fields as real Kubernetes APIs**.

### 17.3. Handling Verifier Outages and Exceptions

When registries or verification services fail, define **fail-closed** behavior, bounded-TTL caching, or audited break-glass procedures; never let network errors silently degrade into "allow all images."

Exceptions require at minimum **specific digest**, namespace/environment/role, owner, risk assessment, compensating controls, expiry, justification, and replacement plan. Never grant permanent registry-wide wildcard exceptions merely because one vendor lacks attestations.

## 18. Measuring Image Governance Quality

Do not merely count images carrying labels. What matters is whether **actively used digests** carry complete metadata and verified evidence.

| Metric | Measurement | Decision Supported |
|---|---|---|
| **Ownership coverage** | Ratio of active digests with verified owner/on-call | Routes CVEs/incidents to right teams |
| **Provenance coverage** | Ratio of digests with attestations passing trust policy | Establishes build traceability |
| **Signature policy pass rate** | Ratio of release digests with valid signer/source/subject | Controls release integrity |
| **SBOM coverage** | Ratio of digests/platforms with SBOMs and reviewed coverage | Supports CVE/license governance |
| **Digest pinning rate** | Ratio of production workloads pinning digests vs. mutable tags | Curbs tag drift |
| **Unknown-purpose count** | Workloads running images without clear intended use | Catches misused artifacts |
| **Time to locate affected workloads** | Time to map all deployments running an incident digest | Measures traceability efficiency |
| **Patch/rebuild lead time** | Advisory publication to patched digest deployed | Measures update lifecycle speed |
| **Stale digest count** | Workloads still running deprecated/quarantined artifacts | Catches incomplete rollouts |
| **Expired exceptions** | Overdue exceptions still active | Cuts security debt |

**Avoid misleading metrics:** an `owner` label on a repository does not guarantee **every digest** inside has an active owner. A signed image never verified against trust policy does not count as "verified." Reports must state **sample scope, measurement date, and cluster/platform coverage**.

### 18.1. Dashboards Should Drive Action

For example, active digests with unknown owners should open tickets with platform + service catalog teams rather than just turning charts red. Quarantined digests should fire severity-ranked alerts listing clusters/namespaces/workloads, owners, and rollback targets. New scanner CVEs should link directly from findings to affected images, deployment locations, and patch SLAs.

## 19. Playbook When Suspecting an Image Swap or Unknown Origin

### 19.1. Simulated Timeline

~~~text
09:10 CI builds orders-api digest A from protected source tag.
09:15 Scanner records SBOM and PASS policy for digest A.
10:20 Registry audit logs tag :prod shifting A -> B.
10:25 Cluster launches new Pod referencing :prod.
10:35 Image B carries identical source/revision labels as A,
      yet provenance/signature fail trust policy.
~~~

From these facts alone, **you cannot conclude the Pod definitely runs B** without checking `imageID`, cache/pull policies, and OCI manifests. Equally, never assume B is safe because its labels mimic A.

### 19.2. Response Procedure

1. **Capture identities:** registry, tag history, index/manifest digests A/B, platforms, media types, timestamps, and retag actor.
2. **Verify origin:** signature/signer identity, provenance subject, source/ref/workflow, CI run, and build/push permissions.
3. **Scope live footprint:** list namespaces, workloads, Pods, init/sidecar/ephemeral containers, nodes, and observed `imageID`s; normalize digests.
4. **Contain:** halt rollouts per playbook, quarantine suspect digests or block via policy—never delete forensic evidence.
5. **Assess impact:** review accessible secrets/service accounts/cloud IAM, network egress, runtime events, data, and behaviors while B could have run.
6. **Recover:** roll back/deploy an approved digest, test readiness and state compatibility; rotate credentials if exposure is plausible.
7. **Fix root cause:** tighten push/retag rights, harden CI workflows, enforce signer/source/digest verification at admission, and alert on registry mutations.
8. **Post-incident review:** document timeline, confidence levels per finding, owners, incident report, policy updates, and re-verification evidence.

### 19.3. Preserving Evidence

| Layer | Evidence to Preserve |
|---|---|
| Registry | Tag events, manifest/index descriptors, IAM/push audits |
| Build/supply chain | Redacted CI logs, provenance, signatures, SBOMs, scan reports |
| Source | Commits, protected branches/tags, workflows, PRs/reviewers |
| Runtime | Pod UIDs, container IDs, `imageID`s, nodes/namespaces, events/logs |
| Identity | CI credential scopes, signer identities, cloud sessions, registry accounts |
| Governance | Owner rosters, release approvals, exceptions, patch histories |

Never paste private keys, tokens, kubeconfigs, or personal data into public reports. Whenever logs cannot confirm an action occurred, **mark it unverified** rather than assuming no intrusion occurred.

## 20. Safe Practice Labs

Exercises use hypothetical images or artifacts learners are authorized to inspect. Never push unapproved images to production registries, never test production retagging, and never run malware just to test policies.

### Lab A — Profiling an Active Image

Data:

~~~text
Repository: registry.example.invalid/analytics/report-worker
Tag: nightly
Digest: sha256:<digest>
Source: https://git.example.invalid/analytics/report-worker
Builder: ci/nightly.yml, run-752
Running in: namespace analytics-staging
SBOM: present
Signature: unclear
Last pusher: bot-ci
~~~

**Task:** build a complete table covering identity, source revision, builder identity, owner, intended use, platforms, evidence, and review date. Mark unknown fields `unknown/pending` with an assigned party to verify.

**Hint:** never treat `bot-ci` as product owner; never mark production approved when signer/owner/purpose/approval lack policy verification. Query the service catalog, CI owner, and registry audits.

### Lab B — Reading and Evaluating OCI Labels

~~~dockerfile
FROM alpine:3.20
LABEL org.opencontainers.image.source="https://git.example.invalid/team/orders-api" \
      org.opencontainers.image.revision="abc123" \
      org.opencontainers.image.authors="orders-team" \
      team.example.purpose="production"
COPY app /app
ENTRYPOINT ["/app"]
~~~

**Questions:**

1. Does this prove the image actually built from commit `abc123`?
2. Does the `purpose` label stop deployment to other environments?
3. Which evidence and catalog fields are required for release evaluation?
4. If a signature is valid yet signed by an unapproved signer, should deployment proceed?

**Answer:** No; labels are self-declared. Require digest/platform, protected source/ref, builder provenance, signer identity, SBOM/scans, owner, approved role, and release policy. Signatures from unknown signers fail trust policy even when cryptographically valid.

### Lab C — Tag and Scan Separated in Time

~~~text
T0: :prod -> digest A, scan PASS for A.
T1: actor repoints :prod -> digest B.
T2: Pod P1 was running before T1; Pod P2 is created after T1.
T3: Security asks which digest production is running.
~~~

**Questions:** does A's scan PASS apply to B? Are P1 definitely running A and P2 running B? Which data sources confirm?

**Hint:** never transfer A's scan to B. Never deduce Pod `imageID` solely from tag timelines because runtime caches, pull policies, resolution timing, and platforms vary. Collect Pod `status.containerStatuses[].imageID`, registry descriptors, release records, signers, and digest-bound scans.

### Lab D — Distinguishing Index, Manifest, and Config Digests

~~~text
OCI index:                 sha256:<INDEX>
linux/amd64 manifest:      sha256:<AMD64>
linux/arm64 manifest:      sha256:<ARM64>
image config for amd64:    sha256:<CONFIG_AMD64>
~~~

1. An amd64 cluster reports `sha256:<AMD64>`, while CI logged `sha256:<INDEX>`; is that automatically wrong?
2. Does an SBOM with subject `<AMD64>` apply automatically to `<ARM64>`?
3. Which digest type does `docker image inspect .Id` usually reflect?

**Answer:** Not wrong if the index contains that exact AMD64 manifest. A single-platform SBOM does not cover other platforms. `.Id` usually represents the config digest. Always record OCI object types when reconciling.

### Lab E — Valid Signature Does Not Guarantee Permission

| Artifact | Cryptographic Signature | Signer | Provenance / Purpose |
|---|---|---|---|
| A | Valid | Approved release CI | Protected source, `production-runtime`, matching subject |
| B | Valid | Unallowlisted account | Same source claim as A |
| C | None | Unknown | SBOM present, `build-test-only` |
| D | Valid | Approved vendor | Node security agent, dedicated node pool only |

**Task:** choose which image(s) **may be considered** for `orders-api`'s production namespace and list remaining conditions.

**Hint:** A can proceed pending scans/runtime policies. B fails signer trust, C fails signatures/purpose, and D is valid only within its **approved node-agent scope**, never as `orders-api`.

### Lab F — Base Image CVE and Downstream Ownership

~~~text
Base digest X receives a security advisory.
  A: orders-api production runtime, owner orders-platform.
  B: builder-toolchain used in CI, owner dev-tools.
  C: reporting-worker deprecated yet still running on a legacy cluster.
~~~

**Questions:** who receives tickets? How do you prove A/B/C actually contain the vulnerable package/path? Which evidence must rebuilds refresh? Why not delete C from the registry immediately?

**Hint:** trace owners and threat models per environment; check SBOMs/provenance/actual code paths instead of just base tag names. Rebuilds yield new digests and fresh evidence; C needs rollback protection and workload verification before registry deletion.

### Lab G — Designing an Admission Policy with Exceptions

Production requirements:

- Digest-pinned image signed by approved release CI identity.
- Protected provenance subject, source ref, and workflow.
- Catalog specifies owner, on-call, and `production-runtime` intended use.
- Subject-matched SBOM and current vulnerability/license policy checks.
- Quarantined images denied.

Write pseudocode and define behavior when verifiers are unavailable, vendor exceptions scoped by **digest/namespace/expiry**, approvers, and exception termination. Never convert pseudocode into directly `kubectl apply`-able manifests without verifying exact policy-engine APIs.

### Lab H — Retag Incident Tabletop

Using Section 19.1's timeline, assign Product Owner, CI Platform, Security, and SRE roles:

1. Who pauses rollouts and who quarantines tags/digests?
2. How do you locate **every Pod** running B, including init/sidecar containers?
3. Which evidence verifies whether B built from approved source/CI?
4. If Pod B could read secrets, what triggers credential rotation?
5. When rolling back to A, what readiness, state compatibility, and registry availability checks apply?

**Deliverable:** timeline, evidence table, owners per action, remaining uncertainties, and incident closure criteria.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Tag `prod` means approved." | Tags are pointers; require digests, trust verification, and approvals. |
| "Label `source` proves code origin." | Labels are builder-declared; verify provenance/CI identities. |
| "The last pusher is the product owner." | Pushers, owners, and approvers can be distinct parties. |
| "Putting an author email is enough for on-call." | Maintain active routing inside the service catalog. |
| "A signed image is always safe." | Verify exact signer, subject, origin, scans, and policies. |
| "Signed provenance means the builder cannot be compromised." | Still harden workflows, runners, identities, and inputs. |
| "SBOMs list every binary and library." | Coverage varies with scanners and packaging methods. |
| "An amd64 SBOM covers arm64 automatically." | Platform manifests differ; check explicit subjects. |
| "Digest pinning patches CVEs automatically." | Digests freeze bytes; rebuilds must generate new digests. |
| "Same commit guarantees the same digest." | Base/deps/toolchain/metadata/platforms can vary. |
| "Internal mirrors are automatically trustworthy." | Verify upstream origin and source-target digest mappings. |
| "Label `purpose=prod` enforces deployment rules." | Enforcement requires CI/admission/registry policies. |
| "Change owner by editing the signed image." | Changing bytes changes digests; keep mutable owners in catalogs. |
| "Last week's scan covers every digest sharing the tag." | Scans bind to specific subjects and timestamps. |
| "Check only the main container." | Init, sidecar, and ephemeral containers run images too. |
| "`docker image inspect .Id` is always the index digest." | Usually the config digest. |
| "Passing admission once suffices forever." | Requires continuous re-evaluation and runtime inventory. |
| "Quarantining means deleting the image immediately." | Can destroy forensic/rollback artifacts; follow retention policy. |

## 22. Traceable Image Governance Acceptance Checklist

- [ ] Every runtime image has explicit repository, digest, OCI object type, and platforms.
- [ ] Source repo, commit, protected ref, build run, and builder identity come from verifiable systems.
- [ ] Base images/materials record digests and upstream links for CVE tracing.
- [ ] Product/technical owner, CI/platform owner, security approver, and active on-call routing exist.
- [ ] Intended use defines image role, environments, platforms, data class, privilege, and network rules.
- [ ] OCI labels/annotations follow conventions and contain zero tokens, private keys, or sensitive data.
- [ ] Pipelines protect workflows/runners, push/sign rights, and release credentials.
- [ ] Signatures verify signer identity, subject digest, and trust policy—not mere existence.
- [ ] Provenance subjects, builders, sources, and materials are reconciled with documented evidence limits.
- [ ] SBOMs bind to exact digests/platforms, cover runtime images, and undergo coverage reviews.
- [ ] CVE/license exceptions carry owners, deadlines, and rationale; re-scans run on new advisories.
- [ ] Release records log tag→digest, platforms, approvals, timestamps, and policy versions.
- [ ] Registries enforce least-privilege IAM, immutability/retention, and audits where supported.
- [ ] Production workloads pin digests per policy and reconcile `spec.image` with observed `imageID`.
- [ ] Inventory spans main/init/sidecar/ephemeral containers, Jobs/DaemonSets, and node agents.
- [ ] Admission policies enforce signer/source/purpose/owner with governed break-glass paths.
- [ ] Vendor images document upstream publisher, licensing, advisories/support, and internal accountable owner.
- [ ] Mirrors record source-target digest mappings and re-verify evidence.
- [ ] Deprecated/quarantined digests trigger runtime detection and replacement plans.
- [ ] Owner handoffs, incident response, and retention carry audit trails and accountable decision-makers.

## 23. Summary

**Origin** tells you where an image came from and how it was built. **Ownership** establishes who patches, approves, supports, and revokes it. **Intended use** defines where and under what rules the artifact may run. **Digests and verified evidence** anchor those assertions to real artifacts and running workloads.

In **DEVSECOPS_CONTAINER_SECURITY**, traceability flows from **source revision → builder/workflow/materials → OCI digest → SBOM/provenance/signatures → registry promotion → Kubernetes observed `imageID` → owner and lifecycle**. Image labels help describe, catalogs govern accountability, and CI/admission/trust verification plus runtime inventories enforce policy. No single layer replaces the others.

During an incident, instead of asking only "what tag is this?", ask: **"Which exact digest is affected, who built and signed it, from which source, where is it running, who owns it, and what evidence proves each answer?"**

## Reference Materials

1. [OCI Image Specification](https://github.com/opencontainers/image-spec): image configuration, manifests/indexes, labels/annotations, digests.
2. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry APIs, manifest/blob references, and artifact/referrer mechanics by version.
3. [Docker — Manage labels](https://docs.docker.com/engine/manage-resources/labels/): image labels and metadata conventions.
4. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `LABEL`, `ARG`, `FROM`, and build variable sources.
5. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): build provenance/SBOMs with BuildKit.
6. [SLSA](https://slsa.dev/): threat model and build provenance framework.
7. [in-toto](https://in-toto.io/): supply-chain attestations.
8. [Sigstore — Cosign](https://docs.sigstore.dev/cosign/): signing and verifying container artifacts.
9. [SPDX Specification](https://spdx.dev/): SBOM/source metadata standard.
10. [CycloneDX](https://cyclonedx.org/): SBOM format and supply-chain components.
11. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, tags, digests, pull policies.
12. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): pre-execution policy enforcement points.
13. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image, registry, and runtime risk governance.

> **Practical note:** attestation signing/export syntax, OCI referrers, index annotations, runtime `imageID`s, and admission verification depend on builder, registry, CRI, and Kubernetes versions. Hostnames, digests, and records in this lesson are illustrative mocks. Before production, validate against real artifacts, enforce explicit identity/trust policies, keep secrets out of metadata, and maintain rollback, update, and evidence-preservation workflows.
