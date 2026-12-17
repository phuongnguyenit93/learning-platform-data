# SBOM Storage, Access Control, and Version-Based Updates

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chapter:** Component Inventory  
> **Focus:** Governing container image SBOMs (Software Bill of Materials) across the entire release lifecycle: where to store them, who can read/write them, which version they bind to, when to generate a new revision, and how to verify them on Kubernetes.

## 1. Learning Objectives and Real-World Problem

After this lesson, you can:

1. Explain why an SBOM is a **versioned release artifact with a lifecycle**, not a JSON file generated once and forgotten.
2. Design an SBOM storage layout indexed by **image digest, CPU architecture/platform, build/release**, and sensitivity tier.
3. Establish access control principles for viewers, scanners, release systems, auditors, and external partners.
4. Determine when to **generate a new SBOM**, when only vulnerability scan results or VEX need updating, and how to preserve history.
5. Complete a lab generating two CycloneDX SBOMs, creating a digest-bound manifest record, comparing changes, and verifying integrity.
6. Correlate stored SBOMs with actual images deployed on Docker/Kubernetes and build a release verification checklist.

**Scenario:** A team releases `payment-api:1.7.0` and saves `sbom.json` on a shared directory. Two weeks later, the image is rebuilt to update the base image while keeping the `1.7.0` tag. `sbom.json` is overwritten with the new file, while some Kubernetes Pods are still running the old image digest. When a library advisory arrives, the team cannot accurately answer:

- Which image build is running on each cluster, and which packages does it contain?
- Which SBOM corresponds to each digest, and for `linux/amd64` or `linux/arm64`?
- Who modified the SBOM, and is the previous version intact for investigation?
- Are partners allowed to view the entire SBOM, including internal package names and private repository URLs?

The solution requires **immutable identification, storage, access control, history, and verification**. This is an essential part of container supply-chain security, complementing vulnerability scanning, image signing, registry protection, secrets management, and runtime monitoring.

## 2. What Is an SBOM and Which Versions Must Actually Be Managed?

An SBOM describes the software components that make up a product, such as OS packages, application libraries, versions, package identifiers, and dependency relationships. Two widely used format ecosystems are **CycloneDX** and **SPDX**.

A useful SBOM typically provides:

| Information Group | Examples | Why It Matters |
|---|---|---|
| Product identity | Image repository, image digest, build ID, source revision | Binds the SBOM to a specific artifact |
| Components | `openssl`, `musl`, Java/Node/Python libraries | Answers "is this component present?" |
| Versions & identifiers | Version, PURL, CPE where available | Matches vulnerability feeds and license data |
| Dependency graph | Application → library → transitive library | Analyzes impact paths |
| Generation metadata | Tool, tool version, timestamp, method | Evaluates origin and completeness |
| Related provenance | Commit, pipeline, builder, subject digest, signature/attestation | Prevents misbinding or tampering |

**An SBOM is not a CVE report.** An SBOM answers **"what is the image made of?"**. A vulnerability scanner answers **"according to data sources at scan time, which components have findings?"**. VEX (Vulnerability Exploitability eXchange) records assessments of whether a vulnerability affects or is exploitable in the product context. A newly published CVE today usually requires **re-scanning** the existing SBOM rather than expecting the actual contents of the old image to change.

### 2.1. Four Types of "Version" Easily Confused

| Version Type | Meaning | Examples |
|---|---|---|
| **Product version / image tag** | Label assigned by the release team; mutable | `payment-api:1.7.0`, `:stable` |
| **Image digest** | Content-based identifier of a manifest/image; identifies the exact artifact | `registry.example.invalid/team/payment-api@sha256:<digest>` |
| **Component version** | Version of each individual package listed in the SBOM | `openssl 3.x` |
| **SBOM document / spec version** | Revision of the SBOM document and format schema version | CycloneDX `specVersion`, separately managed document revision |

Another critical dimension is the **SBOM generator/pipeline version**. For the exact same image digest, two runs using different tools or analysis flags can yield different SBOM contents. This is a **revision of the inventory record**, not a change in the image itself.

### 2.2. Tags Can Move; Digests Are the Primary Binding Key

Suppose initially:

```text
registry.example.invalid/team/payment-api:1.7.0
    └── sha256:AAAA... (build on day 01)
         └── SBOM-A
```

After a rebuild:

```text
registry.example.invalid/team/payment-api:1.7.0
    └── sha256:BBBB... (build on day 15)
         └── SBOM-B
```

If only `sbom-1.7.0.json` is stored and overwritten, SBOM-A disappears while un-upgraded hosts may still run digest A. **Safe convention:** every immutable artifact must have its SBOM bound by **digest**, while tags serve only as lookup metadata.

For multi-architecture images, distinguish:

- **OCI image index / manifest list digest:** represents the set of manifests across platforms.
- **Per-platform manifest digest:** references a specific image such as `linux/amd64` or `linux/arm64`.
- **Scan scope:** scanning one platform does not prove the SBOM covers all platforms in the index.

