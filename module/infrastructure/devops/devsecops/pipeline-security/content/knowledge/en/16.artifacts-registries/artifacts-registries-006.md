# Preventing Artifact Replacement After Approval

In the **DEVSECOPS_PIPELINE_SECURITY** module, an artifact may have passed source code review, dependency checks, vulnerability scanning, provenance verification, and release approval. However, if registry contents can be overwritten, tags can be repointed to a different digest, or the deployment pipeline re-resolves a mutable reference name, the system can still ship a different artifact to production after the approval decision was made.

To prevent this, approval decisions must bind to an **immutable content identifier**—typically the artifact's cryptographic digest. Registries must protect write, delete, retag, and administrative permissions; pipelines must promote the exact same artifact across environments; and deployment systems must re-verify the digest, signature, provenance, and security gate results at time of use. Package names, versions, or tags help humans locate artifacts, but they never replace digests when proving which exact bytes were approved.

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain why tags, filenames, and version labels are insufficient to identify an approved artifact.
- Use immutable digests to link build, scan, approval, promotion, and deployment.
- Design registry permissions to prevent unauthorized overwrites, deletes, retags, and metadata changes.
- Promote the exact same artifact across repositories/environments without rebuilding or altering content.
- Verify signatures, provenance, SBOMs, and security gates bound to the exact digest.
- Prevent race conditions and TOCTOU between verification time and deployment time.
- Apply admission/deployment policies, auditing, and incident response procedures when artifact replacement is detected.

## 1. Risks of Artifact Replacement After Approval

Artifacts are typically stored in package registries, OCI registries, object storage, or release systems. Many systems allow users to attach tags or version labels to content. If registry policy does not enforce immutability, the same name can be reused for different content.

For example, consider a pipeline that performs:

1. Build `service-api:2.8.0`.
2. Scan for vulnerabilities and approve tag `service-api:2.8.0`.
3. Another account or job overwrites that tag to point to a different image.
4. Deployment pulls `service-api:2.8.0` again by tag.

In the final step, production may receive content that was never scanned or approved. Initial verification results can still show PASS because they ran against the old digest, while the current tag now points to a new digest.

Common replacement vectors:

- A publisher overwrites an already-released version/package.
- An administrator deletes an artifact and uploads different content under the same name.
- An OCI tag such as `stable`, `release`, or `2.8.0` is moved to a different digest.
- The pipeline scans by tag, and deployment also pulls by tag at a later time.
- A mirror or replication job receives different content from upstream without verifying the digest.
- A cache returns stale or poisoned bytes under a familiar package name.
- Rebuilding at the deploy stage creates a new artifact while reusing the old version label.
- Approval metadata, signatures, or attestations are replaced alongside the artifact.
- An overly permissive write account modifies manifests, aliases, or release pointers after approval.

The core issue is that the approval decision was not tightly bound to specific content, or the approved content was not re-verified at the consumption point.

## 2. Distinguishing Reference Names from Content Identifiers

Artifact names and digests serve two distinct purposes. Names are human-readable and convenient for operators; digests precisely identify content via a cryptographic hash algorithm.

| Identifier | Example | Property | Usage |
|---|---|---|---|
| Package name | `service-api` | May exist across many versions and sources | Search, display, and categorization. |
| Version | `2.8.0` | Carries release meaning but can be overwritten if registry permits | Compatibility and release management. |
| Tag | `stable`, `production`, `2.8.0` | Often a mutable pointer | Convenient alias; never use as sole evidence. |
| File path/URL | `releases/service-api.tar.gz` | Storage location that may serve different bytes over time | Artifact access; requires digest verification after download. |
| Digest | `sha256:<DIGEST>` | Specific content identifier via hash algorithm | Binds approvals, signatures, scans, promotions, and deployments. |

A tag can remain unchanged while the underlying content changes. Conversely, the same digest can be referenced by multiple tags or copied across multiple repositories. Therefore, store both names/versions for usability and digests for integrity control.

### OCI Image References

Example:

```text
registry.example.internal/team/service-api:2.8.0
registry.example.internal/team/service-api@sha256:<IMAGE_DIGEST>
```

The first reference uses a tag. The second uses a digest. For approval and deployment steps, use the verified digest. Tags may still be retained for search or release viewing, but they must not determine the actual content that runs.

