# Verifying Image Source, Version, Vulnerabilities, and Integrity

A container image is the artifact deployed to nodes that becomes the execution foundation of a workload. An image can contain the application, libraries, OS packages, startup scripts, and helper utilities. If an image comes from an untrusted source, contains critical vulnerabilities, or is modified outside the release process, every Pod using that image is exposed to risk.

Secure image verification must answer four questions: **where was the image built from**, **which exact version is being deployed**, **are there exploitable components inside**, and **is the artifact intact and from an approved source**. No single scan step answers all four. You must combine registry governance, digest-based identification, provenance, SBOMs, vulnerability scanning, digital signatures, deployment-time policies, and continuous monitoring after deployment.

## Supply Chain of a Container Image

An image passes through multiple stages before a container starts:

1. Source code, dependencies, and the Dockerfile are pulled from the repository.
2. A CI runner or builder fetches base images and dependencies.
3. The build produces layers, an image manifest, and metadata.
4. The image is pushed to a registry and may be scanned, signed, and attached with an SBOM or provenance.
5. Kubernetes manifests reference an image tag or digest.
6. Kubelet/container runtime on the node authenticates to the registry, pulls the image, and starts the container.
7. The image remains cached on nodes, registry mirrors, and artifact stores per retention policies.

```mermaid
flowchart LR
    A[Source and dependencies] --> B[CI builder]
    B --> C[Container image]
    C --> D[SBOM and vulnerability scan]
    D --> E[Provenance and signature]
    E --> F[Approved registry]
    F --> G[Deployment referencing digest]
    G --> H[Admission policy verification]
    H --> I[Kubelet and container runtime]
    I --> J[Workload running on node]
    F --> K[Continuous rescan and audit]
    J --> K
```

Each step can become an attack vector: compromised dependencies, substituted base images, breached CI runners, leaked registry tokens, overwritten tags, or misconfigured verification policies. Protecting images is therefore a supply chain process from build to runtime, not merely a pre-push CVE check.

## Distinguishing Registry, Repository, Tag, and Digest

An image reference typically looks like:

```text
registry.example.com/team/catalog-api:2.4.1
```

- **Registry:** stores and distributes images, such as an organization's private registry or a cloud provider registry.
- **Repository:** groups images by application or project, such as `team/catalog-api`.
- **Tag:** a human-readable label like `2.4.1`, `release-2026-12`, or `latest`.
- **Digest:** a content-addressable hash identifier, usually `sha256:<hex>`, pointing to a specific manifest or image index.

A tag is a mutable pointer that can be moved to different content. A digest identifies specific content; if manifest contents change, the digest changes as well. Thus, two manifests pulled under the same tag at different times are not guaranteed to be the same image.

Example of a tag pointing to a digest:

```text
registry.example.com/team/catalog-api:2.4.1
  -> sha256:8a4f...d21c
```

If a registry allows tag overwrites, anyone with push rights can repoint `2.4.1` to another digest. A new Pod using that tag could receive different content than previously running Pods, complicating reproducibility, incident investigation, and rollbacks.

### Pinning Images by Digest

In production environments, deploy using vetted and approved digests:

```yaml
containers:
  - name: api
    image: registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c
    imagePullPolicy: IfNotPresent
```

The digest above is illustrative. Pipelines should record the real digest returned upon push and pass that exact digest into manifests or deployment artifacts. Never guess or manually compute digests from tags; obtain the digest reported by the registry or build tool.

Digest pinning ensures Pods reference identical image content, yet it does not prove an image is safe. A malicious or vulnerable image still has a stable digest. You must verify signatures, provenance, and scan results for the exact deployed digest.

### Immutable Tags and Versioning Conventions

Semantic version tags like `2.4.1` help humans identify releases. Commit or build-number tags aid pipeline traceability. Organizations should enable immutable tags or policies blocking release tag overwrites where registries support them.

Avoid using `latest` in production because it does not identify a specific version and changes easily. Friendly tags are fine in testing environments, while final production artifacts should be locked by digest.

## Understanding `imagePullPolicy` in Kubernetes

`imagePullPolicy` dictates how kubelet instructs the container runtime to check or pull images:

| Value | Behavior |
|---|---|
| `Always` | Each time a container starts, the runtime contacts the registry to resolve the image reference; if matching content is cached, existing layers can be reused. |
| `IfNotPresent` | Pulls only when the image is not already present on the node. |
| `Never` | Never pulls; the image must already exist on the node, or the container fails to start. |

