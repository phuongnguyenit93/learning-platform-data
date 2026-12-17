# Verifying Content When Downloading Artifacts Between Stages

Artifacts often cross multiple boundaries before running: from a build job to an internal registry, from a registry to a staging store, from staging to production, or from one network zone to another. Every download, copy, extraction, cache restore, or promotion can alter content if the source is untrusted, data is replaced, tags are moved, or tools convert formats. Connecting over HTTPS protects the transport channel, but it does not by itself prove that the received artifact is the exact artifact that was built and approved.

Within **DEVSECOPS_PIPELINE_SECURITY**, artifact content must be verified at every ingestion point and handoff boundary. Use immutable digests to identify content, check signatures and provenance against trust policy, verify the registry origin, and record the outcome alongside job identity and environment. Promote or deploy only when the received content matches approved evidence. When verification fails or evidence is insufficient, the response must be quarantine and investigation—never automatic bypass.

## 1. Why Re-Verify as Artifacts Pass Between Stages?

A pipeline may use the same artifact name in multiple places without the content in those places necessarily being identical. Risks emerge when:

- Tags like `latest`, `stable`, or `release` are overwritten to point to a different digest.
- An intermediate registry or mirror returns a different package/image than the approved content.
- An artifact is altered during download, copy, extraction, repackaging, or format conversion.
- A job with registry write access is compromised or a publish token is misused.
- A cache returns stale data, data written by an untrusted job, or content mismatched to the cache key.
- An artifact is copied to another registry without preserving links to metadata, signatures, or attestations.
- An operator selects the wrong repository, namespace, version, or architecture.
- The deployment system uses mutable tags instead of the approved digest.

Therefore, checking only at build time is insufficient. Verify when ingesting artifacts from upstream sources, after transit through intermediate registries, prior to promotion, prior to deployment, and when inspecting running workloads if supported by the platform.

## 2. Distinguishing Transport Authentication from Content Verification

TLS/HTTPS authenticates the endpoint via certificates and protects data in transit from eavesdropping or tampering by third parties, provided trust stores and TLS configurations are valid. However, TLS does not prove that the content hosted on the server is the content that was built and reviewed. If a publish account, registry, or upstream is compromised, the server can deliver malicious content over a completely valid HTTPS connection.

Verification layers must work together:

| Layer | Question Answered | Limitation |
|---|---|---|
| TLS and endpoint authentication | Are we connecting to an authenticated server with a protected channel? | Does not prove artifact content is the approved build. |
| Digest/checksum | Do received bytes or manifests match the expected content identifier? | Does not prove who created the content or whether it is safe. |
| Artifact signature | Was the content or manifest signed by a trusted key/identity? | Requires verifying trust root, signing identity, and signature scope. |
| Provenance/attestation | From which source, builder, workflow, and inputs was the artifact created? | Trustworthy only if evidence and builder are verified. |
| Policy/security gate | Does the artifact satisfy release and deployment requirements? | Policy must have proper scope and complete input evidence. |

Never substitute one layer for another. HTTPS, digests, signatures, provenance, and policies answer different questions.

## 3. Identifying Artifacts by Immutable Digest

Tags, filenames, and version labels help humans locate artifacts but can be altered. A cryptographic digest computed from content accurately identifies the exact artifact to receive.

- For container images, use the OCI manifest digest or index digest according to platform requirements.
- For packages, binaries, or archives, use checksums such as SHA-256 per format and organizational policy.
- For multi-file artifacts, use a manifest containing each file's digest and the composite manifest digest.
- For bundles with multiple images or packages, explicitly record each digest and component relationships.
- Never resolve a digest from a tag at deploy time and treat it as the approved digest; obtain the digest from build/provenance records or trusted promotion decisions.
- Upon receipt, compute or request the registry to return the digest and compare it against the stored record.

Example of referencing an image by digest:

```text
registry.example.invalid/platform/service-api@sha256:<approved-manifest-digest>
```

Never use placeholders in real configurations. Digests must be obtained from verified publish outputs and linked to provenance/attestations of that exact build.

### Multi-Architecture Image Considerations

An OCI index can reference multiple child image manifests for different architectures. Store the index digest and determine the specific child manifest digest selected for the target runner or cluster. If only a tag is recorded, one environment may pull a different image than another. If policy requires consistent per-platform content, verify both the index and child manifests and record the actual platform.

## 4. Verifying Checksums for Packages, Binaries, and Archives

