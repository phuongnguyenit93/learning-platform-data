# Binding Signatures and Evidence to the Package Digest

A pipeline can produce many outputs: packages, archives, container images, SBOMs, provenance, scan results, and approval records. For consumers to know which exact content those pieces of evidence apply to, they must be linked to an immutable identifier of the artifact. Cryptographic digests such as SHA-256 provide content-based identification; signatures authenticate the relationship between content or statements and a signing identity; attestations record claims about how an artifact was created, checked, or approved.

Crucially, signatures and evidence must reference the exact digest of the published package. Signing only a mutable tag, a generic filename, or a release label risks consumers verifying the wrong content. If an SBOM or provenance fails to specify the subject digest, users cannot be sure the report describes the exact deployed artifact. If an artifact is repackaged, recompressed, format-converted, or rebuilt, its digest can change and older evidence does not automatically apply to the new build.

In `DEVSECOPS_PIPELINE_SECURITY`, treat the digest as the anchor connecting build, signing, scanning, provenance, approval, promotion, and deployment. Every piece of evidence must explicitly specify subject, digest algorithm, digest value, artifact type, and issuing source; verifiers must validate signatures, signer identities, statement contents, and policy before allowing artifact use.

## 1. Digest as a Content-Based Identifier

A digest is the output of a cryptographic hash function applied to a byte stream. With SHA-256, the result is typically represented as 64 hex characters; the standard notation in artifact systems is `sha256:<hex-value>`. If the content changes, the new digest is practically guaranteed to differ from the old one. Digests identify specific content precisely without relying on names or storage locations.

For example, two files sharing the name `service.tar.gz` can contain different bytes. Filename alone cannot distinguish them; their digests differ if their bytes differ. Conversely, if a file is copied intact to another registry or object store, the content digest remains identical even though the URL and storage name change.

```sh
sha256sum service.tar.gz
```

The output might be recorded as:

```text
sha256:8f...c2  service.tar.gz
```

The truncated string `8f...c2` here is purely illustrative, not a usable digest. In operations, always retain the full digest value and algorithm. Never truncate digests in manifests, policies, or audit logs used for verification.

A digest contains no creator identity, build timestamp, source commit, or safety assessment. It only identifies the hashed bytes. To prove origin and process, signatures and structured metadata must be bound to that digest.

## 2. Selecting the Right Object to Hash

A release may span multiple content layers. For package files, the digest can be computed over the published file itself. For container images, registries typically identify a manifest or image index by digest; each platform manifest and layer also has its own digest. For a release bundle, the archive's digest differs from individual inner file digests. Clearly define which object is signed and referenced.

| Artifact Type | Typical Digest Target | Details to Specify |
|---|---|---|
| `.tar.gz`, `.zip`, package files | Bytes of the published file | Algorithm, package name/type, size, and file digest |
| Single-platform OCI container image | OCI image manifest | Registry/repository and manifest digest |
| Multi-platform OCI image | OCI image index/manifest list | Index digest and mapping to each platform manifest |
| SBOM | Bytes of SBOM document or subject described by SBOM | Distinguish SBOM document digest from subject artifact digest |
| Provenance/attestation | Signed payload/statement; subject digest references artifact | Artifact digest and evidence digest/bundle if stored separately |
| Multi-file release bundle | Combined archive or manifest listing per-file digests | Packaging rules, relative paths, and per-component digests |

Avoid using a generic `artifact_digest` field if systems might confuse digests of an archive, image index, platform manifest, or SBOM. Use fields with explicit semantics such as `subject.digest`, `package_file_digest`, `oci_index_digest`, or `sbom_document_digest` per your system's schema.

## 3. Never Use Mutable Tags as Evidence Identifiers

Tags such as `latest`, `stable`, `release-2026.12`, or `production` are reference labels that can be updated to point to different content. Tags are convenient for humans and orchestration, yet are not immutable artifact identifiers. If a pipeline signs a tag and the tag is later overwritten, consumers can download new content while evidence still describes old content.

