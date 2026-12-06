# Storing or Linking an SBOM with an Artifact as Required

## 1. Objective and Context

A Software Bill of Materials (SBOM) is a structured inventory describing the components included in a piece of software or an artifact. An SBOM can list direct and transitive packages, versions, suppliers, licenses, dependency relationships, package identifiers, and origin details depending on the format/generating tool.

In build and release pipelines, SBOMs help development, security, operations, and audit teams answer:
- Which dependencies was the artifact built from?
- Which dependencies have versions or licenses requiring review?
- Which commit and build does a deployed binary/image correspond to?
- When a new CVE emerges, which releases might be affected?
- Which SBOM is the exact one accompanying the artifact currently in use?

Nexus Repository manages and distributes artifacts. For SBOMs, Nexus can store an SBOM file as a separate artifact, typically in a Raw hosted repository or following conventions appropriate for the repository format. When linking mechanisms are supported by the version and format, organizations can also store SBOMs as associated artifacts. Do not assume every repository format natively attaches SBOMs or automatically infers the relationship between a binary file and an SBOM merely because both files sit in the same directory.

This lesson guides **storing or linking an SBOM with an artifact as required**, designing paths/metadata, verifying relationships, integrating with CI/CD, access control, retention, and incident troubleshooting.

**Scope:** Examples apply to Nexus Repository 3 and artifacts such as Maven, npm, NuGet, Raw, or Docker/OCI. Support for auxiliary artifacts, metadata, and OCI associations varies by Nexus version/edition and format. Paths, repository names, commits, and digests below are illustrative; check documentation for your exact version before deploying.

## 2. What Does an SBOM Contain and What Does It Not Guarantee?

An SBOM describes an artifact's components at a specific point in time/build input. Two common formats:
- **CycloneDX:** supports software BOMs across many ecosystems, with JSON/XML and multiple schema versions.
- **SPDX:** standardized exchange format for component and license information, with multiple versions and serialization formats.

A practical SBOM typically includes document name, spec version, creator tool, creation timestamp, product identifier, component list, versions, suppliers, package URLs (purl) or equivalent identifiers, hashes if available, dependency relationships, and license information.

An SBOM does not by itself prove:
- That the artifact is safe or free of vulnerabilities.
- That every dependency was completely detected.
- That the SBOM was genuinely generated from the exact bytes of the downloaded artifact.
- That the publisher or build pipeline is trustworthy.
- That licenses have received legal approval.
- That dependencies did not change after the SBOM was generated.

Therefore, store SBOMs alongside linking evidence such as artifact digests/hashes, source commits, build IDs, generating tools, and build timestamps. Workflows can add signatures/attestations to prove origin per policy.

## 3. Relationship Between Artifact and SBOM

A released artifact may have one or more SBOMs depending on purpose: a full binary SBOM, container image SBOM, runtime SBOM, or post-packaging SBOM. Clearly define which SBOM is authoritative for each artifact type.

Reference model:

```mermaid
flowchart TD
    SRC["Source commit / lockfiles"] --> BUILD["Build pipeline"]
    BUILD --> ART["Release artifact"]
    BUILD --> SBOM["Generate SBOM"]
    ART --> HASH["Artifact digest / checksum"]
    SBOM --> META["SBOM metadata"]
    HASH --> META
    META --> LINK["Release manifest / provenance"]
    ART --> NEXUS["Nexus Repository"]
    SBOM --> NEXUS
    LINK --> NEXUS
    NEXUS --> CONSUMER["Consumer / security / auditor"]
    CONSUMER --> VERIFY["Verify identity, hash and relationship"]
```

The relationship must provide enough detail for consumers to pinpoint exactly which SBOM describes which artifact. At minimum, record:
- Artifact name and version/coordinates.
- Repository and path/URL or image reference.
- SHA-256 of the artifact, or manifest digest for container images.
- SBOM filename, format, and spec version.
- SHA-256 of the SBOM file itself.
- Source repository/commit, build ID, and builder identity.
- Creation timestamp and SBOM generator tool/version.
- Signature/attestation reference if present.