If generating a single aggregate SBOM for multi-architecture images, explicitly describe the platforms and manifests covered. Avoid assigning an `amd64` SBOM to `arm64` workloads.

## 3. Traceable SBOM Record Model

Not all of the fields below need to live inside the CycloneDX/SPDX payload itself. Some may live in a **release manifest, provenance, or inventory index**. What matters is that the system links them consistently.

| Index Field | Example | Meaning |
|---|---|---|
| `product` | `payment-api` | Product name |
| `environment` | `production` | Distribution environment |
| `imageReference` | `registry.example.invalid/team/payment-api@sha256:...` | Analyzed artifact |
| `imageDigest` | `sha256:...` | Primary lookup key |
| `platform` | `linux/amd64` | Scanned platform |
| `sourceRevision` | Specific Git commit | Source code revision |
| `buildId` | Pipeline ID | Build execution |
| `sbomFormat` | `CycloneDX JSON` | Format |
| `schemaVersion` | Actual CycloneDX/SPDX version | How to parse the document |
| `generator` | `Syft + tool version` | Generating tool |
| `generatedAt` | UTC timestamp | Observation time |
| `sbomRevision` | `1`, `2` | Publication/correction revision for the same subject |
| `sbomSha256` | SHA-256 of the SBOM file | Byte-level integrity verification |
| `attestationRef` | Signature/attestation evidence identifier | Traceability and verification |
| `accessClass` | `internal` or `public-redacted` | Read authorization tier |
| `retentionClass` | `release-retain` | Retention lifecycle |
| `status` | `active`, `superseded`, `quarantined` | Document lifecycle status |

**Illustrative JSON index example, not a standard CycloneDX/SPDX SBOM:**

```json
{
  "product": "payment-api",
  "release": "1.7.0",
  "imageReference": "registry.example.invalid/team/payment-api@sha256:<resolved-digest>",
  "imageDigest": "sha256:<resolved-digest>",
  "platform": "linux/amd64",
  "sourceRevision": "<git-commit-sha>",
  "buildId": "release-572",
  "sbomFormat": "CycloneDX JSON",
  "schemaVersion": "<version-of-generated-document>",
  "sbomRevision": 1,
  "generatedAt": "<UTC-timestamp>",
  "sbomSha256": "<sha256-of-sbom-file>",
  "sbomPath": "sbom.cdx.json",
  "accessClass": "internal",
  "status": "active"
}
```

Use verified real values in releases; angle-bracketed strings are placeholders.

### 3.1. Immutability and Correction Principles

- An SBOM published with a digest should be **stored immutably** with its checksum/signature.
- If a missing package is discovered due to a scanner bug or dependency relationships need augmentation, publish a **new revision** for the same image digest; retain the old document marked `superseded` with the reason for change.
- Never edit a signed SBOM file and keep the old signature. Any byte modification requires updating the hash and corresponding signature/evidence.
- Do not overwrite SBOM history just to "show only the latest component table": provide a query for the **latest accepted revision** while preserving historical access.
- Distinguish `superseded` (a better revision exists) from `revoked/quarantined` (untrusted data, must not be used as acceptance evidence).

## 4. Where to Store SBOMs? Three Practical Models

### 4.1. Storing Alongside Releases in Artifact/Object Storage

**Illustrative** directory tree; use full digests in production:

```text
sbom-archive/
  payment-api/
    sha256-<image-digest-A>/
      linux-amd64/
        sbom-r1.cdx.json
        manifest-r1.json
        sbom-r1.signature
        sbom-r2.cdx.json
        manifest-r2.json
    sha256-<image-digest-B>/
      linux-amd64/
        sbom-r1.cdx.json
        manifest-r1.json
```

Advantages: easy to enforce retention, versioning, checksums, granular access control, and long-term storage; well-suited for audit archives and offline backups.

Risks: easy to decouple the SBOM from the image if organized only by tag; paths and indexes must be kept consistent. If object storage supports versioning and WORM/object lock, enable them per policy to protect finalized records. **Encryption at rest does not replace RBAC and integrity controls.**

### 4.2. Attaching SBOMs in an OCI Registry by Image Digest

An SBOM can be stored as an OCI artifact linked to a subject equal to the **image digest** using OCI referrers (when supported by the registry/CLI). Benefits:

- Image consumers can discover the matching SBOM artifact without guessing filenames.
- Can live in the same registry ecosystem alongside signatures, attestations, or supplementary artifacts.
- Organizations can manage distribution and auditing uniformly per image artifact.

Limitations to verify:

- Not every registry, proxy, mirror, or runtime supports and replicates **OCI referrers** in the same way.
- A copy/mirror command that transfers only the image manifest might not copy SBOMs/referrers; verify this explicitly.
- An SBOM attached by digest is not automatically signed or trustworthy. **Verify provenance/signatures and issuer policy**.
- ACLs for attached artifacts may differ from image permissions; test with a pull-only account to confirm whether it can read the SBOM.