Rules to enforce:

- Build and publish the artifact first, then retrieve its digest from the registry or compute it per defined format.
- Sign and issue attestations for the specific digest, not solely the tag.
- Keep tags as convenience metadata, while using `repository@sha256:...` or equivalent digests for verification and deployment.
- When promoting to another registry, verify the digest remains unchanged; if format or content changes, generate a new digest and new evidence.
- Enable policies restricting release tag overwrites and audit push/delete operations.
- Never let deployment steps re-resolve a mutable tag after gates approved a digest.

OCI reference example:

```text
registry.example.internal/team/service-api@sha256:<full-digest>
```

Tags can still be kept in release metadata for display. Security decisions must rely on verified digests.

## 4. Distinguishing Artifact Signatures from Evidence Signatures

An artifact signature directly binds artifact contents to a signer. An attestation signature binds a structured statement to a signer; that statement typically declares the artifact's subject digest alongside predicates like provenance, SBOM, vulnerability scan, or approval.

Different signatures serve distinct purposes:

- **Artifact signature:** certifies the bytes of a package or OCI object were signed.
- **Provenance attestation:** certifies claims regarding the artifact's source, builder, and build process.
- **SBOM attestation:** certifies that an SBOM document was issued as evidence describing a specific artifact.
- **Scan attestation:** records tool, data, policy, and scan outcomes for a subject digest.
- **Approval attestation:** records an approval decision bound to a specific artifact and environment.

Signing only an SBOM proves the SBOM was signed by that identity; verifiers must still inspect which digest the SBOM describes. Signing only the artifact does not automatically provide a dependency list, build origin, or scan results. A pipeline may require both an artifact signature and multiple attestations.

## 5. Statement Structure with Subject Digest

An attestation typically contains a subject identifying the described object and a predicate containing evidence details. Under the in-toto Statement model, the subject includes name and digest; predicate type identifies the category of recorded information. The JSON below illustrates structure conceptually, not a complete provenance statement:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.internal/team/service-api",
      "digest": {
        "sha256": "<full-artifact-digest>"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.internal/build-types/container/v1"
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.internal/builders/protected-release"
      }
    }
  }
}
```

In production implementations, predicates must conform to the schema/version of the chosen attestation type. Do not invent arbitrary fields and call the result valid SLSA provenance. Consumers must verify schema, subject digest, predicate type, and mandatory claims against policy.

The digest inside `subject` is the critical link: it states which artifact the evidence applies to. If an attestation names only `service-api:release` without a digest, the tag can point elsewhere and consumers lack an immutable link.

## 6. DSSE and Protecting Attestation Payloads

DSSE (Dead Simple Signing Envelope) is an envelope format for signing typed payloads. The envelope carries payload type, payload, and signatures. Pre-authentication encoding (PAE) ensures signatures bind both the payload type and payload bytes, preventing a payload from being misinterpreted under another content type.

In an attestation model, a statement with a subject digest is serialized into a payload, placed inside an envelope, and signed. Verifiers should:

1. Verify the envelope signature using a trusted key or identity.
2. Check that the payload type matches the expected statement type.
3. Decode the payload per the defined schema.
4. Confirm the subject digest matches the artifact in use.
5. Evaluate the predicate and claims against policy.

Never merely decode the payload and trust the JSON contents. Readable payloads do not prove signature validity. Likewise, never verify the signature while ignoring payload type, schema, or subject digest.

## 7. Binding Provenance to the Exact Artifact

Provenance must declare the artifact subject digest alongside source and build metadata. Useful provenance typically states:

- Source repository or stably identified URI.
- Input commit SHA, ref, or revision.
- Workflow/build definition and workflow revision.
- Builder identity or artifact-producing service.
- Build type, invocation ID, and timestamps per schema.
- Key dependencies or input parameters to the required granularity.
- Digest of the output artifact.

Verifiers do not merely check that provenance carries a signature. They must compare the subject digest against the current artifact; check whether source repository/ref are authorized; whether builder identity is allowlisted; whether the workflow is a protected version; and whether the build type meets expected trust levels.

If provenance is generated inside the same job controllable by source code, evaluate the independence of builder and signer. An untrusted job should never self-declare that it ran on a production builder. Builder claims must be issued or confirmed by a component capable of proving identity and execution environment.

## 8. Binding SBOMs to the Package Digest

An SBOM lists software components and dependency relationships within an artifact or product. To use an SBOM for vulnerability management, licensing, and incident response, you must know exactly which artifact it describes.

An SBOM can have its own document digest while simultaneously referencing the subject artifact's digest. These two digests are distinct:

- `sbom_document_digest`: digest of the SBOM file itself.
- `subject_digest`: digest of the package/image the SBOM describes.

If the SBOM is updated, the document digest changes even though the artifact is unchanged. If the artifact is rebuilt, the subject digest changes and the SBOM must be regenerated or re-verified for the new build. Never use an SBOM from a mutable tag without knowing which digest the tag pointed to when created.

Metadata example:

```yaml
artifact:
  name: service-api
  digest: sha256:<full-artifact-digest>