Do not merely pair two files by matching filenames or directories and treat the relationship as proven. If an artifact's bytes are altered while the SBOM remains unchanged, the linking hashes must expose the discrepancy.

## 4. Choosing How to Store or Link SBOMs in Nexus

Several organizational approaches exist. Choose the one fitting your format, Nexus capabilities, and consumers.

| Option | Implementation | When Appropriate | What to Verify |
| --- | --- | --- | --- |
| Raw sidecar | Store SBOM and manifest beside the artifact in Raw hosted | Diverse binary/file types, wanting a simple convention | Paths, permissions, retention, and manifest relationship |
| Format companion convention | Publish SBOM as a secondary file or classifier/companion artifact per format convention | Maven/package workflows with clear conventions | Whether clients/repositories properly fetch secondary artifacts |
| Dedicated SBOM repository | Store SBOMs in a dedicated Raw hosted/repository | Separate ACLs/retention needed, or centralized lookup | Mapping from SBOM back to the original artifact |
| OCI artifact/referrer | Store SBOM linked to an image via OCI mechanisms if supported by the registry | Container workflows requiring digest-based linking | Specific Nexus version/edition/client support for OCI artifacts/referrers |
| Release manifest | Store JSON manifest holding URLs/paths and hashes of artifact + SBOM | Wanting consumers/automation to verify relationships | Manifest must be checked and integrity-protected |

### 4.1. Raw Sidecars Are Easy to Adopt

Example release layout:

```text
raw-releases/
  payments-api/
    2.7.1/
      payments-api-2.7.1.tar.gz
      payments-api-2.7.1.cdx.json
      payments-api-2.7.1.spdx.json
      release-manifest.json
```

This approach is package-manager agnostic. CI fetches the artifact and SBOM via versioned URLs/paths, then cross-checks checksums in the manifest. Consumers must know the path convention or read the manifest.

### 4.2. Format-Based Companion Artifacts

For Maven, organizations can standardize publishing SBOMs as auxiliary artifacts, such as classifiers or separate artifact coordinates. For npm/NuGet, SBOM files can be bundled in release packages or published as companion artifacts per internal convention. However, package managers do not automatically understand every SBOM file as linked metadata; locating/downloading still relies on conventions or pipeline steps.

Never modify an already published package archive just to inject an SBOM if doing so alters the artifact bytes. Publish a separate companion artifact instead, maintaining the link via coordinates/hashes in a manifest.

### 4.3. OCI Artifacts and Referrers

The OCI ecosystem has mechanisms to represent artifacts related to images, but actual registry/client support and behavior must be verified. Do not assume your running Nexus version supports all OCI artifact/referrers workflows or that every SBOM tool can push/resolve through Nexus.

If planning to use OCI referrers:
- Verify feature support for your version/edition.
- Check client/tool versions and API behavior.
- Confirm the subject digest is the target image manifest/index to link.
- Test pushing, listing/resolving, and pulling SBOMs.
- Check whether replication/proxy/group and backups preserve associated artifacts.
- Keep a Raw convention fallback if unsupported.

## 5. Designing Paths, Filenames, and Release Manifests

Paths should include product, version, and platform information when needed:

```text
releases/
  payments-api/
    2.7.1/
      linux-amd64/
        payments-api.tar.gz
        payments-api.cdx.json
        release-manifest.json
      linux-arm64/
        payments-api.tar.gz
        payments-api.cdx.json
        release-manifest.json
```

If one SBOM describes an entire multi-platform image, explicitly state whether the subject digest is the image index or a platform manifest. If each platform image has distinct dependencies, generate separate SBOMs or record links per platform digest.

### 5.1. Release Manifest Example