For directly downloaded files, pipelines can compute SHA-256 after download and compare against an expected value stored in trusted configuration or metadata.

Example:

```sh
curl --fail --location --output tool.tar.gz "$APPROVED_URL"
printf '%s  %s\n' "$EXPECTED_SHA256" "tool.tar.gz" | sha256sum --check --status
tar -tzf tool.tar.gz
```

Extract only after the checksum succeeds and after inspecting the archive's path listing. `APPROVED_URL` and `EXPECTED_SHA256` must come from reviewed sources; never download both a binary and its checksum from the same unverified endpoint and treat them as two independent pieces of evidence. If the vendor provides a digital signature, verify the signature using an established trusted public key.

On Windows, compute hashes using `Get-FileHash -Algorithm SHA256 -LiteralPath <path>` and compare against the expected digest in the release record. Ensure the file cannot be modified between hashing and tool execution; ideally move the file to a read-only isolated directory or verify immediately prior to execution.

A checksum only confirms that content matches an expected value. It does not prove the package is safe, vulnerability-free, or produced by a legitimate publisher. Combine origin verification, signatures, provenance, and scans.

## 5. Verifying Signatures and Provenance Before Trusting

A digest tells you which content was received; signatures and provenance establish who created it and by what process.

Before using an artifact:

- Verify the signature against an organization-managed trust root, issuer, or public key.
- Verify the attestation subject points to the exact digest of the received artifact.
- Verify the builder identity and workflow authorized to produce that artifact type.
- Check the repository, commit SHA, workflow revision, and materials/dependencies.
- Check validity periods, signing timestamps, key revocation status, and applicable policies.
- Verify required security gate results, scans, and approvals.
- Record verification outcomes alongside the digest and executing job identity.

A valid signature does not by itself prove source code safety. If a trusted builder is compromised, it can sign malicious artifacts. Consequently, policies must bind signing identity, builder, source code, workflow, and inputs.

Example command to verify an image using a signing tool:

```sh
cosign verify --key trusted-publisher.pub \
  registry.example.invalid/platform/service-api@sha256:<approved-digest>
```

This illustrates public-key verification mode. In production systems, use independently distributed and protected public keys/trust roots, validate tool output, and additionally verify provenance per policy. Never use keys bundled alongside the artifact or provided by the same unverified source.

## 6. Verifying at Every Registry Boundary

An artifact may traverse multiple registries: build registry, shared registry, regional mirror, staging registry, and production registry. Each boundary requires an explicit verification step.

| Boundary | Required Verification | Evidence Recorded |
|---|---|---|
| Builder → build registry | Post-publish digest, signature/provenance, publisher permissions, and target repository | Build run, builder identity, digest, attestation reference |
| Build registry → intermediate registry | Source digest, target digest, copy result, and signature metadata | Source/destination repository, before/after digests, copy tool, timestamp |
| Intermediate registry → staging | Approved digest, provenance, scans, and environment policy | Promotion record, approver, gate results, digest |
| Staging → production | Tested digest, production approval, origin, and signatures | Deployment request, approver, deployer identity, digest, outcome |
| Registry → runner/cluster | Pulled content matches specified digest and runtime policy | Runtime image ID/digest, platform, timestamp, workload identity |

Do not verify solely at the first registry. If an intermediate registry permits overwriting or broad publish permissions, that boundary must be independently verified.

## 7. Copying Artifacts Between Registries

When copying images/packages between registries, the objective is to preserve approved content and carry over required evidence. Copy tools may alter manifest media types, layer compression, or metadata depending on options and destination formats. Therefore, never assume the target digest always matches the source digest if conversion changes manifest bytes.

Recommended procedure:

1. Fetch the source artifact by approved digest, never by tag alone.
2. Verify signatures/provenance and source read permissions prior to copying.
3. Use registry-aware tools with error checking, avoiding unnecessary extraction/repackaging.
4. Record source repository, source digest, target repository, tool, and copy options.
5. After copying, query or compute the target digest and compare it to the source digest.
6. If digests differ, identify the exact format/manifest/layer change; never auto-accept.
7. If content or manifest changes are intentional, generate a new transformation record, re-verify content, and issue appropriate attestations for the target digest per policy.
8. Verify that signatures, referrers/attestations, and SBOMs were preserved or re-linked to the exact digest.