### Packages and Archive Files

For package managers or file releases, record the digest of the exact downloaded file and compare it after fetching from the registry. Never assume a URL or version string guarantees immutable bytes. If the package manager supports lockfiles with integrity/hash fields, validate those values and link them to the approval record.

## 3. Binding Approvals to the Exact Digest

An approval is meaningful only when it describes a specific artifact. An approval record should contain:

- Package/image name and display version.
- Approved artifact digest.
- Source repository/registry and namespace.
- Source commit and builder identity from provenance.
- Signature and provenance verification outcomes.
- SBOM and vulnerability/license scan results bound to the digest.
- Security policy version and evaluation timestamp.
- Approver person or workload, justification, and timestamp.
- Permitted environment or scope of use.
- Expiration or re-evaluation triggers if required by policy.

Never store decisions merely as "version 2.8.0 approved." If the version label is overwritten, that record no longer identifies which bytes were approved. Approvals must reference the digest; whenever the digest changes, a new verification and decision are required.

### Any Content Modification Creates a New Object Requiring Re-Evaluation

If an artifact is recompressed, has metadata edited, is re-signed in a way that modifies bytes, or undergoes format conversion, the digest may change. Never automatically carry forward an old digest's approval to a new digest. Transformation steps require a record linking the input digest to the output digest, the executing tool, builder identity, and appropriate fresh verification evidence.

## 4. Designing Registry Permissions by Role

The registry is a security boundary of the release chain. An account permitted to upload artifacts should not automatically be permitted to delete packages, overwrite versions, move release tags, or alter verification policies.

Role separation:

| Role | Appropriate Permissions | Permissions That Should Be Denied by Default |
|---|---|---|
| Build uploader | Upload artifacts to staging repository or build-run namespace | Delete releases, overwrite released versions, modify registry permissions. |
| Release publisher | Publish approved digests to the release repository | Alter artifact bytes, bypass security gates, or administer the registry. |
| Consumer/deployer | Read artifacts by digest from authorized repositories | Upload, retag, delete, or alter approval metadata. |
| Repository curator | Quarantine, promote, or deprecate per policy | Alter approved artifact content without creating a new digest. |
| Registry administrator | Administer configuration, storage, replication, and permissions | Use admin credentials in routine pipelines. |
| Security approver | Read evidence and record approval decisions | Alter artifact bytes or grant broad publisher rights to themselves. |

Permission principles:

- Use separate identities per pipeline/service; never share publisher tokens across repositories.
- Separate staging upload permissions from release publish permissions.
- Separate write from delete, overwrite, retag, and permission administration.
- Use short-lived tokens or workload identities scoped to repository, namespace, and action.
- Never grant registry admin permissions to build runners or deployment jobs.
- Require independent approval for changes to policies, retention, immutability, and replication.
- Revoke identities of decommissioned jobs/repositories.
- Audit all uploads, overwrites, deletes, retags, promotions, and permission changes.

If the registry platform cannot isolate individual actions, use separate repositories, separate service accounts, or an intermediary promotion layer to narrow permission scopes. Never expose credentials capable of modifying release artifacts to jobs processing pull requests or untrusted code.

## 5. Enabling Immutability Mechanisms in Registries and Object Storage

Where supported by the platform, enable policies that prevent overwriting release versions/tags. Depending on the system, these may be called immutable tags, immutable packages, write-once, retention locks, or object locks.

Design should ensure:

- Published release versions cannot be overwritten with different bytes.
- Release tags are protected from moving outside approved workflows.
- Released artifacts cannot be deleted by routine publishers.
- Metadata associated with digests and approvals has separate write permissions.
- Object storage uses appropriate versioning/retention to reduce deletion or replacement risk.
- Backups and replication preserve digests, metadata, and verification evidence.
- Break-glass procedures require dedicated approvers, expirations, and separate auditing.

Not all registries enforce absolute immutability. When lacking native support, combine strict ACLs, append-only release repositories, non-reused version naming, independent auditing, and consumer-side digest verification. Practically test that upload, delete, retag APIs, and administrative overrides cannot bypass policy.

### Never Reuse Released Versions

If a defect is found in artifact `2.8.0`, do not upload fixed bytes under the same version. Create a new version or release revision, compute a new digest, generate new provenance/attestation, rerun gates, and re-approve. Keeping versions immutable allows consumers to know exactly what content a version ever represented.