sbom:
  format: cyclonedx-json
  document_digest: sha256:<full-sbom-digest>
  subject_digest: sha256:<full-artifact-digest>
  generated_by: ci-sbom-job
```

This is an illustrative internal structure, not a CycloneDX schema. When producing CycloneDX or SPDX, use the standard fields and relationships of that format; documents can be wrapped inside attestations carrying subject digests.

An SBOM signature proves the document was not modified after signing per trust policy. It does not prove the SBOM is complete, accurate, or detected every component. Inspect the SBOM generator, scan scope, metadata sources, and generation timestamp.

## 9. Binding Scan Results to Digest and Evaluation Context

Results from SAST, SCA, secret scans, malware scans, or container scans must bind to the exact source revision and artifact digest. If a report lists only a package name or tag, consumers could mistakenly apply results to a different release.

A scan attestation or report metadata should record:

- Subject artifact digest and artifact type.
- Associated source commit/build run.
- Scanner name/version and critical configuration.
- Database/advisory feed timestamp or revision.
- Policy version and enforced thresholds.
- Scan scope, inspected components, and known limitations.
- Findings, severities, remediation statuses, and exception references.
- Scan start/finish timestamps.

If the artifact is repackaged, recompressed, or altered post-scan, determine whether prior results still apply. Normally, if the subject digest changes, the old scan attestation no longer matches the new subject and requires rescanning or an appropriate mechanism proving content invariance.

Do not treat a signed report as proof that scan results satisfy policy. Verifiers must inspect finding contents, scanner status, feed freshness, policy version, and exceptions. Signatures authenticate the report issuer; the policy engine decides whether the report qualifies.

## 10. Binding Approvals to Digest and Environment

Release or deployment approvals must also bind to the artifact digest. If an approver approves a tag and the tag changes, the approval could inadvertently apply to different content. Approvals should specify subject digest, repository/project, target environment, purpose, and expiration.

An approval record may include:

- Approved artifact digest.
- Source revision and release/run ID.
- Environment or deployment target.
- Approver identity and approval authority.
- Timestamp, rationale, and ticket/change reference.
- Reviewed policy/gate results.
- Expiration or invalidation conditions.

If the artifact digest changes, the old approval does not automatically apply. If the environment changes from staging to production, check whether the approval covers production or requires separate sign-off. Never allow a job to self-generate `APPROVED=true` as sole proof; approvals must come from a control plane or trusted system.

## 11. Signing Packages and File Artifacts

For file-based packages, the process typically computes digests, signs blobs or manifests containing digests, stores signatures/bundles, and verifies prior to installation or release. You can sign the file directly or sign a statement describing the subject digest. Choose a consistent convention so producers and consumers agree on the signed target.

Example using Sigstore Cosign for file blobs (syntax varies by version):

```sh
# Sign file using an independently managed key.
cosign sign-blob --key cosign.key \
  --bundle service.tar.gz.sigstore.json \
  service.tar.gz