Illustrative ORAS example (syntax per ORAS CLI supporting `attach/discover`; run only in an authorized lab registry):

```bash
# These variables must be populated with real artifacts in the lab.
IMAGE_DIGEST_REF="registry.example.invalid/team/payment-api@sha256:<digest>"
SBOM_FILE="sbom.cdx.json"

oras attach \
  --artifact-type application/vnd.cyclonedx+json \
  "$IMAGE_DIGEST_REF" \
  "$SBOM_FILE":application/vnd.cyclonedx+json

oras discover "$IMAGE_DIGEST_REF"
```

**Do not run the placeholder example verbatim.** Choose a test registry supporting OCI referrers, authenticate with an identity permitted to write artifacts, and check documentation for the installed ORAS version. `discover` output only shows a linked referrer artifact; meeting security requirements still requires fetching and verifying content, hashes, signatures, and access policies. Attaching is a registry write operation, so explicit authorization is required beforehand.

### 4.3. Storing in a Git Repository Alongside Source Code

Suitable for **source-tree SBOMs** or small illustrative samples requiring change review. However:

- Git is not an ideal store for thousands of large image SBOMs or files containing sensitive metadata.
- If an image SBOM is tracked by filename rather than digest, Git branches/tags may not match the artifact actually running.
- History retains previously exposed contents; deleting a file in a newer commit does not purge prior copies.
- There is no need to commit auto-generated SBOMs for every build when a well-audited registry or artifact store is available.

**Recommendation:** choose one **primary store** (registry artifacts or object storage), a query index keyed by digest/platform, and a controlled history archive. You may combine the registry for distribution with immutable object storage for long-term archival.

## 5. Classifying SBOM Sensitivity Before Granting Access

An SBOM is not a secrets list, yet it can disclose:

- Package names, outdated versions, or internal private packages.
- Repository names, dependency URLs, build paths, and organizational metadata.
- Dependency graphs revealing internal architecture.
- License metadata, authors, build tools, and environment details.
- Secrets accidentally embedded into SBOM metadata by generators (a defect that must be remediated).

| Illustrative Label | Use Case | Sharing Approach |
|---|---|---|
| **Public** | SBOM for a publicly released product, metadata reviewed | Grant public read access per policy; still protect integrity |
| **Partner** | SBOM for partners/customers with defined scope | Portal or read-only token per contract, with audit logging |
| **Internal** | Internal images, private packages, system topology | Granted only to engineering, scanners, SRE, security, and auditors |
| **Restricted** | SBOM exposing sensitive structures or awaiting review | Store with tight ACLs, encryption, and pre-sharing checks |

These are examples for drafting internal policy, not a mandatory standard taxonomy.

**Do not "hide secrets with Base64 inside an SBOM".** If an SBOM contains real tokens, private keys, or credentials: treat it as a **secret exposure incident**, revoke the credential, fix the upstream data source, and publish a clean SBOM revision. Do not simply relabel access to Restricted and keep using it.

For public SBOMs with redacted metadata, clearly state that it is a **modified distribution copy**, retain the link to the subject digest and full internal version, and do not claim the redacted copy has the same completeness as the original if components were removed.

## 6. Access Control: Who Can Read, Create, Approve, Publish, and Delete?

### 6.1. Role-Based Permission Matrix

| Role | Read SBOM | Create/Submit Draft | Publish Final Revision | Edit History/Delete | Notes |
|---|---|---|---|---|---|
| **CI build identity** | Per project | Yes, to staging area | Not directly if approval required | No | Short-lived token, scoped to one project |
| **Release publisher** | Yes | Yes | Yes, for approved subjects | No | Separate identity, protected branches/tags, policy gate |
| **Scanner/SCA service** | Yes within scope | Write separate scan reports only | No | No | Input SBOM is read-only |
| **Developer** | Per project | May submit proposals | Per review workflow | No | No permission to alter immutable records |
| **SRE/Platform** | Read deployed artifacts | Not needed | Not needed | No | Used for runtime investigation |
| **Security/Auditor** | Per duty, including history | May record separate audit findings | Usually no | No | Needs traceability of superseded revisions |
| **Partner/external** | Per contract or public | No | No | No | Authorized and filtered export if required |
| **Retention administrator** | Restricted by duty | No | No | Per special procedure | Deletion requires audit trail and approval |

**Separation of duties:** a job generating an SBOM from untrusted code should not simultaneously be able to delete historical records or alter its own "approved" status. A separate pipeline or identity should verify the artifact, release conditions, and provenance prior to publishing.

### 6.2. Commonly Overlooked Permissions

- **Listing** buckets/repositories can leak product names or paths even without file read access.
- **Overwriting** a signed SBOM is far more dangerous than creating a new draft revision.
- **Deleting** files and altering retention directly impacts investigation and compliance capabilities.
- **Modifying ACLs/policies** must be tightly restricted; an attacker could grant themselves access without immediately touching the SBOM.
- **Bulk downloading** can exfiltrate internal dependency maps; audit and rate-limit where appropriate.
- **Reading registry/artifact store credentials** is distinct from reading SBOMs; avoid giving write tokens to scanners.