## 6. Build Once, Promote the Same Artifact

A core principle is to build an artifact once in a controlled environment, then promote that exact artifact across environments. Never rebuild source separately for staging and production when the goal is guaranteeing production receives the exact verified content.

Reference flow:

1. Build creates the artifact and digest in a staging repository.
2. Generate provenance, SBOM, and signatures/attestations bound to the digest.
3. Run security gates against that exact digest.
4. Record approval for the digest and permitted environments.
5. Promotion moves the exact same content to the release repository or namespace.
6. Verify the destination digest after copy/replication.
7. Deployment fetches the artifact by digest and re-verifies evidence.

Promotion should be an access-control transition or verified content copy—not re-running a build script. If copying between registries alters manifest representations or bytes, compute the new digest and generate transformation evidence linked to the source digest; never assume the old digest still describes the new content.

### Why Not Rebuild at Deploy Time?

Rebuilding can pull newer dependencies, use a different toolchain, run in a different environment, or execute altered scripts. Even with the same source commit, the resulting artifact may differ from the one that passed gates. The deploy stage should consume a verified artifact rather than re-resolving dependencies and compiling source.

## 7. Preventing TOCTOU Between Scan and Deploy

TOCTOU (time-of-check to time-of-use) occurs when a system inspects an object at one point in time but uses a different object or modified version later.

Unsafe example:

1. Scanner scans `service-api:stable` and records PASS.
2. Tag `stable` is moved to a different digest.
3. Deployment pulls `service-api:stable`.
4. Production runs an unscanned digest.

To prevent this:

- Resolve tags to digests immediately upon artifact intake.
- Persist that digest in scan results, approvals, and release records.
- Never reuse mutable tags across promotion/deploy steps.
- Verify the actual digest after pulling and prior to startup.
- Verify signatures/provenance/attestations bound to that exact digest.
- If a tag is used to locate an artifact, resolve it once and pass the digest through all subsequent steps.
- Whenever a digest changes, invalidate prior approvals and rerun required gates.

Never let the deploy step fetch the latest tag after approval completes. Deployment input must be the approved immutable digest.

## 8. Verifying Signatures and Provenance at Time of Use

Verification during build or publish is necessary but insufficient if the artifact can be replaced afterward. Consumers must re-verify at download or deployment time.

Policy verification should check:

1. Digest of received bytes matches the digest recorded in the release/approval record.
2. Artifact or attestation signature is valid against a managed trust anchor.
3. Signer identity and issuer are on the allowlist.
4. Provenance subject matches the digest being used.
5. Source repository, commit, and builder identity satisfy policy.
6. SBOM and scan results reference the exact same digest.
7. Approval is still valid and applies to the target environment/service.
8. Artifact has not been quarantined, revoked, or blocked since approval.

A valid signature does not automatically prove an artifact was approved. An artifact could be signed by a valid key outside an authorized release workflow. Verify signer identity, predicates/provenance, and approval policy.

### Cosign Example for OCI Images

The example below illustrates keyless signature verification against a specific digest:

```bash
cosign verify \
  --certificate-identity 'https://github.com/example-org/service-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
  registry.example.internal/team/service-api@sha256:<APPROVED_DIGEST>
```

Identity, issuer, registry, and digest values are placeholders. Use the actual approved release identity, check platform-specific subject/claim configurations, and pin the verification tool version. After signature verification, also validate provenance, approvals, and policies; do not rely solely on the verification command's exit code when policy mandates additional conditions.

## 9. Controlling Promotion Across Registries and Environments

Promotion may happen between staging and release repositories, across regional registries, or across dev/test/staging/production environments. Every transition must preserve the link to the approved artifact.

A promotion record should capture:

- Source repository/registry and destination repository/registry.
- Artifact name, version, and pre-transfer digest.
- Post-transfer digest and comparison outcome.
- Tool/service executing promotion and its identity.
- Approval reference, policy version, and permitted environment.
- Timestamp, request ID, and requesting user/workload.
- Whether signatures/provenance/attestations were preserved or newly generated.
- Transformation reason if representation or metadata changed.

### Promoting by Digest