# Verify file and bundle using a trusted public key.
cosign verify-blob --key cosign.pub \
  --bundle service.tar.gz.sigstore.json \
  service.tar.gz
```

In production environments, private keys should reside inside KMS/HSM or a signing service rather than files in a workspace. File-key examples merely illustrate the flow. When using keyless signing, verifiers must bind issuer and certificate identity to the exact workflow/repository; never verify solely that a certificate was issued by a trusted CA.

Signature bundles should be stored alongside the artifact or in a retrievable evidence store, yet placing two files side-by-side does not constitute authentication. Consumers must still verify the signature and trust policy. If the bundle file is altered, verification must fail or find no valid evidence.

## 12. Signing Container Images by Digest

For OCI images, push the image first, obtain its digest from the registry, and sign the `repository@digest` reference. Signing a mutable tag causes ambiguity if the tag moves after signing.

Illustrative Cosign example:

```sh
IMAGE_REF="registry.example.internal/team/service-api"
IMAGE_DIGEST="sha256:<full-digest-from-registry>"

cosign sign --key cosign.key "${IMAGE_REF}@${IMAGE_DIGEST}"

cosign verify --key cosign.pub \
  "${IMAGE_REF}@${IMAGE_DIGEST}"
```

This is a conceptual command template; depending on Cosign version and registry, key handling, bundles, transparency logs, and signature storage may differ. In real implementations, obtain digests from push output or authenticated registry APIs; never accept digests from variables self-declared by untrusted jobs.

After signing, consumers must verify signatures for the exact repository and digest. A valid signature from a different signer or different repository is not necessarily acceptable. Policy should bind signer identity to source repository, workflow, ref, and release environment.

## 13. Multi-Platform Image Indexes and Platform Manifest Digests

A multi-platform image can be represented by an OCI image index (or Docker manifest list) pointing to individual manifests per architecture/platform. The index digest differs from each platform manifest digest. Consumers pulling by tag may receive the index, after which the runtime selects the manifest matching the host.

When signing and generating evidence, decide at which level policy applies:

- Sign the image index digest to authenticate the published set of platform manifests.
- Verify the digest of the actual platform manifest being deployed.
- Ensure the index references the exact manifests that were built/scanned.
- If a platform manifest changes, the index digest changes; if the index remains unchanged, referenced contents cannot silently change without altering content-addressed digests.

Some tools sign the index while some workflows sign per-platform images. Verify the exact behavior of your registry, signer, and verifier. Never assume a signature on one platform manifest automatically validates the index, or vice versa, unless tools and policies establish that link.

## 14. Attaching Multiple Attestations to One Digest

A single artifact can carry multiple attestations: provenance, SBOM, scan, license decision, test results, and approval. Each attestation must reference the same subject digest as the corresponding artifact unless explicitly describing a distinct object.

Example relationships:

```mermaid
flowchart TD
    A[Artifact digest D] --> B[Artifact signature]
    A --> C[Provenance attestation]
    A --> E[SBOM attestation]
    A --> F[Scan attestation]
    A --> G[Approval record]
    B --> H[Verifier policy]
    C --> H
    E --> H
    F --> H
    G --> H
    H --> I[Release decision for digest D]