For OCI images, if copying preserves manifests and blobs, the manifest digest can remain unchanged. If the tool converts media types or reconstructs manifests, the digest may change even when layer bytes match. In that case, distinguish the manifest digest from individual layer/config digests and document the transformation. Never alter old provenance to pretend the target digest was the original subject; issue transformation evidence linking the two digests.

## 8. Using Quarantine Before Admitting Artifacts to Trusted Registries

Artifacts newly downloaded from external sources or transferred from unmanaged registries should pass through quarantine before entering release pipelines.

A quarantine zone requires:

- A dedicated repository or bucket with restricted write access, inaccessible for direct pull by production workloads.
- No automatic execution or extraction of unverified content.
- Scanning for malware, secrets, vulnerabilities, and package/image structure per policy.
- Verification of digest, signature, provenance, publisher, and release source.
- Inspection of archive paths, symlinks, executables, and anomalous contents prior to extraction.
- Recording the person/role admitting the artifact, origin, timestamp, digest, and check results.
- Promoting to the trusted registry only after gates pass and an explicit decision is made.

Quarantine is not an absolute sandbox. Scanning tools themselves process untrusted data; run them in sandboxes, keep scanners updated, and restrict access permissions. Never supply production secrets to artifact-scanning jobs.

## 9. Protecting Download and Extraction Operations

Artifacts can cause harm even before execution. Malicious archives may contain path traversals, symlinks, special files, excessive extracted sizes, or abnormal file counts.

- Download into uniquely named temporary files without overwriting verified artifacts.
- Check HTTP status, redirects, size, content type, and endpoint origin.
- Enforce limits on download size, extracted size, file count, and processing time.
- Compute the digest before extracting; verify signatures/provenance if available.
- Inspect file listings and reject absolute paths, `..`, dangerous symlinks, or files escaping the target directory.
- Extract inside an isolated directory with restricted permissions and hooks disabled.
- Never use externally supplied filenames as destination paths without sanitization.
- After verification, move the artifact to a read-only location or internal digest-addressed store.

Never run installers or scripts simply because they appear inside a freshly downloaded archive. Successful extraction does not prove content is trustworthy.

## 10. Verifying Caches and Mirrors

Caches and mirrors accelerate downloads but can return stale or poisoned content. Treat data restored from a cache as an untrusted input requiring verification, just like data fetched from a registry.

- Cache keys must include artifact identifier, version/digest, platform, and influencing inputs.
- Never share cache keys that allow untrusted jobs to write entries read by trusted release jobs.
- Restrict writers, readers, namespaces, and retention lifetimes.
- Verify the digest after cache restore; never trust solely on cache key match.
- Support cache eviction or invalidation when registries/vendors yank versions.
- Mirrors must record upstream origin, received digest, sync timestamp, and sync identity.
- When an upstream incident occurs, halt syncing affected versions and flag related artifacts.

Never let a cache substitute for provenance. A cache hit only proves data was found under a key—not who built it or whether it was approved.

## 11. Restricting Permissions During Transfers

Jobs downloading or copying artifacts do not need registry-wide admin rights or production deploy access. Separate permissions by task:

- Artifact-receiving jobs need read access only to required source repositories.
- Copy jobs need read access on source and write access only to designated target repositories.
- Verification jobs need read access to signatures/provenance and scanner invocation rights, without publish or deploy rights.
- Promotion jobs may update channels/tags per policy without modifying artifact bytes.
- Deploy jobs fetch approved digests and update only their assigned environments.
- Delete, overwrite, metadata edit, and retention management rights are isolated separately.

Prefer workload identity/OIDC and short-lived credentials. Never forward registry or deploy tokens across multiple jobs unnecessarily. Supply secrets only to the step calling the registry; never log tokens in URLs, command lines, logs, or artifacts. Audit logs must record identity, repository, digest, action, and outcome.

## 12. Pre-Promotion and Pre-Deployment Verification

Before advancing an artifact to the next stage, policy gates must verify:

1. Current digest matches the built digest or an approved transformation digest.
2. Artifact has valid provenance/attestation whose subject matches the digest.
3. Builder, repository, commit, workflow, and materials belong to authorized sources.
4. Signatures and trust roots are valid; signing keys or identities have not been revoked.
5. Security scans meet thresholds; exceptions have owners, justifications, and expirations.
6. Artifact is not on revocation/quarantine lists and has no unresolved compromise alerts.
7. Target environment, approvers, and deployer identity comply with policy.
8. Deployment manifests reference immutable digests rather than tags alone.