Promotion APIs or scripts must accept the approved digest as input—never accept a tag name and resolve arbitrary content at runtime. After copying, read back the digest from the destination and verify it matches the source when content is unchanged.

If the destination registry generates a different manifest or converts media types, explicitly record the new digest. Create a signed or audited transformation record linking source digest to destination digest and naming the tool/version that performed it. Security gates must apply to the final digest to be deployed.

### Promotion Must Not Lose Evidence

Copying an artifact while dropping signatures, provenance, or SBOMs prevents consumers from verifying origin. If the registry does not automatically replicate referrers/attestations, add an explicit step to transfer them and re-verify. Do not mark promotion complete until both the artifact and mandatory evidence exist at the destination.

## 10. OCI Images: Manifest Lists and Multi-Architecture

For multi-architecture OCI images, a tag can point to an image index/manifest list where each platform has its own manifest and layer digests. You must identify which digest is approved and which manifest the runtime will actually pull.

Items to verify:

- Digest of the image index/list and list of published platforms.
- Manifest digest for each supported platform.
- Whether signatures/provenance apply to the index, individual manifests, or both per policy.
- Runtime target architecture and actual pulled digest.
- SBOM/scan results corresponding to platform-specific images if content differs.
- Whether registry mirrors preserve the index and child manifests or perform conversions.

If approval covers only one platform's digest while production runs another platform, the approval decision may not cover the actual image. Explicitly state in policy whether the index digest or child manifest digest is used, and verify the exact digest consumed by the runtime.

## 11. Package Registries and File Artifacts

Digest principles apply to package managers and file releases—not just container images.

### Package Versions

- Enable immutable packages/versions if supported by the registry.
- Block publishers from overwriting released versions.
- Use integrity hashes/lockfiles and verify bytes after download.
- Store signature/provenance references alongside the package digest.
- Separate publish, yank/deprecate, and delete permissions.
- Prevent pipelines from resolving yanked/revoked packages for new builds per policy.

### File Releases and Archives

- Generate digests for each file and the release manifest.
- Sign the manifest listing filenames, sizes, digests, and release metadata.
- Place artifacts in object storage with appropriate versioning/retention.
- Never reuse release URLs to serve different content without creating a new version/digest.
- Verify digests after downloading from CDNs, mirrors, or object stores.
- Protect object delete and metadata modification rights.

Two files with the same name and size can still contain different bytes. Comparing names, version labels, or file sizes never replaces computing a digest.

## 12. Protecting Metadata, Tags, and Release Pointers

Metadata can also be altered to trick users into selecting the wrong artifact. For instance, a release manifest can point to a different digest; a `production` tag can be moved; an alias in a package index can change the default version.

Controls:

- Restrict permissions to create/edit tags, aliases, channels, and release manifests.
- Store metadata change history and audit logs in an independent system.
- Sign release manifests or store digest-bound approval records.
- Prevent consumer pipelines from modifying release tags.
- Protect registry admin APIs and credentials with MFA/SSO or workload identity.
- Require independent review when changing default channels or retagging production artifacts.
- Alert whenever a tag/alias points to a new digest after approval was recorded.
- Re-verify metadata and digests at the consumer; do not trust long-lived metadata caches.

Tags may still serve UX needs, but deployment systems should obtain digests from verified release records. If an operator supplies a tag, the system must resolve and display the digest/approval prior to execution.

## 13. Caches, Mirrors, and Replication Must Not Silently Alter Artifacts

Caches and mirrors can serve artifacts from locations outside the origin registry. They must preserve bytes and verification metadata.

Requirements:

- Cache keys and records must bind to digests, not just names/tags.
- Verify digests after fetching from caches or mirrors.
- Isolate caches by trust tier and repository; never let untrusted jobs populate caches used by releases.
- Mirrors must preserve or forward required signatures, provenance, SBOMs, and release metadata.
- Replication must record source/destination digests and completion status.
- Prevent mirrors from overwriting immutably locked versions.
- When upstream or source artifacts are revoked, update mirror/cache state and halt further distribution.
- Establish purge/quarantine and auditing procedures when mismatches occur.

If a mirror recompresses, converts media types, or modifies manifests, digests may change. In that case, create a transformation record and apply checks to the destination content. Never use an upstream checksum to validate a transformed copy.

## 14. Admission Control at Deployment Time