### 6.3. Illustrative Policy Example for RBAC Design

```yaml
# POLICY PSEUDOCODE: NOT directly applicable Kubernetes RBAC or IAM.
sbomPolicy:
  project: payment-api
  storage: sbom-internal
  roles:
    ci-builder:
      allow: [create-draft]
      deny: [approve, publish, overwrite-release, delete]
    release-publisher:
      allow: [read-draft, publish-approved-revision]
      deny: [overwrite-release, delete]
    vuln-scanner:
      allow: [read-approved-sbom, write-scan-findings]
      deny: [write-sbom, change-acl]
    auditor:
      allow: [read-all-revisions, read-audit-log]
      deny: [publish, delete]
    partner:
      allow: [read-approved-public-export]
      deny: [list-internal, write-sbom]
```

Real implementations must map these permissions into object storage IAM, registry policies, artifact platform RBAC, and approval workflows. This is a **permission model** and provides no protection until configured on actual infrastructure.

### 6.4. Protecting Integrity and Provenance

- Compute `SHA-256` of files to detect byte tampering or corrupted transfers.
- Sign the SBOM, attestation, or provenance using mechanisms supported by the organization.
- During verification, check **who signed, trusted certificate/identity or key, subject digest, and validity/policy**, not just "mathematically valid signature".
- Maintain immutable or tamper-evident logs for creation, publication, sensitive reads, policy changes, and deletions.
- Maintain a response procedure for signing identity/key compromise: revoke trust, audit signed artifacts, and re-issue with a trusted identity.

**A hash does not prove authorship**; an attacker with write access to both locations can replace both the SBOM file and the hash string. Signatures and trust policies complement checksums and do not replace access control.

## 7. Version-Based SBOM Update Policy

### 7.1. Events Requiring a New SBOM

| Event | New SBOM Needed? | Reason |
|---|---|---|
| Build a new image digest (even if tag stays the same) | **Yes** | Artifact may differ |
| Change base image or update packages | **Yes** when a new image is produced | Component tree may change |
| Add/remove application dependencies | **Yes** when a new artifact is built | Changes components or relationships |
| Build image for another platform | **Yes**, or produce a document explicitly scoped to the new platform | OS packages may differ |
| Push an additional tag pointing to **the same digest** | Usually **no** | Artifact bytes unchanged; update alias/tag index |
| New CVE/advisory published | **Not necessarily** | Re-scan existing SBOM; issue separate CVE/VEX report |
| Vulnerability handling policy changed | **Not necessarily** | Update policy/VEX conclusions; keep inventory intact |
| Discover SBOM generator missed components in an old digest | **Yes, new SBOM revision** | Corrects inventory for the same subject, keeping history and rationale |
| Change SBOM schema version without changing the image | May publish a **new representation/revision** | Ensures consumer compatibility; do not mislabel as a new image |
| Retire/delete old image per retention policy | Do not create a new SBOM | Retain/purge SBOM per retention rules; consider investigation and audit needs |

**Key takeaway:** vulnerability report update timestamps may differ from SBOM update timestamps. Every scan report should record **evaluation timestamp, CVE source, and image/SBOM revision used**.

### 7.2. Lifecycle States of an SBOM

```mermaid
flowchart TD
    A["Source + image digest + platform"] --> B["Generate SBOM"]
    B --> C["Validate schema / component coverage / metadata"]
    C --> D{"Release policy pass?"}
    D -- "No" --> E["Quarantine draft + create issue"]
    D -- "Yes" --> F["Sign / attest + publish immutable revision"]
    F --> G["Index by digest / platform / release"]
    G --> H["Reader: scanner, SRE, audit, partner"]
    H --> I{"Image or document changed?"}
    I -- "New digest" --> A
    I -- "Inventory error for same digest" --> J["Generate new revision, keep old copy"]
    J --> C
    I -- "New CVE, same digest" --> K["Separate re-scan / VEX"]
    K --> H
```

### 7.3. Naming Conventions and History Retention

Example:

```text
product: payment-api
release: 1.7.0
digest-A, linux-amd64:
  r1 = created at release
  r2 = scanner bug fix, with rationale and approver
digest-B, linux-amd64:
  r1 = rebuild with patched base image
digest-B, linux-arm64:
  r1 = separate SBOM for another platform
```

When `r2` replaces `r1`, keep `r1` to answer "what did the release team know at that time?". Lookup portals may default to showing the latest **approved** revision while allowing auditors to inspect history.

### 7.4. Controlled Retention and Deletion

Design retention based on version support lifespans, contractual requirements, audits, incident investigation, and how long images may remain running in partner environments. Example internal policy:

- SBOMs for currently supported production versions: keep online and immutable.
- SBOMs for end-of-life releases: move to historical archive storage with restricted read access; retain per formal policy.
- Failed drafts: shorter retention, though release logs and policy violation trails are preserved for investigation.
- Post-retention deletion: requires an exact target list, dedicated deletion privileges, audit logging, and backup/mirror checks.