```json
{
  "schemaVersion": "1.0",
  "subject": {
    "name": "payments-api",
    "version": "2.7.1",
    "repository": "raw-releases",
    "path": "releases/payments-api/2.7.1/linux-amd64/payments-api.tar.gz",
    "sha256": "REPLACE_WITH_ARTIFACT_SHA256"
  },
  "sbom": {
    "path": "releases/payments-api/2.7.1/linux-amd64/payments-api.cdx.json",
    "format": "CycloneDX",
    "specVersion": "1.6",
    "sha256": "REPLACE_WITH_SBOM_SHA256"
  },
  "build": {
    "sourceCommit": "0123456789abcdef",
    "buildId": "release-2026-11-30.42",
    "builder": "trusted-ci"
  }
}
```

This is an illustrative organization-defined schema, not metadata automatically interpreted by Nexus. Replace placeholders with real hashes. Consumers must inspect the manifest, download files, and verify hashes; do not trust filenames alone.

### 5.2. One Manifest or Multiple Manifests?

If a bundle has multiple artifacts/platforms, you can use:
- One release manifest in the version directory listing all artifacts and SBOMs.
- One separate manifest per platform artifact.
- One signed provenance/attestation referencing the digest of each subject.

Choose a structure that lets consumers locate relationships without guessing. Avoid having two conflicting manifest files or updating one while forgetting the other.

## 6. Generating SBOMs in the Build Pipeline

Nexus Repository does not become an SBOM generator merely by storing SBOM files. SBOMs are typically produced by build plugins, package ecosystem tools, image scanners, or specialized tools (e.g., Syft, CycloneDX tooling, SPDX tooling) within the pipeline.

A pipeline must establish:
1. Is the SBOM generated from source/lockfiles or from the post-build binary/image?
2. Does the tool detect transitive dependencies and OS packages?
3. Are artifact hashes/subject digests recorded in the SBOM or provenance?
4. Which tool version and schema version are used?
5. Are schema and policy checks validated before publishing?
6. Is the SBOM generated after the final step that modifies the artifact?

For container images, generate the SBOM after image build completes to reflect the actual image. If layers/tags are modified afterward, regenerate or re-verify the SBOM against the new digest. For source packages, lockfiles must be committed and pipelines must build from the exact lockfiles.

### 6.1. Source-Based vs. Binary/Image-Based SBOMs

| SBOM Type | Generation Source | Value | Limitations |
| --- | --- | --- | --- |
| Source/dependency SBOM | Manifest/lockfile/repo | Shows declared/resolved dependencies | May miss OS packages or actually packaged files |
| Binary/container SBOM | Binary, filesystem, or image | Reflects components found inside the artifact | Scanners may miss certain dependency/source metadata |
| Combined SBOM | Combines multiple sources with provenance | More comprehensive when properly merged | Must avoid duplicates and inaccurate relationships |

Explicitly document the generation method in the manifest/metadata. Do not label every SBOM "complete" if it only scans a lockfile or part of an image.

## 7. Validating SBOMs Before Publishing

Before pushing an SBOM to a repository, the pipeline should check:
- The file is non-empty and parseable.
- Format/schema version is declared.
- Required fields are present per schema.
- Clear subject/product identity exists.
- Component names/versions and identifiers are sensible.
- Dependency relationships were not lost during format conversion.
- Licenses/hashes reflect real source data rather than fabricated values.
- The SBOM properly links to the artifact/build/digest.
- No secrets, tokens, credentials, or restricted internal data are exposed.

Use a validator matching your CycloneDX/SPDX version. Schema validation only proves the document is structurally valid against the schema; it does not prove the component list is complete or accurate. Add completeness/policy checks appropriate for your tools and use cases.

### 7.1. Checking Subject and Hash

Compute hashes for the artifact and SBOM separately:

```bash
sha256sum payments-api-2.7.1.tar.gz
sha256sum payments-api-2.7.1.cdx.json
```

Record both hashes in the release manifest. For OCI images, use the immutable manifest/index digest as the subject identity, not mutable tags like `stable` or `latest`.

## 8. Uploading Artifacts and SBOMs to Nexus

Example uploading a bundle to Raw hosted via HTTP PUT with curl:

```bash
BASE="https://nexus.example.org/repository/raw-releases"
VERSION="2.7.1"
DIR="./dist"

curl --fail --show-error \
  --upload-file "$DIR/payments-api-2.7.1.tar.gz" \
  "$BASE/payments-api/$VERSION/payments-api-2.7.1.tar.gz"

curl --fail --show-error \
  --upload-file "$DIR/payments-api-2.7.1.cdx.json" \
  "$BASE/payments-api/$VERSION/payments-api-2.7.1.cdx.json"

curl --fail --show-error \
  --upload-file "$DIR/release-manifest.json" \
  "$BASE/payments-api/$VERSION/release-manifest.json"
```

Authentication is omitted in this example. In CI, inject publisher credentials from a secret manager; never hardcode tokens in URLs, scripts, or logs. Grant write permissions only to the required Raw hosted repository/path.

Uploading a bundle file by file is not inherently atomic. Upload to a staging path first, verify all artifacts/SBOMs/manifests are present, then publish release status per workflow. Consumers should only use releases marked complete.

### 8.1. Downloading Back and Verifying After Upload

```bash
mkdir -p ./verify
curl --fail --show-error --location \
  --output ./verify/payments-api.tar.gz \
  "$BASE/payments-api/$VERSION/payments-api-2.7.1.tar.gz"

curl --fail --show-error --location \
  --output ./verify/payments-api.cdx.json \
  "$BASE/payments-api/$VERSION/payments-api-2.7.1.cdx.json"

sha256sum ./verify/payments-api.tar.gz
sha256sum ./verify/payments-api.cdx.json
```

Pipelines must compare results against expected hashes and fail on mismatch. Do not merely print hashes and treat it as a pass. Download back from the endpoint consumers actually use, rather than only checking local files prior to upload.

## 9. Reading SBOMs and Links from the Consumer Side

Consumers should start from a known artifact identity:
1. Identify package coordinates, Raw path, or OCI digest.
2. Fetch the release manifest/provenance per convention.
3. Verify signatures/sources if required by policy.
4. Download the artifact and SBOM from the paths/URIs in the manifest.
5. Compute hashes for both.
6. Compare hashes against the verified manifest.
7. Verify subject/version/commit/build ID match.
8. Feed the SBOM into appropriate inventory/vulnerability/license tooling.

A downloadable URL alone does not prove a relationship. If a consumer receives artifact version `2.7.1` while the manifest describes a different digest/version, halt bundle usage and investigate.

### 9.1. Granting Separate Read Permissions for SBOMs

Organizations may want SBOMs accessible only to security/auditors, while binaries are more broadly downloadable. In that case, consider:
- A dedicated repository/path for SBOMs.
- A separate read role.
- Placing manifests in an accessible location so consumers know where SBOMs reside.
- Assessing whether SBOMs expose sensitive internal details like private package names, build paths, or hostnames.

If SBOMs require the same visibility as artifacts, use aligned ACLs or path conventions. Never accidentally publish internal SBOMs to public repositories.

## 10. SBOMs Across Common Formats

### 10.1. Maven

Maven artifacts are identified by `groupId`, `artifactId`, `version`, `classifier`, and `packaging`. SBOMs can be stored as companion artifacts by convention (classifier or separate coordinates) or as Raw sidecars. Ensure manifests link SBOMs to:
- Artifact GAV.
- Classifier/extension if applicable.
- Artifact SHA-256.
- Source commit/build ID.

Do not assume every Maven client automatically downloads an SBOM classifier when resolving dependencies. Consumers must explicitly request auxiliary artifacts or read release manifests.

### 10.2. npm and NuGet

For npm/NuGet, SBOMs can be stored as Raw sidecars or auxiliary packages by convention. Package lockfiles define the dependency graph; SBOMs should be generated from the exact lockfile/restore state and bound to the package version and hash. Once tarball/package bytes are published, do not alter content under the same version to embed an SBOM.

### 10.3. Docker/OCI Images

For images, the subject should be the manifest or image index digest. Tags are mutable; SBOMs tied solely to a tag risk pointing to a different image after a retag.