Kubernetes defaults this value when omitted: the `:latest` tag or no tag typically defaults to `Always`; non-`latest` tags typically default to `IfNotPresent`; digest references typically default to `IfNotPresent`. Defaults are set when the object is created and do not automatically update simply because the image reference is edited later. Set `imagePullPolicy` explicitly if different behavior is desired.

`Always` is not a signature or safety verification mechanism. It forces resolving the image reference from the registry on every start; if a tag was overwritten, new Pods can still pull unintended content. Immutable digests and trust verification are far more important for ensuring the right artifact runs.

## Selecting Trusted Image Sources

Restrict production workloads to approved registries and repositories. Image sources may include:

- Internal registries managed by the organization.
- Private cloud-provider registries with IAM/workload identity.
- Public registries limited strictly to vetted namespaces/repositories and versions.
- Internal mirrors syncing verified upstream images.

Essential controls include:

- Valid TLS when clients connect to registries; never disable certificate verification as a temporary workaround.
- Push permissions restricted to pipelines and authorized maintainers.
- Pull permissions granted only to required nodes/workloads.
- Separating release publishing rights from production manifest editing rights.
- Immutable tags or release tag locking workflows.
- Audit logging for pushes, deletions, permission changes, and token creation.
- Sufficient retention for investigations and rollbacks; quarantine policies for revoked images.
- Governance over external upstream images and mirror update workflows.

Do not use personal registry credentials or broad admin rights across all nodes. In Kubernetes, `imagePullSecrets` reference a Secret in the Pod's namespace and can be attached to a ServiceAccount for Pods to use by default. Credentials must have minimal pull permissions, be rotated, and never appear in logs.

Example referencing a pull secret:

```yaml
spec:
  imagePullSecrets:
    - name: registry-readonly
  containers:
    - name: api
      image: registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c
```

`imagePullSecrets` handles pull authentication; it does not verify the image publisher or signature. With cloud registries supporting node identity, prefer platform authentication mechanisms to avoid storing static credentials in namespaces.

## Provenance: Verifying How an Image Was Built

Provenance describes an artifact's origin and build process. A strong provenance attestation records:

- Source repository and revision/commit.
- Builder or CI workflow that produced the image.
- Timestamp and key build parameters.
- Base images and dependencies/materials used.
- Build outputs and resulting artifact digest.
- Identity of the workflow or builder that signed the attestation.

Provenance answers "which source, which pipeline, and which inputs produced this image?". It helps detect images built from untrusted forks, external pipelines, or unreviewed revisions.

Provenance is valuable only when the consumer verifies the signature and builder trust policy. A self-asserted JSON file claiming `source=main` proves nothing without an attestation signed by a trusted builder identity. Verify the issuer, workflow identity, repository, branch, commit, and bound digest.

### Distinguishing Provenance and SBOM

| Artifact | Question Answered | Primary Contents |
|---|---|---|
| Provenance | Where and by what process was the image built? | Source, builder, workflow, materials, build parameters, and output digest. |
| SBOM | Which software components are inside the image? | Packages, libraries, versions, dependency relationships, and identifiers. |
| Vulnerability report | Which components have known vulnerabilities? | CVEs/advisories, affected versions, severity, and detection status. |
| Signature | Who or what process endorsed this artifact? | Cryptographic signature bound to the digest and signing identity/key. |

These artifacts complement one another. An SBOM does not prove an image was built securely; provenance does not list all CVEs; a signature does not prove an image is vulnerability-free.

## SBOM: Cataloging Components Inside an Image

A Software Bill of Materials (SBOM) inventories software components within an artifact. Two common formats are SPDX and CycloneDX. An SBOM can record package names, versions, suppliers, checksums, dependency trees, licenses, and identifiers such as Package URL (purl) or CPE.

An SBOM helps:

- Find which images contain a library or package affected by a newly disclosed CVE.
- Trace direct and transitive dependencies.
- Assess blast radius when a package is yanked or receives a new advisory.
- Support license reviews and software inventory.
- Diff components between two image versions.

Example generating an SBOM with Syft:

```bash
syft registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c \
  -o spdx-json=sbom.spdx.json
```

Tie SBOMs to the exact image digest. Generating an SBOM from a mutable tag risks mismatching the deployed artifact. Store SBOMs alongside release metadata or publish them as signed attestations.

SBOMs are not 100% exhaustive. Package managers, static binaries, runtime-fetched dependencies, or manually copied software may go undetected. Choose tooling suited to your image types and treat SBOMs as inventories with measurable coverage rather than proof that every component is captured.

## Scanning Images for Vulnerabilities

Images can harbor vulnerabilities at multiple layers:

- OS packages such as OpenSSL, glibc, curl, or busybox.
- Language libraries such as npm, Maven, pip, Go modules, or NuGet.
- Runtimes and frameworks.
- Binaries copied into the image outside package managers.
- Build or debug tools accidentally left in the final image.
- Outdated or end-of-life base images.

Scan at multiple points in the lifecycle:

1. When dependencies are added or updated in source code.
2. After building the image, prior to push or promotion.
3. Upon registry ingestion, binding scan results to the digest.
4. Periodically rescanning deployed images as vulnerability databases and advisories evolve.
5. Whenever a new CVE hits a widespread package, querying SBOMs to locate affected workloads.

Example scanning an image with Trivy:

```bash
trivy image \
  --scanners vuln \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c
```

This example fails the pipeline if HIGH or CRITICAL vulnerabilities are found. In practice, pin scanner versions, keep vulnerability databases updated, store results by digest, and enforce time-bound exception handling. Do not disable entire scans upon encountering false positives.

### Interpreting CVE Results

Do not rely solely on raw CVE counts or a single CVSS score to make release decisions. Evaluate:

- The actual package and version present in the image.
- Affected vs. patched versions per vendor advisories.
- CVSS severity and exploit vector.
- Whether public exploits exist or active exploitation is observed.
- Whether the component is loaded or invoked in actual execution paths.
- Whether the workload is Internet-facing, handles sensitive data, or runs with elevated privileges.
- Whether temporary mitigations exist, such as disabling features, blocking routes, or restricting networking.

A high-severity CVE in an unused package still warrants tracking and assessment, though its remediation priority may differ from an actively exploited flaw on a public path. Conversely, "the package doesn't appear to be called" does not automatically prove safety without reachability evidence and runtime verification.

### VEX and Controlled Exceptions

Vulnerability Exploitability eXchange (VEX) lets vendors or product teams state a vulnerability's exploitability status for a specific product—such as `affected`, `not_affected`, `fixed`, or `under_investigation` in supported formats. VEX adds context for scanners, provided it carries evidence, artifact scope, and an accountable owner.

When immediate patching is not possible, exceptions should record:

- Specific image digest and package/CVE.
- Reason why upgrading is blocked.
- Workload scope and exposure level.
- Active compensating mitigations.
- Risk-accepting owner and approver.
- Expiration date and re-evaluation criteria.

Avoid blanket exceptions like "ignore all CVEs for package X." Once a patched base image or dependency is available, rebuild, rescan, and release a new digest.

## Digital Signatures Verify Integrity and Publisher

An image signature cryptographically binds a signature to the artifact's digest. At deployment, a verifier checks the signature against a configured public key or trust identity. If image contents change, the digest changes and the old signature no longer validates the new artifact.

Two common models:

- **Key-based signing:** the pipeline signs with a protected private key; verifiers check with the corresponding public key. Private keys must live in KMS/HSM or controlled secret stores, never in repositories or images.
- **Keyless signing:** the pipeline uses short-lived OIDC identities; signing certificates bind to workflow identity and may be recorded in a transparency log. Verifiers must enforce exact certificate identity and OIDC issuer per policy.

Example signing an image with Cosign using a key:

```bash
cosign sign --key cosign.key \
  registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c
```

Verifying the signature:

```bash
cosign verify --key cosign.pub \
  registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c
```

The key files above are illustrative. Production workflows require private key management, rotation, signing access control, and trust material backups. Do not share one unrestricted key across all repositories or environments where trust boundaries should be separated.

With keyless signing, verifiers must bind specific identities, such as organization-approved repositories and workflow identities. Checking merely that "a signature is valid" without verifying who signed it could accept images from untrusted pipelines.

A signature proves an artifact was signed by that key/identity and matches the digest. It does not independently prove benign source code, an uncompromised pipeline, or zero CVEs. Combine signatures with provenance, builder policies, and scanning.

## Verifying Provenance and Attestations

An attestation is a signed structured statement attached to an artifact digest. Beyond provenance, attestations can cover SBOMs or policy check results. Verifiers should validate:

- The attestation attaches to the exact digest being deployed.
- Signature and trust root are valid.
- Builder/issuer identity is in the trusted allowlist.
- Repository, commit, branch, and workflow match approved sources.
- Build parameters and materials comply with policy.
- Attestation type and schema are accepted.
- Timestamps, transparency evidence, and revocation status meet policy.

Example verifying provenance attestation with Cosign and a public key:

```bash
cosign verify-attestation \
  --key cosign.pub \
  --type slsaprovenance \
  registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c
```