Do not apply a blanket "30 days for all SBOMs" simply because default CI artifacts expire. If a released image stays running longer, losing its SBOM weakens historical CVE investigation.

## 8. Designing a CI/CD Pipeline to Generate and Publish SBOMs

### 8.1. Recommended Workflow

1. Check out reviewed source; normalize lockfiles, dependency versions, and base images.
2. Build the image and push to a staging or release registry scope per policy.
3. Capture the **actual digest** returned by the registry/builder; verify target platforms built.
4. Generate the SBOM from the built artifact (typically scanning the registry image or OCI layout); do not rely on a source SBOM alone to claim all packages inside the image.
5. Validate schema and completeness per policy, check sensitive metadata, and verify PURL/version fields.
6. Create a binding record with `digest + platform + source revision + build ID + generator + hash`.
7. Sign/attest where applicable; have a separate release publisher verify publication criteria.
8. Publish an immutable revision to the OCI artifact registry/object store; update the index.
9. Scan the published SBOM for vulnerabilities, generating separate findings/VEX; check release policy.
10. Deploy workloads by digest; monitor status, enforce retention, and audit.

**Privilege separation:** untrusted PRs may generate temporary SBOMs for testing, but must never publish official revisions or overwrite release artifacts. Use read-only tokens for scanners and tightly scoped, short-lived tokens for publishers.

### 8.2. Pipeline Configuration Pseudocode

```yaml
# PIPELINE PSEUDOCODE: step names and syntax depend on the actual CI system.
release:
  trigger: protected-tag
  identity: short-lived-release-publisher
  steps:
    - checkout_verified_source
    - build_image
    - push_image_and_capture_digest
    - generate_sbom_for_each_target_platform
    - validate_schema_and_policy
    - redact_or_reject_unexpected_secret_metadata
    - create_subject_binding_manifest
    - sign_sbom_or_attest_provenance
    - publish_immutable_sbom_revision
    - verify_registry_referrer_and_access_policy
    - scan_sbom_for_vulnerabilities
    - deploy_using_approved_image_digest
    - verify_running_digest_and_inventory_lookup
```

Vulnerability scanning/checks may need to run **before allowing release or deployment** per actual policy; a pipeline should use a staging state, only publishing/signing approved labels once all required release gates pass. Pseudocode describes responsibilities and does not enforce those controls on its own.

### 8.3. Mandatory Release Checks

| Condition | How to Verify | Expected Result |
|---|---|---|
| Image has deterministic subject digest | Registry manifest / CI build output | Digest matches released image |
| Platform scope is explicit | Manifest/index and SBOM metadata | No amd64/arm64 mix-up |
| SBOM is schema-valid | Appropriate CycloneDX/SPDX validator | Readable by consumers |
| Critical components present | Check OS and application packages per image type | Not accidentally empty or missing an entire ecosystem |
| No leaked credentials | Secret scan and metadata review | No real secrets inside SBOM |
| Access controls enforced | Test separate reader/writer principals | Readers cannot edit or delete |
| Integrity evidence present | SHA-256, signature/attestation per policy | Verification passes for pinned digest |
| Old releases not overwritten | Attempt to publish duplicate revision name/key | Overwrite rejected by design |
| Historical lookup works | Query old digests and old revisions | Old SBOMs remain accessible |
| K8s references exact image | Pod imageID/digest | SBOM lookup returns the running artifact |

## 9. SBOMs on Kubernetes: Looking Up Actual Running Images

A Kubernetes Deployment may specify `payment-api:stable`, yet the runtime already pulled a specific digest. If the tag is updated, Pods do not necessarily switch images immediately in lockstep. Therefore:

1. Collect the configured image list from Pod specs.
2. Retrieve `imageID` from container status (along with image digest/registry info as appropriate).
3. Match the digest against the stored SBOM index.
4. Read the SBOM for the **actual image platform**; for multi-architecture indexes, resolve the manifest by node/platform.
5. Extend inventory to init containers, ephemeral containers (when present), Jobs/CronJobs/DaemonSets, and transient workloads.

**Read-only** example on a lab or authorized cluster:

```bash
# Requires kubectl and jq with permission to list pods across namespaces.
kubectl get pods -A -o json |
  jq -r '
    .items[] as $pod
    | (
        $pod.status.containerStatuses[]?,
        $pod.status.initContainerStatuses[]?,
        $pod.status.ephemeralContainerStatuses[]?
      )
    | [
        $pod.metadata.namespace,
        $pod.metadata.name,
        .name,
        .imageID
      ] | @tsv
  '
```

**How to read:** each line shows namespace, Pod, container, and the runtime-reported `imageID`. Some runtimes prepend prefixes like `docker-pullable://` or `containerd://`; do not assume the string always follows `repo@sha256:...`. Reconcile against registry manifests, image tags/RepoDigests, and platform as needed. If a container has not been created yet, `imageID` may be empty.

**Illustrative inventory layout:**

