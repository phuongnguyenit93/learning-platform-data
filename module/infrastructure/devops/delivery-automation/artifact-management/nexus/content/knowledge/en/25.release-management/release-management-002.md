# Distinguishing Promotion from Rebuilding Artifacts from the Same Source

## 1. Purpose and Context

In a release workflow through Sonatype Nexus Repository, artifacts typically pass through build, testing, security scanning, approval, staging, and production stages. A critical design decision is how to move a qualifying artifact from one stage to the next.

Two approaches are frequently confused:

- **Promotion:** moving an already built and tested artifact to the next state, repository, or release channel while preserving its content identity (digest/checksum).
- **Rebuild:** re-running the build process from the same source/commit to produce a new artifact. The result must be treated as a separate build and re-verified.

The same source commit does not guarantee the same artifact. Toolchains, resolved dependencies, build arguments, environments, timestamps, file ordering, signing steps, or build-generated data can produce different output bytes. Therefore, artifacts must be identified by digest and provenance, not merely by name/version or commit.

This lesson explains how to design promotion, when a rebuild is necessary, how to manage staging/release repositories, verify immutability, implement flows across Maven/npm/Docker/Raw, and handle rollbacks in a Nexus release pipeline.

**Scope:** Examples use Nexus Repository 3 and common formats. Promotion methods, copy/move, REST APIs, staging/release functionality, and plugin capabilities depend on Nexus version/edition, repository format, and license. Do not assume every Nexus edition has a single atomic promotion operation common to all formats. Check version-specific documentation and test in a sandbox before production.

## 2. How Promotion and Rebuilding Differ

| Criterion | Promotion | Rebuild from same source |
| --- | --- | --- |
| Primary input | Already built and tested artifact | Source commit/tag and build inputs |
| Activity | Change state, channel, or distribution location | Re-run compiler/package/image build |
| Output bytes | Must remain identical if copying/referencing same artifact | May be identical or different |
| Digest | Preserves digest of promoted artifact | Compute new digest and compare against old build |
| Provenance | Retains original build provenance; adds promotion event | Generates new provenance/build record |
| Testing | Results bound to that exact digest remain valid | New artifact must be re-tested |
| Risks | Wrong mapping/path/repository policy; artifact altered during copy | Non-reproducible output, dependency/toolchain drift |
| Audit | Records who promoted, from where, to where, when, and why | Records new build attempt, inputs, and outputs |

Promotion changes distribution state or release location, not compilation. If a promotion tool copies artifacts between repositories, you must confirm copied bytes are unchanged and source/destination digests match.

A rebuild is a new artifact-creation event. Even from the same commit, record the new build ID, toolchain, dependencies, parameters, and digest. Do not use test results from an old artifact to automatically validate a newly built one.

## 3. Why the Same Source Can Produce Different Artifacts

A build can depend on many inputs beyond the source commit:

- Dependency version ranges or changing metadata.
- Upstream repositories returning different packages due to mutable tags/versions or overwrite policies.
- Changes in compiler, JDK, Node, .NET SDK, base image, or build plugins.
- Different build flags, environment variables, locale, timezone, or architecture.
- Timestamps, generated files, archive entry ordering, or file permissions embedded in the output.
- Versions generated from CI run numbers or build timestamps.
- Different signing keys, certificate chains, or signing timestamps.
- Build scripts downloading tools from mutable URLs.
- Dependency cache differing from the prior build.

Consequently, the source commit is only part of provenance. To compare two builds, record source revision, dependency lock/resolution, builder image/toolchain, build parameters, environment identity, output digest, and critical external inputs.

### 3.1. Reproducible Builds

A reproducible build is the ability to produce identical output bytes when rebuilding from the same controlled inputs. To achieve this:
- Pin dependencies exactly and verify checksums.
- Pin toolchains/container builders by version or digest.
- Normalize timestamps, locale, timezone, and file ordering where formats support it.
- Control build scripts and network dependencies.
- Avoid mutable versions or unrecorded external data.
- Compare digests across independent builds.

Reproducibility is proven by comparing outputs, not assumed simply because two pipelines use the same commit. If two builds do not yield the same digest, investigate the difference before promoting.

## 4. Immutable Artifact Identity

Names and versions aid human lookup, while digests identify content bytes. Example:

```text
Artifact: payments-api 2.7.1
Source commit: 0123456789abcdef
Build ID: release-2026-11-30.42
SHA-256: 8f... (illustrative value, do not use in practice)
Repository: maven-staging
```

In a proper promotion workflow:
- The artifact is selected by repository + format-specific coordinates/path or image digest.
- The digest is computed/read from the source and recorded in the release record.
- Promotion copies/references the exact same content to the destination.
- The destination digest is verified using the corresponding algorithm.
- Metadata linking the digest to source/build/provenance is preserved.
- The promotion event is audited separately.

Do not compare only filenames: the same filename can be overwritten or contain different bytes. Do not compare only commits: the same commit can have multiple build outputs with different digests.

### 4.1. Release Manifest

A pipeline-managed release manifest can link source, build, and artifact:

```json
{
  "release": "payments-api-2.7.1",
  "source": {
    "repository": "https://git.example.org/payments/api",
    "commit": "0123456789abcdef"
  },
  "build": {
    "id": "release-2026-11-30.42",
    "builder": "ci-linux-amd64",
    "toolchain": "builder-image@sha256:APPROVED_DIGEST"
  },
  "artifact": {
    "repository": "maven-staging",
    "coordinates": "com.acme.payments:payment-api:2.7.1",
    "sha256": "REPLACE_WITH_ACTUAL_SHA256"
  },
  "sbom": {
    "path": "payments-api-2.7.1.cdx.json",
    "sha256": "REPLACE_WITH_SBOM_SHA256"
  }
}
```

This is an illustrative internal schema, not default metadata automatically understood by Nexus. Use only real hashes in release records. Manifests must be protected by ACLs and, if policy requires, signatures/attestations.

## 5. Promotion Across Release Stages

```mermaid
flowchart LR
    A["Source commit"] --> B["Build once"]
    B --> C["Candidate repository"]
    C --> D["Tests and scans"]
    D --> E{"Gates pass?"}
    E -- No --> F["Reject / investigate"]
    E -- Yes --> G["Approve promotion"]
    G --> H["Promote same artifact"]
    H --> I["Release repository"]
    I --> J["Deploy by exact version/digest"]
    J --> K["Audit and monitor"]
```

Candidate/release repository names are examples. Organizations may use staging repositories, hosted release repositories, group repositories, or release channels according to their architecture.

### 5.1. Build Once, Promote Many Flow

1. Build once from a protected source revision.
2. Publish the candidate artifact to a staging repository/channel.
3. Run unit/integration tests, vulnerability scans, license policies, and SBOM validation against that exact digest.
4. Record the manifest/provenance and test results bound to the digest.
5. An authorized person or policy engine approves.
6. Promote/copy/reference the same artifact to the release location using a supported mechanism.
7. Compare digests after promotion.
8. Production consumers pull the exact approved version/digest.

If step 7 fails, do not announce the release. Investigate the copy, transfer, metadata, checksums, and repository endpoints.

### 5.2. Promotion Does Not Replace Approval

Promotion requires explicit conditions: tests passing, security policy passing, license review (if needed), SBOM available, valid provenance, artifact unaltered, and an authorized approver. Do not let a pipeline auto-promote solely because a build job exited with code 0.

## 6. Using Staging and Release Repositories in Nexus

| Repository/channel | Purpose | Who has access |
| --- | --- | --- |
| Maven/npm/Raw candidate | Receive new builds and run tests | CI publisher, QA/security read |
| Release hosted | Distribute approved artifacts | Release automation write; consumer read |
| Consumer group | Stable endpoint for developers/builds | Consumer read |
| Quarantine/rejected | Hold rejected artifacts for investigation if policy allows | Restricted security/admin |

Separating repositories clarifies ACLs, retention, and release workflows, while reducing the risk of developers consuming unapproved candidates.

### 6.1. Native Staging/Release Features vs. Repository Copy

Some Nexus editions/formats or plugins have dedicated staging, close/release, promotion, or copy workflows. Features and APIs vary across versions/editions. For each deployment:
- Verify the promotion/staging feature is licensed and supported.
- Identify which repositories/components/assets the operation affects.
- Confirm whether the operation moves, copies, or updates state.
- Verify metadata, checksums, signatures, and associations are preserved.
- Check caller permissions and audit trails.
- Test rollback/failure behavior in a sandbox.