```

Not every attestation must be signed by the same identity. The builder can issue provenance; the SBOM tool can issue the SBOM attestation; the scanner or policy service can issue scan results; an approver/control plane can issue approvals. Separating signers by duty prevents a single job from self-asserting every result.

Verifiers must evaluate each attestation under its own trust policy. For instance, the provenance signer must be an authorized builder identity; the scan signer must be a managed scanner service; the approval signer must be a person or control plane authorized to approve the target environment.

## 15. Storing Signatures and Attestations Alongside OCI Artifacts

With OCI registries, signatures and attestations can be stored as linked artifacts (referrers) or via compatible tool/registry mechanisms. This enables consumers to query evidence linked to an image digest. Some legacy systems use special tags or separate storage; understand the behavior of your deployed registry and tooling.

Requirements:

- Registries must protect write/delete permissions on artifacts and evidence.
- Evidence must link accurately to the subject digest.
- Consumers should discover evidence by digest rather than mutable tags.
- Replication/mirroring must preserve or forward signatures and attestations verifiably.
- Retention policies must not purge evidence before audit windows expire.
- If a registry does not properly support referrers, use an external evidence store while maintaining digest and signature linkage.

Do not assume all registries implement OCI referrers identically. Test push, discover, pull, replication, and delete against your specific registry version. When evidence lives in a separate system, secure its access controls and availability.

## 16. Key-Based Signing and Keyless Signing

Two models are widely used for signing:

- **Key-based:** the signer uses a private key managed in KMS/HSM or a key-protection device. Verifiers trust the corresponding public key or certificate.
- **Keyless/workload identity:** the signer uses an issuer-authenticated workload identity; short-lived certificates or equivalents bind public keys to identities. Transparency logs/bundles can aid auditing signing history.

Key-based signing requires protecting key lifecycle, backups, rotation, usage permissions, and revocation. Never store private keys in Git, runner images, or artifacts. Prefer KMS/HSM so signing operations occur without private keys leaving protected boundaries.

Keyless signing removes long-lived private key distribution yet does not automatically make all workflows eligible to sign. Verifiers must check exact issuer and identity attributes, such as repository, workflow, ref, or environment per claims actually provided by the issuer. Checking only a general CA without binding subject/issuer allows unintended workloads to produce accepted signatures.

## 17. Transparency Logs and Evidence Bundles

Transparency logs record signing/attestation events in an append-only manner to support auditing and detect covert signing. In the Sigstore ecosystem, Rekor is an example of a transparency log; bundles can hold signatures, certificates, and inclusion proofs/checkpoints needed for supported verification modes.

Transparency logs increase public inspectability and traceability, yet do not replace verifying signer identity, digests, or policy. An entry recorded in a log can still describe a malicious artifact; the log proves the event was recorded under the mechanism, not that the content is safe.

When storing bundles:

- Keep bundles linked to artifact digests and release IDs.
- Protect bundles from modification or loss; verify signatures and inclusion proofs during verification.
- Determine whether verifiers need online log access or can verify offline from bundles.
- Retain issuer, certificate identity, and timestamp details per evidence specifications.
- Handle temporary unavailability of transparency logs or services per policy.

With keyless signing, define which evidence must be stored alongside artifacts for future verification even after certificates expire or issuer setups change. Never store merely a URL to a webpage that might vanish.

## 18. Signing Time, Timestamps, and Trust Lifecycle

Short-lived certificates can expire after an artifact is signed. Some systems rely on transparency logs or trusted timestamps to prove a signing event occurred at a specific time. However, how signatures are evaluated post-expiration depends on the trust model, bundles, timestamps, revocation state, and verifier policy.

Never automatically assume:

- An expired certificate invalidates all older signatures.
- Presence of a timestamp proves signing happened before key compromise.
- Presence of a transparency log entry proves the signer had production release authority.
- A mathematically valid signature implies the organization still trusts the identity.

Verifiers must follow the rules of the deployed signing system when evaluating signing times, certificate chains, revocation, and trust policies. On key exposure, the organization must determine the suspect window, update trust policies, and reassess artifacts signed during that window.

## 19. Policy-Based Verification Before Artifact Use

Consumers should execute a consistent verification chain before installing, promoting, or deploying:

1. Fetch the artifact by digest from an authenticated registry/store.
2. Compute or verify the digest of downloaded content.
3. Fetch signatures and attestations bound to the digest.
4. Verify signatures against allowed keys/issuers/identities.
5. Check that subject digests inside each statement match the artifact.
6. Verify source, builder, workflow, ref, and provenance claims.
7. Verify SBOM, scan results, policy version, and required approvals.
8. Evaluate exception states, signer revocations, and evidence freshness.
9. Use only the exact verified and approved digest.

Pseudocode:

```text
artifact = fetch(repository, requested_digest)
actual_digest = calculate_digest(artifact)
assert actual_digest == requested_digest