```text
namespace   pod                   container    imageID/digest
payments    payment-api-abc       app          sha256:<digest-A>
payments    payment-api-def       app          sha256:<digest-B>
logging     collector-xyz         agent        sha256:<digest-C>
```

If `digest-A` and `digest-B` come from two different rebuilds under the same tag, the index must return **two distinct SBOMs**. When a new CVE is announced, scanners can use these exact SBOMs to identify affected Pods without guessing by tag name.

### 9.1. Distinguishing Scan Time from Runtime

- **Build-time/image SBOM:** components packaged inside the image.
- **Runtime inventory:** running image, extra packages/configs mounted via volumes, dynamically installed utilities, and environment resources (if any) may require separate observation.

An image SBOM does not guarantee reflection of files or packages added after container startup. With policies prohibiting runtime filesystem writes and enforcing immutable deployments, divergence decreases, though SBOM scope should still be stated clearly.

## 10. Lab A — Generating SBOMs for Two Image Versions with Traceable Storage

**Objective:** generate two CycloneDX documents for different Alpine image versions, record digest, platform, and checksums, and observe inventory differences. Run on Linux/WSL or macOS with a Bash-compatible shell.

**Prerequisites:** Docker, `Syft`, and `jq` installed from trusted sources, `sha256sum`, and permission to pull public images. The lab requires network access to pull images; no private registry or production token is needed. Syft CLI syntax varies by version; if your local CLI differs, check `syft --help` for **the installed version**. All commands write files only inside a temporary lab directory.

### 10.1. Setup and Pull Two Versions

```bash
set -euo pipefail
umask 077

lab_dir="$(mktemp -d)"
echo "Thu muc lab: $lab_dir"

docker pull --platform linux/amd64 alpine:3.23
docker pull --platform linux/amd64 alpine:3.24

syft version
jq --version
```

Pulling by tag to observe differences suffices for the lab, though tags can change over time. We will **record the actual RepoDigest** to document which image was inventoried. In release systems, use verified digest references and store per-platform manifest digests separately.

### 10.2. Generate CycloneDX SBOMs and Storage Manifests

```bash
for ver in 3.23 3.24; do
  image_tag="alpine:$ver"
  prefix="$lab_dir/alpine-$ver"
  image_ref="$(docker image inspect "$image_tag" \
    --format '{{index .RepoDigests 0}}')"

  syft "docker:$image_tag" \
    -o "cyclonedx-json=$prefix.cdx.json"

  jq -e '
    .bomFormat == "CycloneDX"
    and (.components | type == "array")
  ' "$prefix.cdx.json" >/dev/null

  sbom_sha="$(sha256sum "$prefix.cdx.json" | awk '{print $1}')"

  jq -n \
    --arg image "$image_ref" \
    --arg platform "linux/amd64" \
    --arg sbom "alpine-$ver.cdx.json" \
    --arg sha256 "$sbom_sha" \
    --arg created "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" \
    '{
      imageReference: $image,
      platform: $platform,
      sbomFormat: "CycloneDX JSON",
      sbomRevision: 1,
      sbomPath: $sbom,
      sbomSha256: $sha256,
      generatedAt: $created
    }' > "$prefix.manifest.json"

  echo "Da tao SBOM va manifest cho $image_ref"
done
```

The generated files are **not secrets**, yet may contain dependency structure metadata. This lab uses public images; production systems must classify access permissions per policy.

**Technical note:** Docker's `RepoDigests` may be empty for locally built images or images not tied to a registry. If `index .RepoDigests 0` fails, capture the digest from verified push/registry manifest output. Also, a `RepoDigests` digest may point to a multi-platform index; the lab manifest explicitly records `linux/amd64` as the scan scope performed. Never assume it is a platform manifest digest without confirming.

### 10.3. Read Components and Diff Between Both Versions

```bash
for ver in 3.23 3.24; do
  jq -r '
    .components[]?
    | [.type, .name, (.version // "?"), (.purl // "-")]
    | @tsv
  ' "$lab_dir/alpine-$ver.cdx.json" \
    | sort -u > "$lab_dir/alpine-$ver.components.tsv"
done

echo "Khac biet thanh phan (dau < la ban cu, > la ban moi):"
diff -u \
  "$lab_dir/alpine-3.23.components.tsv" \
  "$lab_dir/alpine-3.24.components.tsv" || true

echo "Kiem tra manifest:"
jq . "$lab_dir/alpine-3.24.manifest.json"
```

**Expected:** A package list appears, likely showing version or component-set differences between the two base images. Exact counts and entries depend on the pulled images and Syft version. If no difference appears, verify digests and scan scope before concluding the two images are identical.

### 10.4. Verify Checksums

```bash
for ver in 3.23 3.24; do
  prefix="$lab_dir/alpine-$ver"
  actual="$(sha256sum "$prefix.cdx.json" | awk '{print $1}')"
  expected="$(jq -r '.sbomSha256' "$prefix.manifest.json")"

  if [ "$actual" = "$expected" ]; then
    echo "PASS checksum SBOM alpine:$ver"
  else
    echo "FAIL checksum SBOM alpine:$ver"
    exit 1
  fi
done
```