The predicate type and structure must match what the pipeline emits. After verifying the signature, still inspect and evaluate the provenance fields; a validly signed attestation from an untrusted builder must be rejected.

## Admission Policies: Blocking Non-Compliant Images Before Execution

Kubernetes does not automatically verify image signatures or scan CVEs when creating Pods. Admission controllers add verification before the API server persists workloads. Policy tools such as Kyverno, Sigstore Policy Controller, or platform admission solutions can check registries, digests, signatures, attestations, and custom conditions depending on configuration.

A production policy typically mandates:

- Only approved registries/repositories are allowed.
- No mutable tags or `latest` in production namespaces.
- Images must be pinned by digest.
- Valid signatures from authorized builder identities.
- Provenance confirming approved repository/branch/workflow.
- Valid SBOM and scan results meeting severity thresholds.
- Blocking revoked or denylisted images.
- Time-bound and audited exceptions.

High-level verification flow:

```mermaid
flowchart TD
    A[Pod or workload submitted] --> B[Admission controller]
    B --> C{Valid registry and digest?}
    C -->|No| X[Reject request]
    C -->|Yes| D[Verify signature]
    D --> E{Signer in trust policy?}
    E -->|No| X
    E -->|Yes| F[Verify provenance and attestation]
    F --> G{Source/builder matches policy?}
    G -->|No| X
    G -->|Yes| H[Check scan/SBOM and exceptions]
    H --> I{Passes policy?}
    I -->|No| X
    I -->|Yes| J[Admit API object]
    J --> K[Kubelet pulls and runs image]
```

Admission policies must cover every Pod creation path, including direct Pods and Pods created by Deployments, StatefulSets, Jobs, or other controllers. Test policies in staging, observe audit mode before enforcing, and ensure the policy engine does not become a single point of failure blocking legitimate deployments unexpectedly.

Do not inspect only Deployment objects if the policy engine misses Pod templates or indirectly created Pods. Verify how your tool handles admission requests and resolves image references across resource types.

## Checking Which Images Are Actually Running on the Cluster

Manifests show requested images; Pod status and the container runtime show what was actually pulled and run. To cross-check:

```bash
# View declared images in Pod specs
kubectl get pods -n production \
  -l app=catalog-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .spec.containers[*]}{.image}{" "}{end}{"\n"}{end}'

# View image and imageID reported by runtime
kubectl get pods -n production \
  -l app=catalog-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.image}{"\t"}{.imageID}{" "}{end}{"\n"}{end}'

# View Pod status and image pull events
kubectl describe pod <pod-name> -n production
```

`spec.containers[].image` is the declared reference; `status.containerStatuses[].imageID` is the runtime-reported image identifier. The formatting of `imageID` varies across container runtimes and registries. During investigations, compare the approved digest against the actual running digest rather than comparing tags alone.

For multi-architecture images, an OCI image index can point to separate manifests for `linux/amd64`, `linux/arm64`, or other platforms. The same index digest resolves to different platform manifests depending on node architecture. Ensure all child manifests are built, scanned, and signed per policy, and verify how your signing/verification tools handle indexes and platform-specific manifests.

## Managing Vulnerability Lifecycles After Deployment

An image does not remain permanently safe after one scan. Vulnerability databases add new CVEs, advisories escalate severities, and new exploits emerge. An image running for months can become risky even if no CVEs existed at release time.

Continuous management process:

1. Store SBOMs and digests for every deployed image.
2. Periodically rescan registry images and cross-reference running workloads.
3. Monitor advisories for base images, frameworks, and key dependencies.
4. Identify affected Pods, namespaces, clusters, and environments by digest.
5. Prioritize patching based on exploitability, exposure, severity, and criticality.
6. Rebuild from patched base images, run tests, and produce a new digest.
7. Sign, publish new provenance/SBOM, and promote through policy gates.
8. Roll out in waves, verify runtime digests, and monitor for errors.
9. Revoke or quarantine old digests per retention and incident policies.

Never patch packages directly inside running containers. Runtime modifications are absent from the image artifact, irreproducible, and wiped out when Pods restart. Rebuild immutable images and deploy new artifacts.

## Traceable Image Build and Release Pipeline

A reference pipeline:

```mermaid
flowchart TD
    A[Review source and dependencies] --> B[Build in isolated runner]
    B --> C[Push image and capture digest]
    C --> D[Generate SBOM by digest]
    D --> E[Scan CVEs and evaluate policy]
    E --> F{Meets release gate?}
    F -->|No| G[Fail build or open time-bound exception]
    F -->|Yes| H[Generate provenance and sign image/attestations]
    H --> I[Promote by digest]
    I --> J[Admission verification]
    J --> K[Deploy and verify runtime digest]
```