If no suitable native promotion feature exists, pipelines can use documented copy/download-upload methods or alternative repository conventions. When copying, verify source/destination digests and handle partial copies. Do not call an operation atomic promotion unless the system guarantees atomicity.

### 6.2. Group Repositories Do Not Auto-Approve Artifacts

Group repositories typically provide an aggregated endpoint over multiple member repositories. Adding a candidate to a group makes it visible to consumers; group membership does not itself represent an approved release status. Verify member ordering, routing, and read permissions before adding a candidate to a consumer group.

## 7. Promotion and Rebuilding by Format

### 7.1. Maven

Maven artifacts are identified by groupId, artifactId, version, classifier, and extension. Candidates and releases should keep the same coordinates or have an explicit mapping if repository policies require different version conventions.

```text
Coordinates: com.acme.payments:payment-api:2.7.1
Repository source: maven-candidates
Repository target: maven-releases
Assets: JAR, POM, sources/Javadoc, and required sidecars
```

If copying assets between repositories, verify:
- JAR, POM, sources/javadoc, and required sidecars/checksums.
- Maven metadata in the target repository.
- SHA-256 of all required assets.
- POM references and transitive dependency resolution.
- Whether the deployment policy allows overwriting versions.

Do not rebuild the JAR at the release stage just to publish to another repository if the goal is to promote the exact tested binary. If rebuilt, the release artifact is a new output and must pass gates again.

### 7.2. npm

npm packages are identified by name/version and tarball integrity. When promoting, preserve the exact tarball bytes and check integrity/SHA-512 after copying. Do not re-run `npm pack` in a release job and call it promotion, as the tarball may differ in metadata, timestamps, or file order.

Inspect package metadata at the destination, including tarball URL, version, `dist.integrity`, and dependency information. If publishing the same package/version across hosted repositories, check deployment policies and avoid overwriting published versions.

### 7.3. Docker/OCI

Container images should be identified by registry/repository and manifest digest. Promotion is typically copying the image between registry namespaces/repositories or updating a release channel/tag in a way that preserves manifest/blob digests, depending on tooling and registry support.

```text
registry.example.org/candidates/payments-api@sha256:APPROVED_DIGEST
registry.example.org/releases/payments-api@sha256:APPROVED_DIGEST
```

If only applying a release tag, verify the tag points to the same manifest digest. Do not rebuild the image at the release stage if the goal is releasing the scanned image. If an image rebuild is mandatory, the new digest requires new scanning, SBOM, and approval.

For multi-platform images, compare both the image index digest and platform manifest digests per policy. A tag can point to a different index even while keeping the same tag name.

### 7.4. Raw Artifacts

Raw hosted repositories are suited for holding binaries, installers, bundles, SBOMs, and manifests by path. Promotion can copy files from a candidate path to a release path:

```text
raw-candidates/payments-api/2.7.1/build-42/payments-api.tar.gz
raw-releases/payments-api/2.7.1/payments-api.tar.gz
```

After copying, download from the release URL and compute the hash. If the release path already exists, handle it according to deployment policy; never overwrite silently. Keep a release manifest specifying source candidate, target path, digest, and approval record.

## 8. When Is a Rebuild Necessary?

Rebuilding is appropriate when:
- The initial artifact build failed or did not meet requirements.
- Dependencies/toolchains have vulnerabilities or need updates.
- Changes are required to source code, packaged configuration, or compile flags.
- The original build environment was untrusted or provenance failed.
- The artifact is corrupted or incomplete.
- A different OS/architecture/platform variant is needed.
- Reproducibility requirements call for an independent verification build.

Rebuilding should not be the default step merely because an artifact needs to move repositories. If a tested binary can be reused byte-for-byte, promotion preserves stronger evidence.

### 8.1. Rebuilding from the Same Commit Is Still a New Build

When rebuilding:
1. Assign a new build ID/attempt.
2. Record the toolchain and builder identity.
3. Pin dependencies/inputs or record their resolution.
4. Compute the new digest.
5. Generate SBOM/provenance for the new output.
6. Re-run test/security/license gates against the new digest.
7. Compare against the previous artifact to determine why they differ.
8. Promote the new output only after approval.

If the new digest matches the old digest, that is evidence of identical output under the hash algorithm used, though provenance still reflects a distinct build attempt. If digests differ, never automatically inherit prior test results.

## 9. Promotion Verification Workflow