Checksums confirm the file has not changed relative to a manifest **you trust**. To defend against tampering with both files, manifests and SBOMs should live in an immutable store and/or be signed by a trusted identity.

### 10.5. Clean Up Lab Data

```bash
# Chi dung bien lab_dir duoc tao bang mktemp trong bai lab.
test -n "$lab_dir" && test -d "$lab_dir"
echo "Thu muc se duoc don: $lab_dir"
rm -r -- "$lab_dir"
```

Cleanup removes only the temporary lab directory; both Alpine images may stay in local Docker cache to avoid disrupting others' resources. Never run system-wide cache pruning on shared CI machines.

**Lab A Evaluation Table:**

| Criterion | PASS When | If Not Met |
|---|---|---|
| Both SBOMs generated | Two valid `.cdx.json` files exist | Check Syft, Docker, pull permissions |
| Each has an image reference | Manifest records corresponding RepoDigest | Retrieve digest from registry if RepoDigests is empty |
| Platform scope explicit | Manifest records `linux/amd64` | Do not misattribute single-platform scan to entire index |
| Separate history maintained | Two files do not overwrite each other | Change storage key from tag to digest and revision |
| Verification manifest exists | Each file has SHA-256 and timestamp | Add minimum metadata |
| Checksum verified | Both report `PASS` | Check for altered file or wrong manifest |
| Components compared | Package list with version/PURL generated where available | Check schema and scanner coverage |

## 11. Lab B — Designing Access Control and Testing Simulated Scenarios

Suppose an organization has three projects: `payment-api`, `order-worker`, and `public-web`. The internal SBOM store serves scanning and investigation, while also providing select approved copies to partners.

### 11.1. Proposed Permission Table

| Principal | `payment-api` | `order-worker` | `public-web` | Special Permissions |
|---|---|---|---|---|
| `payment-ci` | Create draft | None | None | Cannot publish or delete |
| `order-ci` | None | Create draft | None | Cannot publish or delete |
| `release-bot` | Publish approved revision | Publish approved revision | Publish approved revision | Cannot overwrite history |
| `security-scanner` | Read approved revision | Read approved revision | Read approved revision | Write separate scan reports |
| `auditor` | Read all revisions | Read all revisions | Read all revisions | Read-only audit logs |
| `partner-A` | Read approved export | None | Read public copy if allowed | Cannot list internal store |
| `retention-admin` | Per procedure and TTL | Per procedure | Per procedure | Dedicated delete right, audited |

### 11.2. Four Tests to Run on a Real System

1. Authenticate as `payment-ci` and attempt to create a **new draft** for `payment-api`: expected to succeed; attempt to edit a finalized release record: expected to be **denied**.
2. As `security-scanner`, reading an approved SBOM succeeds, while attempting to publish a revision is expected to be **denied**.
3. As `partner-A`, downloading an authorized export succeeds, while attempting to list private metadata of `order-worker` is expected to be **denied**.
4. As `release-bot`, publishing a new revision for an approved digest succeeds; attempting to overwrite an old revision's name/object ID is **denied or creates a new immutable version** depending on the system.

Execute these tests using **test accounts and lab repositories**. Never modify production IAM/registry policies solely for testing. If any privilege exceeds expectations, preserve audit logs, fix the policy in lab, and retest.

### 11.3. What If a Scanner Finds Token-Like Content Inside an SBOM?

The proper procedure is to assess whether it is a real, active credential and what permissions it holds. If confirmed: **halt distribution of the affected SBOM, revoke/rotate the token at its issuer, fix the SBOM generation input, publish a new revision, and audit prior distributions**. Simply masking the field in a UI does not protect previously downloaded files.

## 12. Lab C — Version-Based Operational Exercise

**Scenario:** `payment-api:2.4.0` was released for `linux/amd64` with digest A and SBOM revision 1. Three days later a new CVE is disclosed, with no image change. The next day the team rebuilds with a patched base image, pushing the same `2.4.0` tag, resulting in digest B. One week later, digest B's SBOM is found to be missing Java libraries due to scanner configuration.

**Task:** determine when to generate a new SBOM, which copies must be retained, and what the dashboard should display.

| Event | Appropriate Action | Records to Preserve |
|---|---|---|
| Release digest A | Generate SBOM A/r1, sign/publish per policy | A/r1, checksum, commit, build ID |
| New CVE, digest A unchanged | Re-scan A/r1, update findings/VEX separately | A/r1 intact; store timestamped scan result |
| Rebuild creates digest B with same tag | Generate SBOM B/r1 | A/r1 and B/r1, tag mapping over time |
| SBOM B/r1 found missing libraries | Generate B/r2 after fixing scanner config | B/r1 superseded, B/r2 accepted, rationale |
| K8s cluster has Pods running both A and B | Look up by imageID/digest then by platform | Do not merge both component sets under the tag |