signature = fetch_artifact_signature(requested_digest)
verify_signature(signature, approved_signer_policy)

provenance = fetch_attestation(type="provenance", subject=requested_digest)
verify_attestation_signature(provenance, approved_builder_identity)
assert provenance.subject_digest == requested_digest
evaluate_provenance_claims(provenance, release_policy)

sbom = fetch_attestation(type="sbom", subject=requested_digest)
verify_attestation_signature(sbom, approved_sbom_issuer)
assert sbom.subject_digest == requested_digest

scan = fetch_attestation(type="scan", subject=requested_digest)
verify_attestation_signature(scan, approved_scanner_identity)
evaluate_scan_findings(scan, current_policy)

approval = fetch_approval(subject=requested_digest, environment=target)
verify_approval(approval, authorized_approver_policy)

deploy_exact_digest(requested_digest)
```

This pseudocode describes logic, not a product API. Handle missing attestations, scanner failures, stale advisory data, revoked signers, and expired exceptions per policy. Never let consumers swap digests for tags after verification.

## 20. Example: Creating Provenance Attestations with Cosign

Cosign supports signing artifacts and generating attestations for images or blobs. Syntax varies across versions, predicate types, and bundle storage; pin tool versions and test against actual registries.

General image example:

```sh
IMAGE="registry.example.internal/team/service-api@sha256:<full-digest>"

cosign attest --key cosign.key \
  --type slsaprovenance \
  --predicate provenance.json \
  "$IMAGE"

cosign verify-attestation --key cosign.pub \
  --type slsaprovenance \
  "$IMAGE"