### 9.1. Before Promotion

- Confirm artifact identity: repository, format, coordinates/path/digest.
- Lock in the source digest and store it in the release record.
- Check that test reports match the exact digest.
- Verify SBOM/scan/license/provenance policies.
- Confirm the target repository and deployment policy.
- Verify the caller has minimal promotion/copy roles.
- Approve the change/release per process.

### 9.2. After Promotion

1. Identify the target asset by exact version/path/digest.
2. Download or inspect content from the target endpoint.
3. Recompute the checksum/digest.
4. Compare with the source digest.
5. Check metadata, signatures, SBOM, and provenance references.
6. Test consumer restore/pull/download using a read-only identity.
7. Log the promotion event: source, target, actor, timestamp, release ID, and result.

For OCI, use registry tooling to inspect manifest digests; for packages/files, hash the asset bytes against the release record. Do not rely solely on HTTP 200 or the asset name.

### 9.3. Shell Check for Files

```bash
set -euo pipefail

SOURCE="./candidate/payments-api.tar.gz"
TARGET="./release/payments-api.tar.gz"

sha256sum "$SOURCE" "$TARGET"

SOURCE_HASH="$(sha256sum "$SOURCE" | awk '{print $1}')"
TARGET_HASH="$(sha256sum "$TARGET" | awk '{print $1}')"

test "$SOURCE_HASH" = "$TARGET_HASH"
```

This example compares two existing local files. In real CI, the expected source digest should be recorded in a trusted manifest/release record and checked after copy/download, rather than trusting a local source file that could be altered within the same workspace.

## 10. Approval, Provenance, and Audit Trail

A release record should link:
- Approved source repository, commit, and tag.
- Build ID, builder identity, and toolchain.
- Artifact coordinates/path/image digest.
- Digest/checksum and signature reference.
- SBOM format/version/hash.
- Test, vulnerability, and license results.
- Promotion source/target and timestamp.
- Approver, ticket/change ID, and release notes.
- Consumer/deployment references in case rollback is required.

Original build provenance must not be replaced with fabricated documentation claiming the artifact was built in the release repository. Promotion is a new distribution event, not a new build. A separate promotion attestation/event can be created referencing the same subject digest and original provenance.

Nexus stores and distributes assets; audit capabilities, signature integration, staging approvals, and metadata APIs depend on the deployment. If more detailed evidence is required, store release records/attestations in a managed system and link them to Nexus artifacts.

## 11. Rollback After Promotion

Rollback does not necessarily mean rebuilding an older version. If the previous release artifact remains intact with a known digest, redeploying the old digest/version is usually the most reproducible recovery method.

Procedure:
1. Identify the target release to revert to by version/digest.
2. Verify the old artifact still exists and its hash/signature is valid.
3. Confirm dependency/configuration compatibility with the current environment.
4. Approve the rollback per incident/change process.
5. Deploy the exact old artifact.
6. Log the deployment/rollback event and monitor.
7. If the old artifact is no longer valid, rebuilding is a new release activity and must pass gates.

Do not delete the faulty release before capturing logs, digests, and investigation evidence. Do not retag a different digest under the same version without a clear record.

## 12. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Target digest differs from source after promotion | Copied wrong asset, overwrite, transfer error, or package repacked | Halt release, compare every asset, and inspect logs |
| Release repo has JAR but lacks POM | Promotion copied only part of Maven component | Verify complete assets/metadata and republish per workflow |
| npm tarball has same version but different integrity | Repacked or version overwritten | Inspect tarball, dist.integrity, and deployment policy |
| Docker release tag points to different digest | Tag retagged or image rebuilt | Pin manifest digest, verify manifest/index |
| Consumers still pull candidate | Group member/order or client URL unchanged | Check group routing and effective endpoints |
| Promotion API returns 403 | Caller lacks privilege | Check roles, target repo, and API permissions |
| Promotion API does not exist | Unsupported version/edition/format | Check API docs; select supported copy workflow |
| Partial copy completed | No transaction/atomic guarantee | Do not announce; reconcile source/target and retry with control |
| Rebuild from same commit yields different digest | Toolchain/dependency/time/environment drift | Compare build inputs and provenance |
| Rollback cannot find old artifact | Cleanup/retention too short | Archive releases or restore from backup per procedure |
| Signature fails verification after copy | Missing sidecar/signature or altered subject | Check signature file, subject digest, and trust policy |