If using OCI artifacts/referrers, verify Nexus version, registry behavior, and client support. If unverified, store SBOMs as Raw sidecars or via repository conventions and explicitly record the image digest in the manifest.

### 10.4. Raw

Raw paths make storing artifacts and SBOMs side by side convenient, but the relationship is defined entirely by path/manifest conventions. Consumers must verify manifests/hashes. Raw repositories do not automatically validate CycloneDX/SPDX.

## 11. Signatures, Provenance, and SBOM Authentication

When origin assurance is required, you can sign the SBOM or release manifest, or generate provenance/attestations referencing the subject digest. Distinguish:
- Hashes detect bytes differing from expected values.
- Signatures verify content was signed by an identity holding the matching public key/certificate.
- Provenance describes source, builder, process, and subject.
- SBOMs describe components/dependencies.

These mechanisms complement one another. Do not treat an SBOM sitting in Nexus as a signature or attestation. Nexus Repository primarily stores/distributes; signature/provenance verification is handled by clients, admission/security tooling, or policy workflows unless confirmed built-in features exist.

Never store private signing keys in a Nexus Raw repository. Manage keys/identities in dedicated signing systems and secret managers.

## 12. Retention, Cleanup, and Immutability

SBOMs must share the lifecycle of the artifacts they describe. If an artifact remains in use while its SBOM is cleaned up, CVE investigation and auditability degrade. If an SBOM remains after an artifact was replaced/deleted, determine whether that subject is still deployed.

Retention policies should consider:
- Release versions still deployed or used by customers.
- Audit/legal/compliance retention periods.
- Retention alignment across SBOMs, provenance, signatures, and release manifests.
- Rules for deleting temporary/dev packages.
- Relationships across multi-platform artifacts and their respective SBOMs.
- Backups/restores of repositories storing both artifacts and SBOMs.

Use versioned paths and appropriate deployment policies to prevent overwrites. Never edit an older release's SBOM at the same path without issuing a new revision/record and auditing the change. If an erroneous SBOM is discovered, preserve the evidence and publish a replacement SBOM with clear linking and rationale rather than silently swapping files.

## 13. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Artifact in Nexus but SBOM missing | Pipeline missed upload step or SBOM generation failed | Check build logs, required artifacts, and release gate |
| SBOM uploaded but manifest not found | Wrong path/name or manifest upload missed | Verify paths, URLs, and bundle completion |
| SBOM does not match binary | SBOM generated from a different commit/image | Compare source commit, build ID, and artifact hash/digest |
| SBOM hash mismatch after download | File altered or upload/download corruption | Stop consumption, preserve evidence, check publisher/URL |
| SBOM parse/schema failure | Incompatible tool/schema version or broken output | Validate with a validator matching the exact spec version |
| Package manager does not fetch SBOM | SBOM is an auxiliary file outside package metadata | Use manifest/path convention or dedicated client step |
| OCI referrer does not resolve | Unsupported Nexus/client/version workflow | Verify version/support; use sidecar fallback |
| Consumer cannot read SBOM | Different ACL from artifact or wrong repository | Check roles, read privileges, and paths |
| SBOM exposes internal packages | Wrong visibility or sensitive metadata in SBOM | Revoke public exposure/permissions per process, assess data |
| Cleanup purged SBOM early | Retention applied only by unlinked path/tag | Align retention, archive by release, and check references |
| SBOM exists without clear artifact | Missing subject digest/coordinates | Add verifiable release manifest/provenance |
| Multiple SBOMs for one version | Artifact has multiple builds/platforms/sources | Distinguish subjects, digests, build IDs, and SBOM types |

Runbook:
1. Record artifact coordinates/path/digest and SBOM URL.
2. Collect source commit, build ID, builder, and tool version.
3. Check Nexus repository, path, timestamps, and upload status.
4. Download the artifact, SBOM, and release manifest to a temporary directory.
5. Recompute hashes for each file.
6. Inspect subject/version/digest in SBOM/manifest.
7. Validate schema with a tool matching the format/version.
8. Check ACLs, retention, roles, and logs.
9. If links or hashes fail, halt promotion/deployment and preserve evidence.
10. Issue corrected SBOM/manifest under an audited revision and re-run consumer tests.