If a mandatory condition fails, halt promotion/deployment and record the reason. Never auto-retry by skipping verification, switching to another tag, or disabling security gates. If a transient registry error occurs, retrying the pull for the exact same digest is acceptable; every retry must still re-verify content.

## 13. Handling Digest or Signature Mismatches

Digest mismatches, invalid signatures, or provenance mismatches are signals requiring investigation. Never treat them as routine network errors and move on.

1. Halt the job and quarantine the received artifact; do not extract or execute it.
2. Record source/destination registries, repositories, tags, expected digest, and actual digest.
3. Preserve logs, HTTP/registry metadata, timestamps, job identity, and copy/download tool details.
4. Check whether tags moved, manifests were converted, mirrors synced incorrectly, or caches were poisoned.
5. Independently verify signatures, trust roots, subjects, and provenance.
6. Revoke credentials or temporarily suspend write access if registry/account compromise is suspected.
7. Locate other artifacts pulled from the same source and environments that received related digests.
8. Resume only after identifying the root cause, obtaining a trusted artifact, and re-running all policy gates.

If compromise is suspected, trigger supply-chain incident response procedures. Never delete original artifacts or logs before preserving evidence. If a digest changed due to a valid format conversion, document the transformation and re-verify the target digest.

## 14. Example Multi-Stage Artifact Verification Flow

```mermaid
flowchart TD
    A[Build publishes artifact by digest] --> B[Verify build provenance and signature]
    B --> C[Copy to staging registry by digest]
    C --> D[Recalculate / query destination digest]
    D --> E{Digest and evidence valid?}
    E -->|No| Q[Quarantine and investigate]
    E -->|Yes| F[Run scan and policy gates]
    F --> G{Gate passed?}
    G -->|No| Q
    G -->|Yes| H[Approve promotion]
    H --> I[Promote same digest to production registry]
    I --> J[Verify destination again]
    J --> K[Deploy by digest]
    K --> L[Record runtime digest and deployment event]
```

In practice, every step must use digest identifiers and log results. If a target registry alters manifests, generate transformation evidence linking source and target digests, then apply verification policies to the new content.

## 15. Download and Promotion Content Verification Checklist

- [ ] Artifacts are requested by approved immutable digest.
- [ ] Registry sources, repositories, namespaces, and endpoints are authenticated.
- [ ] TLS is properly configured; redirects and target endpoints are controlled.
- [ ] Digests/checksums are computed or queried upon receipt and compared against trusted records.
- [ ] Signatures and provenance are verified; subjects point to exact digests.
- [ ] Quarantine is used for new artifacts or untrusted sources.
- [ ] Archives are checked for paths, sizes, symlinks, and contents before extraction.
- [ ] Registry copies record source/target digests and any manifest transformations.
- [ ] Signatures, attestations, SBOMs, and referrers are preserved or re-linked to exact digests.
- [ ] Caches/mirrors enforce scope, writer controls, TTLs, and post-restore digest verification.
- [ ] Download/copy/scan/promote/deploy jobs hold separated permissions and short-lived credentials.
- [ ] Policy gates block artifacts with invalid digests, signatures, provenance, or scans.
- [ ] Deployments reference verified digests and record actual running digests.
- [ ] Procedures exist for quarantine, evidence preservation, and investigation on verification failure.

## 16. Records to Retain for Every Handoff

For every download, copy, promotion, or deployment, store:

1. **Artifact identity:** name, type, version/tag, expected digest, and actual digest.
2. **Source and destination:** source registry/repository, target registry/repository, endpoint, region, and timestamp.
3. **Evidence:** checksums, signatures, provenance/attestations, SBOM, and verification results.
4. **Transformations:** copy tool, media type/compression options, before/after digests, and reason for changes.
5. **Identity/permissions:** workload identity, run/job ID, credential reference, read/write rights, and approver.
6. **Security gates:** scans, policies, quarantine status, exceptions, and promotion decisions.
7. **Deployment:** environment, deployed digest, deployer, approver, rollout/rollback, and runtime digest.
8. **Incidents:** detected discrepancies, preserved evidence, impact scope, revoked credentials, and remediation outcomes.

Re-review whenever adding registries/mirrors, changing copy tools, changing package/image formats, adjusting caches, or updating signing policies. Artifacts should advance only after received content is independently verified and connected to approved build evidence; each handoff boundary must leave a clear audit trail.