Pipeline checks can be bypassed via alternative deployment paths, administrative accounts, or automation outside the standard workflow. Admission control enforces policy directly at the cluster or workload runtime platform.

For Kubernetes or similar platforms, policy can require:

- Image references must use digests, not mutable tags alone.
- Registries must belong to an allowlist.
- Image signatures must be valid for authorized signer identities.
- Provenance must show repository, commit, and builder compliant with policy.
- Artifacts must hold valid approvals for the target environment/namespace/service.
- Images must not be in revoked/quarantined state.
- Scan/attestation evidence must bind to the exact digest.
- Reject unverified new images when the admission service is unavailable, if policy requires fail-closed behavior.

Admission controllers or policy engines must be protected as privileged components. Restrict who can edit policies, disable webhooks, or create exceptions. Audit all allow/deny decisions and policy changes.

### Example Kubernetes Manifest Using a Digest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-api
spec:
  template:
    spec:
      containers:
        - name: service-api
          image: registry.example.internal/team/service-api@sha256:<APPROVED_DIGEST>
```

The manifest references the approved digest. The placeholder must be replaced with the actual digest from the verified release record. Admission policy still needs to verify signature, provenance, registry, and approval; writing a digest into YAML does not itself prove the digest is valid.

## 15. Preventing Replacement via Admin Privileges and Break-Glass

Registry admin permissions can often bypass constraints that normal publishers cannot change. Therefore, protect both routine admin actions and emergency procedures.

- Enforce SSO/MFA and individual admin accounts; never share admin credentials.
- Separate admin roles for storage, identity, retention, and repository policies where supported.
- Require dual approval or change-management processes to disable immutability, delete releases, or modify trust policies.
- Limit admin session lifetimes, audit actions, and alert on anomalous activity.
- Break-glass access requires justification, ticket/incident reference, approver, and expiration.
- After break-glass usage, review all affected artifacts/tags/metadata and verify digests.
- Rotate credentials if exposure is suspected; revoke unnecessary sessions and tokens.
- Conduct periodic permission reviews and remove unused admin accounts.

Never allow a single user to modify an artifact, alter approval records, and delete audit logs of that action. These functions must be separated or backed by independent immutable logs.

## 16. Auditing and Detecting Artifact Replacement

Audits must record every operation that changes how artifacts are discovered or consumed—not only byte uploads.

Events to capture:

- Upload/publish: identity, repository, package/version, digest, and source run.
- Tag/alias change: before/after values and corresponding digests.
- Overwrite/delete/undelete: actor, API, object version, and reason.
- Promotion/replication: source/destination, before/after digests, tool, and approval reference.
- Signature/attestation: signer identity, subject digest, and verifier outcome.
- Approval: approving person/workload, policy version, environment, and timestamp.
- Download/pull/deploy: consumer identity, actual digest, target, and run/deployment ID.
- Policy/permission change: modifier, old/new permissions, and approval.
- Quarantine/revoke: reason, package/digest, and impact scope.

Ship audit logs to a system independent of the registry and runners; restrict edit/delete permissions. Correlate events via digest, request ID, run ID, and deployment ID to query the entire artifact lifecycle.

### Required Alerts

- A release tag's digest changes after approval was recorded.
- An overwrite/delete/retag occurs on a release repository.
- A publisher uploads an already-existing version.
- A deployed artifact has a digest differing from release approval.
- Replication/mirroring returns a digest differing from source.
- Deployment pulls via mutable tag or lacks a digest in the release record.
- Attestations/approvals are deleted, replaced, or become unqueryable.
- A routine account performs administrative or break-glass actions out of process.

## 17. Responding When Artifact Replacement Is Detected

Whenever an actual digest differs from the approved digest, treat it as an integrity incident until the cause is verified.

1. **Halt promotion/deploy:** block the artifact and associated tags from further use.
2. **Identify digests:** gather the approved digest, current registry digest, and actual digest in the runtime environment.
3. **Preserve evidence:** save registry audits, tag history, object versions, request IDs, approval records, signatures, and deployment logs.
4. **Quarantine:** move the suspect artifact to quarantine or an investigation repository; block new consumer pulls.
5. **Assess scope:** query all pipelines, environments, and workloads that consumed the affected digest.
6. **Audit permissions:** identify which identity uploaded, retagged, deleted, or modified metadata; revoke potentially compromised tokens/sessions.
7. **Re-verify origin:** retrieve the artifact from a trusted build store or backup and verify digest, signature, and provenance.
8. **Recover:** publish the correct artifact under a new version/release or restore the object version via a controlled process; never silently reuse the same version.
9. **Redeploy:** deploy only verified digests with fresh approvals if content or policy changed.
10. **Fix root cause:** remediate registry ACLs, immutability, pipeline references, admission policies, replication, or audit gaps.

If the artifact already ran in production, evaluate under that environment's incident response process. Never merely repoint the tag back to the old digest and close the incident; determine who made the change, which artifact actually ran, and whether credentials or the control plane were compromised.

## 18. Testing Anti-Replacement Controls

Controls must be tested periodically using test repositories and test artifacts—never against real production releases.

| Test Scenario | Expected Outcome |
|---|---|
| Routine publisher attempts to overwrite a released version | Registry rejects operation and logs audit event. |
| Consumer attempts to retag a release artifact | Unauthorized; request denied. |
| Mutable tag changes digest after scan | Gate/deploy detects mismatch and halts. |
| Artifact copied to another registry | Digest re-verified; required evidence remains queryable. |
| Mirror returns different bytes from upstream | Digest mismatch; artifact quarantined and promotion blocked. |
| Approval record references digest A while deploy receives digest B | Deployment rejected. |
| Valid signature from non-allowlisted signer | Policy rejects. |
| Artifact revoked after approval | Consumer/admission blocks new usage per policy. |
| Cache returns stale or unknown-origin artifact | Digest/approval check fails or cache entry bypassed. |
| Registry admin uses break-glass | Approval, expiration, auditing, and post-review enforced. |
| Deployment manifest uses tag instead of digest | Admission policy rejects or requires resolution/approval before running. |

Tests should confirm both the denial outcome and generated audit events. A blocked action without a log impairs investigation; a PASS log does not prove the registry actually prevents overwrites.

## 19. Post-Approval Artifact Replacement Prevention Checklist

- [ ] Every release artifact has an immutable digest and an approval record referencing that digest.
- [ ] Tags/versions act only as aliases; scan, promotion, and deploy pipelines pass explicit digests.
- [ ] Registries enforce immutability/write-once or equivalent ACLs and append-only repositories.
- [ ] Upload, publish, retag, overwrite, delete, and administration permissions are separated.
- [ ] Publishers cannot alter released artifacts or out-of-scope approval records.
- [ ] Build once; promote the exact same artifact across environments without rebuilding at deploy stage.
- [ ] Digests are verified after upload, copy, replication, cache restore, and pull.
- [ ] Signatures, provenance, SBOMs, and scan results bind to the exact subject digest.
- [ ] Approvals record signer/builder, source commit, policy version, environment, and timestamp.
- [ ] Deployment/admission verifies digest, signer, provenance, approval, and revocation status.
- [ ] Multi-architecture OCI images explicitly identify approved index digests and platform manifest digests.
- [ ] Mirrors/caches preserve or re-link evidence; mismatches halt promotion.
- [ ] Registry admin, break-glass, and policy changes are protected, approved, and independently audited.
- [ ] Audits log upload, overwrite, delete, retag, promotion, pull, deploy, and permission changes.
- [ ] Alerts fire when a release tag's digest changes or deployment uses a digest mismatching approval.
- [ ] Tests cover overwrites, retags, digest mismatches, revoked artifacts, and unauthorized signers.
- [ ] Procedures exist for quarantine, investigation, credential revocation, and restoring valid artifacts.

If an item is unmet, document the affected registry/repository, artifact/version/digest, permission or pipeline step, owner, and remediation deadline. Prioritize paths permitting content modification after scanning, approval bypass, or deployment via mutable tags.

## Conclusion

Preventing artifact replacement after approval requires binding release decisions to immutable digests and re-verifying them at every point of use. Registries must restrict upload, overwrite, retag, delete, and admin rights; pipelines must build once, promote the exact same artifact, and verify digests after replication; deployment/admission controls must check signatures, provenance, approvals, and revocation status on the exact digest to run. When tags serve solely as aliases, independent audits record the full lifecycle, and all mismatches are blocked, organizations can ensure production receives the exact artifact tested and approved in the CI/CD pipeline.