Key principles:

- Build from reviewed commits with version/checksum-locked dependencies wherever possible.
- Use managed, patched builders with restricted access.
- Never pass secrets via build arguments, image layers, or logs.
- Prefer minimal, actively maintained base images with clear origins.
- Capture the digest after push; use that exact digest for scanning, signing, and deployment.
- Store SBOMs, provenance, scan results, and release metadata keyed by digest.
- Separate build, signing, and deployment permissions if required by the threat model.
- Use admission policies to prevent workloads from bypassing CI.
- Maintain retention and revocation workflows for artifacts later discovered to be malicious.

## Investigating Untrusted or Compromised Images

When an image is discovered to originate from the wrong source, fail signature checks, or harbor an actively exploited flaw:

1. Identify the digest, tag, repository, and all workloads referencing the image.
2. Halt promotions and new rollouts; block the digest in admission policies or the registry per procedure.
3. Isolate affected workloads if there are signs of malicious execution or unauthorized access.
4. Preserve registry, CI, admission, node, and audit logs for investigation.
5. Identify the compromise vector: source, dependency, builder, signing key, registry token, or manifest.
6. Revoke exposed credentials or signing identities; rotate keys and audit related permissions.
7. Rebuild from verified source/base images in clean builders; generate fresh SBOMs, scans, provenance, and signatures.
8. Deploy the new digest through admission policies; verify `imageID` on every Pod.
9. Scan other clusters/repositories for the same digest or affected dependencies.
10. Review retention, caches, and image copies; quarantine or delete per evidence preservation and storage policies.

Deleting a tag from a registry does not necessarily purge the image from node caches, mirrors, or previously pulled copies. If an image was deployed, determine which Pods ran it and assess activity during the exposure window. If a signing key was compromised, re-evaluate every artifact signed by that key within the relevant timeframe.

## Useful Verification Commands

Common pipeline and operational commands:

```bash
# Inspect image metadata and manifest
crane manifest registry.example.com/team/catalog-api:2.4.1

# Generate SBOM by digest
syft registry.example.com/team/catalog-api@sha256:<digest> \
  -o cyclonedx-json=sbom.cdx.json

# Scan for vulnerabilities
trivy image --scanners vuln --severity HIGH,CRITICAL \
  registry.example.com/team/catalog-api@sha256:<digest>

# Verify signature
cosign verify --key cosign.pub \
  registry.example.com/team/catalog-api@sha256:<digest>

# Verify provenance attestation
cosign verify-attestation --key cosign.pub \
  --type slsaprovenance \
  registry.example.com/team/catalog-api@sha256:<digest>
```

These commands are illustrative; use tool versions and attestation types compatible with your pipeline. Never deploy `<digest>` placeholders into production. Store scan results tied to digests for full audit traceability.

## Pre-Production Image Deployment Checklist

- [ ] Image comes from an approved registry/repository.
- [ ] Release tag is immutable or manifest pins a digest.
- [ ] Digest is recorded and identical across scanning, signing, provenance, and deployment.
- [ ] Base image is actively supported and from a trusted source.
- [ ] SBOM is generated for the exact digest and stored with release metadata.
- [ ] Vulnerability scan uses an up-to-date database; CVEs exceeding thresholds are remediated or covered by valid exceptions.
- [ ] Provenance confirms the expected repository, commit, builder, and workflow.
- [ ] Signature is valid and the signer belongs to the trust policy.
- [ ] Admission policies cover all Pod/workload creation paths.
- [ ] Registry credentials have minimal permissions and do not appear in images or logs.
- [ ] Multi-architecture images have been verified for all used platforms.
- [ ] Runtime `imageID` is verified against the approved digest.
- [ ] Processes exist for rescanning, patching, revocation, and artifact rollback.

## Summary Notes

Tags are readable yet mutable; digests identify exact content and should lock production images. Provenance describes build origin and process; SBOMs list components; scanners detect known vulnerabilities; signatures confirm artifacts match a signing identity/key. These pieces of evidence complement each other and must all bind to the same digest.

Kubernetes does not natively verify image signatures or CVEs. Combine trusted registries, traceable CI builds, SBOM/scanning, signatures/provenance, and admission policies to block non-compliant artifacts before execution. After deployment, continuously rescan images, reconcile runtime `imageID` values, and maintain procedures to revoke, rebuild, and re-release when risks emerge.