### 12.1. Runbook for Inconsistent Promotion

1. Prevent the target release from being exposed on consumer endpoints.
2. Record source/target repositories, coordinates/path/digest, and promotion ID.
3. Compare digests of every critical asset.
4. Check package metadata, tags/digests, and sidecars.
5. Verify whether the copy/move operation was interrupted or retried twice.
6. Check publisher/promoter identity and request logs.
7. Preserve the source candidate as evidence.
8. Select a valid source artifact and re-promote under change control.
9. If a rebuild is necessary, generate a new build record/digest and re-run release gates.
10. Open consumer routes only after target digests and approvals match.

## 13. Practical Scenarios

**Scenario A.** From the same commit, a second build produces a JAR with a different SHA-256 than the first.

**Answer:** This is a different output and must be treated as a new build. Compare dependency resolution, JDK/compiler, timestamps, archive ordering, parameters, and builder images. Do not use test results from the old digest to approve the new digest.

**Scenario B.** A candidate artifact passed tests; the release team wants to move it to the production repository.

**Answer:** Promoting the same artifact is appropriate. Record exact identity/digest, check the target repository, copy/reference using version-supported capabilities, verify the destination digest, then log the approval/promotion event.

**Scenario C.** The release pipeline re-runs Maven package from the same commit before deploying.

**Answer:** The pipeline rebuilt the artifact. If the goal was only to publish the tested artifact, take/promote the candidate asset. If the rebuild was intentional, a new build ID, new digest, and re-testing/re-scanning are required.

**Scenario D.** Docker tag 2.7.1 in staging and release match, but digests differ.

**Answer:** A tag does not prove the same image. Halt promotion, compare manifest/index digests, platform manifests, and image provenance; locate the retag/rebuild operation.

**Scenario E.** Nexus copied a Maven JAR successfully, but without the POM.

**Answer:** The component was not promoted completely. Identify mandatory assets by coordinates/classifiers, metadata, and checksums; complete the destination before announcing.

**Scenario F.** No suitable staging promotion feature exists in the active Nexus edition.

**Answer:** Do not call undocumented internal endpoints. Choose a REST/API or copy workflow documented for your version/format, or use repository/path conventions; check bytes/hashes and partial failures.

**Scenario G.** Production release fails and needs to revert to the previous version.

**Answer:** Select the verified older version/digest, confirm compatibility, and redeploy it. No need to rebuild old source if the old artifact remains valid; log the rollback event.

## 14. Promotion/Rebuild Acceptance Checklist

- [ ] Clearly defined whether the goal is promotion or rebuild.
- [ ] Source commit/tag and build ID recorded.
- [ ] Artifact identified by coordinates/path/digest, not just name/tag.
- [ ] Dependencies, toolchain, builder, and build parameters have provenance.
- [ ] Test/security/license results bound to the exact artifact digest.
- [ ] SBOM and signature/provenance references stored in release record.
- [ ] Target repository, format, policy, and promoter permissions verified.
- [ ] Nexus version/edition supports the chosen staging/promotion workflow.
- [ ] If copied, all required assets/metadata/sidecars were handled.
- [ ] Source and target digests/checksums match after promotion.
- [ ] OCI manifest/index and platform digests verified within scope.
- [ ] Candidates are not accessible to production consumers prior to approval.
- [ ] Promotion event records source, target, actor, timestamp, and approval.
- [ ] Rebuilds receive a new build ID/digest and re-run release gates.
- [ ] Rollback identifies old version/digest and retention is sufficient.
- [ ] Runbooks exist for mismatches, partial copies, overwrites, and unsupported APIs.

## 15. Conclusion

Promotion and rebuilding serve two distinct objectives. Promotion advances an already built, tested, and approved artifact to the next distribution channel; it must preserve bytes and verify source/destination digests. Rebuilding re-runs the process from source, creates a new build attempt, and can produce different outputs even when the commit has not changed.

In Nexus, select staging/release repositories and promotion mechanisms based on supported version, edition, and format. Bind release records to coordinates/path/digest, provenance, SBOMs, tests, and approvals. Only publish a target after verifying its contents; if rebuilt, re-run gates on the new digest. This discipline keeps released artifacts traceable, reproducible, and rollback-ready without confusing source code with the actual bytes deployed.