**Answer:** the dashboard should display the current tag, every digest ever released under that tag, the latest approved revision per digest/platform, historical revision statuses, and point-in-time scan results. Never overwrite A/r1 with B/r1 or alter B/r1's components without creating a new revision.

### 12.1. Critical Thinking Questions

- If SBOM A/r1 receives new scan findings, why not edit A/r1's components?
- If a user pulls an image from another mirror, how do we know whether the SBOM accompanied it?
- If `sbomSha256` matches but the downloader does not trust the issuer, why is that still insufficient?
- If `amd64` has an SBOM but `arm64` has not been scanned yet, can the release be marked "all platforms covered"?
- If partners are only allowed to view a metadata-redacted SBOM, must the organization keep the original internal copy?

**Hints:** (1) A new CVE is an assessment external to the artifact; (2) verify OCI referrers and copied contents, never assume a mirror replicates them; (3) a hash does not prove authorship/origin; (4) no; (5) yes, retain the original under controlled access for traceability and auditability.

## 13. Container Product Implementation Checklist

- [ ] Every released image has a corresponding SBOM stored by actual digest.
- [ ] The SBOM clearly states platform/architecture scope and generation method.
- [ ] The document uses a consumer-supported format (CycloneDX/SPDX) and is validated.
- [ ] The index records source revision, build ID, generator, timestamp, checksum, and revision.
- [ ] Finalized releases cannot be overwritten; corrections create a new revision while old copies remain queryable.
- [ ] The SBOM store enforces project- and role-scoped ACLs; publisher tokens are not given to scanners.
- [ ] List, overwrite, delete, and policy-change permissions are separately controlled.
- [ ] SBOMs are classified as public/internal/restricted based on actual metadata and scanned for secrets prior to sharing.
- [ ] Signatures/attestations or appropriate trust mechanisms exist; subject and issuer are verified.
- [ ] Retention matches image lifespans, contracts, and investigation requirements.
- [ ] When a new CVE emerges, old SBOMs can be re-scanned without losing historical inventory.
- [ ] Pipelines generate new SBOMs whenever digest, base image, or dependencies change; never rely solely on tags.
- [ ] When using OCI referrers, registries/mirrors are tested to confirm SBOM distribution alongside images.
- [ ] Kubernetes inventory resolves `imageID` and maps to the SBOM for the matching digest and platform.
- [ ] Audit logs and playbooks exist for unauthorized SBOM modification, sensitive metadata leaks, or signing key compromise.

## 14. Common Misconceptions

**"If the tag didn't change, the SBOM doesn't need updating."** False when the image is rebuilt and the digest changes. A single tag can point to different digests over time.

**"If an SBOM is signed, anyone should be able to download it."** Signatures verify origin and integrity; read access still depends on metadata sensitivity and distribution policy.

**"One SBOM file for a multi-architecture image always suffices for all platforms."** False if the tool scanned only one manifest/platform. Verify coverage and proper index/manifest bindings.

**"When a new CVE appears, we must edit the old SBOM's components."** Not necessarily. Update vulnerability findings and VEX; only revise the SBOM if the inventory itself was wrong or incomplete.

**"Storing an SBOM in a registry automatically copies it to every mirror."** Test OCI referrer support and copy workflows explicitly. Do not infer it from a successful image pull.

**"Checksums alone prevent tampering."** If an attacker can alter both the SBOM and the hash index, the new checksum will still match. Trust policies, signatures, write controls, and auditing are required.

**"Scanning the source code for an SBOM is enough."** Source SBOMs often miss OS packages and binaries in the image, while image SBOMs may miss source/build-only components. Define analysis scope and combine multiple sources when needed, avoiding false completeness claims.

## 15. References

The following resources are useful when selecting tools and standards for production systems; verify features and syntax against the versions deployed in your environment.

- [CycloneDX Specification](https://cyclonedx.org/specification/overview/) — BOM structure, formats, and metadata.
- [SPDX Specification](https://spdx.dev/specifications/) — Software component and license exchange standard.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Manifests, indexes, configurations, and image layers.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Registry interactions, artifact distribution, and referrers.
- [Syft Documentation](https://github.com/anchore/syft) — Generating SBOMs from images, filesystems, and other sources.
- [ORAS Documentation](https://oras.land/docs/) — Pushing, attaching, and querying OCI artifacts in registries.
- [SLSA Framework](https://slsa.dev/spec/) — Provenance and supply-chain assurance.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Image references, digests, and pull behavior.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Deployment units, container status, and images.
- [NTIA — Software Bill of Materials](https://www.ntia.gov/SBOM) — Context and minimum elements of an SBOM.

**Remember:** An SBOM remains useful over the long term only when it can accurately answer **"Which SBOM describes which image digest, on which platform, generated and approved by whom, whether it is intact, who is authorized to view it, and where is its historical record?"**. Immutable storage design, least-privilege access control, and digest/revision-based updates turn an SBOM from a sidecar attachment into an auditable component inventory foundation that supports incident response.