## 14. Practice Scenarios

**Scenario A.** The binary was published, but the SBOM generator failed.

**Answer:** The release gate must check whether an SBOM is mandatory. If required by policy, do not mark the release complete or deploy; fix the generation step, produce the SBOM from the exact build, and upload it with the manifest.

**Scenario B.** The SBOM is at the right path/version, but its hash does not match the downloaded binary.

**Answer:** Stop using the SBOM. Compare artifact hash, commit/build ID, and manifest; inspect mutable tags/paths, publisher, and upload history. Generate an SBOM bound to the exact subject digest.

**Scenario C.** A `stable` image tag was repointed to a new digest, while the old SBOM remains beside the tag.

**Answer:** Tag-based linking is insufficient. Use the manifest digest/image index as the subject identity; generate or resolve the SBOM for the exact new digest and store a new record.

**Scenario D.** Maven package manager restores the JAR but does not pull the SBOM classifier.

**Answer:** Check the classifier/coordinate and publishing convention. Maven clients do not automatically recognize every SBOM; add a step to fetch companion artifacts or use a manifest sidecar.

**Scenario E.** A private SBOM is stored in Raw, but developers cannot read it.

**Answer:** Check read privileges on the repository/path and visibility policy. Decide whether SBOMs share binary ACLs or are restricted to security/auditors; update roles under change control.

**Scenario F.** The SBOM passes schema validation but omits OS packages in the image.

**Answer:** Schema validation does not prove completeness. Inspect SBOM generation sources, scanner mode, image filesystem/platform, and tool version; choose tooling/methods matching policy.

**Scenario G.** Cleanup deleted the SBOM before the artifact's retention expired.

**Answer:** Synchronize retention across artifacts, SBOMs, manifests, and provenance; verify selectors/cleanup criteria and test in a sandbox. Archive release evidence per audit requirements.

## 15. Acceptance Checklist for SBOM with Artifact

- [ ] Identified whether SBOM is CycloneDX/SPDX, spec version, and generating tool.
- [ ] SBOM is generated from the exact source/lockfile or binary/image being described.
- [ ] Recorded artifact coordinates/path or OCI digest as the subject.
- [ ] Recorded source commit, build ID, builder identity, and timestamp.
- [ ] Computed separate hashes for the artifact and SBOM.
- [ ] Manifest links paths/coordinates to expected hashes.
- [ ] SBOM parses/validates against the exact schema version.
- [ ] Completeness/policy checks exist beyond schema syntax alone.
- [ ] Selected Raw sidecar, companion artifact, dedicated repository, or OCI reference after verifying support.
- [ ] Do not assume Nexus automatically generates/validates/verifies SBOMs.
- [ ] Uploaded to a repository with appropriate permissions/visibility.
- [ ] Downloaded back from consumer endpoints and verified hashes/subjects.
- [ ] SBOM and artifact share compatible retention/backup lifecycles.
- [ ] Signatures/provenance are managed and verified by appropriate workflows if required by policy.
- [ ] CI blocks publishing/promotion when mandatory SBOMs are missing or mismatched.
- [ ] Runbooks exist for missing SBOMs, digest mismatches, schema errors, and cleanup.

## 16. Conclusion

An SBOM is useful only when you can determine precisely which artifact it describes. Bind SBOMs to package coordinates or image digests, source commits, build IDs, and checksums; store files alongside artifacts using Raw sidecars or format conventions, or use OCI linking mechanisms only after confirming Nexus/client support.

Nexus Repository stores and distributes artifacts/SBOMs by repository, path, and access permissions. Build tools generate SBOMs; validators check schemas; pipelines verify subjects/hashes; signers/provenance provide origin assurance when needed. When release manifests, ACLs, retention, and CI gates are managed together, operations teams can retrieve trustworthy SBOMs during releases, vulnerability investigations, and supply chain audits.