```

This example illustrates creating an attestation for an image referenced by digest. In real systems, `provenance.json` must conform to a tool-supported predicate schema and carry an appropriate subject. Verifiers still need to inspect the verified payload, check subject digest, builder/source claims, and policy; signature verification commands do not replace claim evaluation.

Never treat a `provenance.json` file self-generated by an untrusted job as sole evidence. The builder or attestation service must issue data derived from authenticated build events and store it independently of workspaces writable by source code.

## 21. Evidence Must Follow the Artifact Across Promotion

Artifacts are frequently transferred from a build registry to a release registry or between environments. If content does not change, the content digest can stay identical; evidence must remain retrievable and continue applying to that digest. If promotion tools repackage, convert, or alter hashed metadata, a new digest can result.

During promotion:

- Record source digest and target digest.
- Compare digests using the same algorithm and the same identified object.
- Preserve references to signatures and attestations bound to the original digest.
- If a new digest arises, generate new evidence or attestations describing the transformation per policy.
- Never copy a `verified` label onto a different artifact without rerunning the verifier.
- Log actor/service, timestamp, source/target registries, and approval.

A promotion record can prove a service moved an artifact from point A to point B, yet does not replace artifact signatures and provenance. If format conversion occurs, record the link between input and output artifacts along with the conversion tool and process.

## 22. Multi-File Release Bundles

A release may include binaries, manifests, sample configs, notices, SBOMs, and docs. Signing only a binary leaves the remaining files unauthenticated. You can package everything into an archive and sign the archive digest, or create a release manifest listing every file's digest and sign the manifest.

Internal manifest example:

```json
{
  "release": "service-api-4.2.0",
  "files": [
    {
      "path": "bin/service-api",
      "digest": {"sha256": "<binary-digest>"}
    },
    {
      "path": "licenses/THIRD_PARTY_NOTICES.txt",
      "digest": {"sha256": "<notice-digest>"}
    },
    {
      "path": "sbom.spdx.json",
      "digest": {"sha256": "<sbom-digest>"}
    }
  ]
}
```

Manifests must be canonicalized or consistently serialized prior to signing; if consumers parse and re-serialize differently, byte representations can shift. A straightforward approach is to sign the exact stored manifest file and verify those exact bytes before parsing. When using standard formats with canonicalization, follow that specification.

Consumers must verify the manifest signature, check each file by digest, and reject extra or missing files per policy. Never check only three listed files while ignoring an extra script sitting inside the archive.

## 23. Protecting Metadata and Manifests from Tampering

Release metadata can contain digests, versions, source commits, workflows, signers, and approvals. If metadata sits in the same writable location as the artifact without a signature, an attacker can alter both to forge a matching pair.

Practices:

- Sign release manifests or store them in systems with enforced integrity and write controls.
- Separate artifact creation permissions, signing permissions, and promotion permissions where appropriate.
- Maintain immutable or tamper-evident audit logs for release actions.
- Prevent untrusted jobs from modifying metadata or evidence belonging to release jobs.
- Use full digests and explicitly schemaed formats.
- Verify metadata from an independent source if archives are delivered via untrusted parties.
- Protect manifest signing keys with KMS/HSM or a signing service.

When a release manifest is itself signed, verifiers must inspect signer identity and policy for that manifest category. A manifest signature does not prove artifacts are safe; it protects the published list of contents and digests.

## 24. Storage and Lifecycle of Signatures and Evidence

Evidence must remain accessible throughout the artifact's support, deployment, and audit lifetime. If artifacts are retained for 5 years while signature bundles, provenance, or SBOMs are purged after 30 days, the organization may fail to verify origin during a later incident.

Retention policies should specify:

- Retention durations for artifacts, digests, signatures, attestations, SBOMs, and scan reports.
- Storage locations and read/write/delete permissions.
- Integrity-preserving backup and replication methods.
- How to retrieve evidence when the primary registry is unavailable.
- Handling rotated or revoked keys/certificates.
- Retention duration for approvals and deployment audit records.
- Expiration-driven deletion procedures that still satisfy audit obligations.

Never store private keys alongside artifacts. Evidence may contain sensitive internal metadata such as repository names, builder paths, or dependency info; restrict access appropriately. However, never strip mandatory claims that prevent verifiers from evaluating origin and policy.

## 25. Handling Digest, Signature, or Attestation Mismatches

If a downloaded digest differs from the approved digest, halt artifact use and inspect download sources, registries, promotion, and manifests. Never update a manifest to "match" new content before identifying the root cause.

If a signature is invalid or no authorized signer is found:

- Verify the exact artifact digest and signature type.
- Check trust root, issuer, identity, certificates, and revocation state per mechanism.
- Verify bundles or transparency proofs if required.
- Confirm the signer holds authority for that artifact type and environment.
- Never bypass failures by disabling verification in release jobs.

If an attestation mismatches subject digest:

- Determine which artifact the attestation describes.
- Check whether a rebuild, repackage, or copy altered the digest.
- Regenerate attestations for the new digest from a trusted producer if content is valid.
- Never rebind an old attestation to a new digest solely by editing the subject field.

If provenance has a valid signature yet source/builder claims violate policy, reject the artifact. If scan attestations are stale or use an unaccepted policy version, rerun evaluations per release requirements. Record each failure type distinctly to avoid conflating integrity failures with content or policy failures.

## 26. Handling Compromised Signing Keys or Signer Identities

When a private key is exposed or a signing workload identity is compromised, signatures issued within the exposure window can no longer be trusted even if cryptographic checks succeed. Revoke/rotate keys or identities, update trust policies, and evaluate signed artifacts.

Key steps:

1. Identify key ID, signer identity, issuer, and suspect time window.
2. Disable or revoke affected credentials/identities.
3. Prevent the affected signer from issuing new signatures.
4. Locate signatures, attestations, and manifests issued during the relevant window.
5. Cross-check artifact digests, provenance, run IDs, and audit logs.
6. Triage artifacts to keep, quarantine, rebuild, or re-sign.
7. Update verifiers and trust stores to enforce the new policy.
8. Confirm deployment controllers have received the trust policy update.
9. Release via a new signer after verifying source, build, and content.

Never delete signature history to conceal an incident. Retain evidence needed for investigation and clearly mark the altered trust status. With keyless identities, inspect the compromised issuer, subject, and workflow; rotating short-lived certificates without fixing identity issuance permissions fails to address root causes.

## 27. Testing Verifiers and Policies

The verifier is the enforcement boundary of trust. If a verifier checks only for signature presence or skips checking subject digests, the pipeline can still accept forged evidence.

Create test cases in a safe environment to verify:

- Artifacts with accurate digests and valid signers are accepted.
- Artifacts modified by a single byte are rejected.
- Valid signatures from unauthorized signers are rejected.
- Attestations with subject digests differing from the artifact are rejected.
- Provenance naming unauthorized source repositories, commits, or builders is rejected.
- Scan attestations carrying threshold-exceeding findings are not turned into pass.
- SBOMs from older digests are not attached to new artifacts.
- Approvals for different digests or environments are rejected.
- Revoked signers or untrusted identities are rejected per policy.
- Missing evidence or unreachable mandatory sources resolve to defined unknown/fail states.

Tests must use dummy artifacts and canary identities, never production keys or credentials. Store verifier version, policy version, and test results to prove enforcement functions properly.

## 28. Checklist for Binding Signatures and Evidence to Digests

Before allowing an artifact through release gates, confirm:

- [ ] Hashed object is clearly defined: file, OCI manifest/index, package, or release bundle.
- [ ] Digest uses an approved algorithm and is stored in full without truncation.
- [ ] Digest originates from a trusted source or matches a verified manifest.
- [ ] Mutable tags are not used as sole identifiers for signing, scanning, approving, or deploying.
- [ ] Artifact signatures bind to the exact digest and an authorized signer identity.
- [ ] Provenance attestation has matching subject digest and source/builder/workflow claims compliant with policy.
- [ ] SBOM document digest is distinguished from subject artifact digest.
- [ ] Scan reports bind to digest, scanner version, feed timestamp, and policy version.
- [ ] Approval records bind to digest, environment, approver, and expiration.
- [ ] Every attestation undergoes signature, payload type, schema, and subject verification prior to claim evaluation.
- [ ] Evidence is stored/replicated with the artifact under appropriate retention and access controls.
- [ ] Promotion preserves digests or generates new evidence if content changes.
- [ ] Multi-platform images define explicit policies for index digests and platform manifest digests.
- [ ] Multi-file release manifests are signed and individual files matched by digest.
- [ ] Verifiers reject wrong digests, wrong signers, wrong subjects, and insufficient evidence.
- [ ] Runbooks exist for key compromise, mismatches, and expired/untrusted evidence.

## 29. Guiding Principles

Bind every signature and release evidence item to the full digest of the exact object being described. Artifact signatures authenticate content; provenance attestations describe origin and builders; SBOM/scan attestations describe components and evaluation outcomes; approval records certify decisions for exact digests and environments. Every piece of evidence needs an unambiguous subject, an appropriate signer, and policy-evaluated claims.

Never use mutable tags as identifiers, never confuse SBOM document digests with artifact digests, and never treat valid signatures as proof that software is safe. When artifacts change, generate new digests and re-evaluate required evidence. Consumers must verify digests, signatures, signer identities, provenance, SBOMs, scans, approvals, and trust status prior to promotion or deployment. This practice preserves an auditable chain from source and build to the exact artifact in use.
