# Integrity Is Different from Software Content Security

In a CI/CD pipeline, digests, digital signatures, and provenance help prove whether an artifact is the exact data created, stored, or approved at an earlier step. These are critical controls to prevent artifact substitution, origin spoofing, and release-chain tampering. However, an artifact with a valid signature that has not been modified can still contain vulnerabilities, malware, insecure configurations, or unintended behavior.

Integrity answers whether the content has changed compared to a trusted reference value. Security evaluates whether that content and behavior pose risks or violate policy. Provenance provides evidence about how the artifact was created, from which source revision, workflow, and builder. The three concepts complement one another, but cannot replace one another.

For `DEVSECOPS_PIPELINE_SECURITY`, digest, signature, and provenance verification must be combined with source code, dependency, secret, and configuration checks, testing, vulnerability analysis, and security gates. Release an artifact only when both origin/integrity evidence and policy-based security checks pass.

## 1. Distinguishing Three Questions: Modified, Created by Whom, and Secure

When receiving an artifact, a pipeline needs to answer at least three independent questions:

1. **Integrity:** do the current bytes match a previously determined digest or content?
2. **Authenticity and provenance:** who or which workload created/signed the artifact, from which source revision and build process?
3. **Security:** do the artifact's code, dependencies, configuration, and behavior meet security requirements and release policies?

For example, a container image has a digest matching the digest in a release manifest. That shows the downloaded image matches the content referenced by the manifest, if the manifest came from a trusted source. If the manifest is signed by a verified release signer, we gain additional evidence about the approving or publishing party. If provenance shows the image was built from a specific commit and workflow, we can trace the creation process. Yet the image can still contain an exploitable library or malware already present in source. Verification steps do not automatically detect or remove those issues.

| Concept | What Is Proven | What Is Not Proven by Itself |
|---|---|---|
| Digest/hash | Content matches the reference digest | That the digest comes from a trusted source or that the content is secure |
| Digital signature | Content or metadata was signed by the corresponding key/identity and unmodified since signing, per the verification mechanism | That the signer was not compromised, the signing process was sound, or content has no vulnerabilities |
| Provenance/attestation | Claims about origin, builder, and build process have matching valid signatures/authenticity | That the build process was uncompromised or the source is secure |
| Security scan/test | Specific checks ran with results within tool scope | That no undetected bugs or other malicious behaviors exist |
| Policy gate | Artifact met the evaluated ruleset and data at check time | That the artifact will remain secure in all environments and at all later times |

Do not use the word "verified" without stating what was verified. A "signature verified" status differs from "security approved". Pipeline reports and UIs should keep results separate so reviewers are not misled.

## 2. Integrity Only Has Meaning When the Reference Value Is Trusted

A hash function like SHA-256 produces a digest from content. If even a single byte changes, the output digest typically changes dramatically. Digests are useful for detecting transmission errors, file substitution, or content mismatch against a published version.

However, a digest carries no origin information. If an attacker can replace both the artifact and the file holding the digest, they can generate a new matching pair. Therefore, the pipeline must fetch digests from a trusted channel: signed metadata, an immutable registry, a verified release manifest, or an attestation bound to a trusted producer.

Example digest check:

```sh
# Illustrative example: the manifest file must come from an authenticated source.
sha256sum --check release-artifact.sha256
```

The command above only checks that the current file matches the digest recorded in the checksum file. If both the artifact and `release-artifact.sha256` are downloaded from a modifiable source, a passing result does not prove authenticity. Verify the manifest's signature or trusted origin first, then use the digest in the manifest to check the artifact.

For container images, reference by digest rather than mutable tags when approving and deploying. Tags like `latest` or `stable` can be repointed to different content; a pinned digest lets consumers identify exact content. Even so, a pinned digest still does not prove an image is secure.

## 3. What Digital Signatures Prove

A digital signature links signed content to a signing key or identity. During verification, the consumer checks the signature against a configured public key or trust root and confirms the current content matches the signed content. This helps detect post-signing modification and identify the signing identity under the established trust model.

A signature is only valuable when the consumer trusts the right key/identity and understands exactly what object was signed. A valid signature could still come from:

- A valid key that was stolen.
- A valid signing account whose workflow was modified.
- A trusted builder that ingested malicious source.
- An automated release process that signs every artifact without checking content.
- An authorized signer who mistakenly approved an artifact.

Therefore, signature verification must check signer identity, issuer or trust root, certificate validity/policy if applicable, the signed object, and release context—not just "has signature" or "mathematically valid signature".

An artifact signature also differs from a provenance signature. An artifact signature authenticates artifact content; a provenance signature authenticates the attestation describing how the artifact was built. Verifying both may be required to bind content to a trusted creation process.

## 4. Provenance Describes the Creation Process, Not a Quality Certification

Provenance is structured metadata about the origin and creation process of an artifact. Depending on the format, it can describe source repository, commit, builder identity, build invocation, parameters, dependencies, timestamps, and subject digest. An attestation is packaged—and typically signed—evidence enabling consumers to verify those claims.

Provenance helps answer:

- Which repository and revision produced the artifact?
- Which workflow/build definition and builder executed?
- What were the key input parameters or dependencies?
- What is the output artifact's digest?
- Which identity issued the attestation?
- To what extent were build isolation or process requirements met?

Provenance does not by itself prove that source has no vulnerabilities, dependencies are benign, or the builder was uncompromised. If a builder is controlled by an attacker, it can generate a signed provenance statement that makes false claims or reflects an untrustworthy process. If the source revision contains malware, accurate provenance merely traces the malware back to that source.

Formats like in-toto Statement and SLSA provenance provide structure for expressing subjects, predicates, and build details. When adopting them, check schema/version, signer identity, builder identity, source reference, and required policy. Do not accept an attestation merely because it is syntactically valid.

## 5. Example: Intact Artifact That Is Still Insecure

Suppose a release workflow builds a container image from a merged commit. The image is signed with a valid release key and has provenance pointing to the right repository, commit, and workflow. Later, a scanner detects a critical vulnerability in a runtime dependency inside the image.

In this scenario:

- The digest may be completely accurate.
- The signature may be valid.
- Provenance may accurately reflect the build process.
- The content still fails security policy and must not be deployed.

There is no contradiction between these outcomes. Integrity/provenance controls proved the artifact is indeed the one produced by the declared process; the scanner found that the content fails safety standards. The release gate must deny it or require policy-governed exception handling.

Another example: an upstream dependency is hijacked and publishes a malicious version. The package is downloaded legitimately from the registry, its checksum matches the lockfile, and build provenance shows the workflow used that version. The entire chain may be intact, yet the input dependency is malicious. Provenance verification helps identify the affected source and version, while dependency controls, review, and malicious-behavior detection address content risk.

## 6. Example: Artifact Safe at Build Time but Replaced Afterward

A build may pass unit tests, SCA, secret scans, and policy gates. The artifact is signed and stored in a registry. If registry write permissions are overly broad or tags can be overwritten, another actor can replace the artifact after checks. The replacement content may not have the same digest or provenance.

In this case, the original content may have been safe under the executed checks, but the distribution chain lost integrity. Consumers need to:

- Verify the digest from trusted release metadata.
- Verify the signature of the exact artifact.
- Verify provenance and producer identity.
- Use immutable digests when deploying, not tags alone.
- Control registry write/delete/overwrite permissions and audit changes.

This is why integrity and security must be combined. Security scans do not prevent post-scan artifact replacement; signatures do not make the original code safer. Each layer addresses a distinct risk class.

## 7. Trusted Origin Does Not Mean Unconditionally Trusted Content

An official repository, internal registry, or well-governed builder can be more trustworthy than an arbitrary source. However, a "trusted source" is always scoped and conditional. An official repository can receive unreviewed pull requests; a maintainer account can be compromised; an internal registry can be overwritten by mistake; a builder can have vulnerabilities.

When assessing a source, consider:

- Repository/project identity and permissions to modify source.
- Branch protection, review requirements, and workflow controls.
- Identity of the person or workload creating releases.
- Registry write permissions and immutable tag/digest capabilities.
- Protection of builders, runners, and signing services.
- Review mechanisms for dependencies, update bots, and package sources.
- Audit logs and change traceability.

A trusted origin raises evidence confidence, but does not eliminate the need for content analysis. Code from an official repository still requires review, testing, scanning, and policy gates like any other code.

## 8. Separating Origin Checks from Content Checks

A well-designed pipeline separates check groups and links results to the same artifact digest:

| Check Group | Examples | Question Answered |
|---|---|---|
| Source integrity | Commit SHA, protected ref, signed commit/tag when required by policy | Does the source revision match the approved revision? |
| Build provenance | Builder identity, workflow revision, source URI, invocation | From which source and process was the artifact created? |
| Artifact integrity | Digest, signature, registry immutability | Does the downloaded artifact match the published content? |
| Code security | SAST, review, tests, secret scan | Does source have known security issues within tool scope? |
| Dependency security | SCA, advisory matching, SBOM | Which components are used and what risks were detected? |
| Artifact security | Container/package scan, malware scan, configuration checks | Does packaged content comply with policy? |
| Runtime/deployment security | Admission policy, runtime configuration, environment control | Is the artifact deployed into a policy-compliant environment? |

Do not collapse groups into a single checkmark if the system cannot retain detailed evidence. A release decision can be aggregated, but reports must preserve the status, timestamp, tool, policy version, and rationale for each group.

## 9. Pipeline Model: Verify Evidence Then Evaluate Content

A reference release flow:

```mermaid
flowchart TD
    A[Commit and workflow revision] --> B[Review, branch policy, and source checks]
    B --> C[Build in isolated runner/builder]
    C --> D[Generate artifact, digest, SBOM, and provenance]
    D --> E[Sign artifact and attestation]
    E --> F[Consumer verifies signer, digest, and provenance]
    F --> G[Scan content and evaluate security policy]
    G --> H{All mandatory gates pass?}
    H -- No --> I[Block, investigate, or process exception]
    H -- Yes --> J[Approve release and promotion]
    J --> K[Deploy exact verified digest]
    K --> L[Post-deployment audit and monitoring]
```

Specific ordering can vary by platform. Some scans run before signing; some attestations are produced after scanning. What matters is that every result binds to the exact subject digest and consumers inspect evidence before using the artifact. If an artifact is rebuilt or altered, evidence bound to the old digest does not automatically apply to the new digest.

## 10. Verifying Signatures for the Right Identity and Purpose

A signature is only trustworthy when the verifier knows which signer is permitted to sign which artifact type. A valid public key belonging to an individual developer is not necessarily authorized to sign production releases. A workload identity permitted to sign staging artifacts is not automatically authorized to sign production artifacts.

Verification policies should constrain:

- Accepted trust roots, certificate authorities, or key identities.
- Signer issuer and subject/workload identity.
- Repository, workflow, ref, or environment when claims are available and trusted.
- Artifact type and target registry/repository.
- Signing timestamp and revocation/rotation status per the mechanism in use.
- Digest of the exact artifact to verify.
- Signature purpose: artifact, provenance, release manifest, or approval record.

Do not accept any signature from any key solely because it is mathematically valid. Do not reuse the same key with authority to sign all artifact types when separation by environment or function is possible. Protect private keys in a KMS/HSM or signing service, and control which workload identities are permitted to request signing.

## 11. Policy-Based Provenance Verification, Not Just Signature Checks

An attestation with a valid signature still requires claim inspection. Consumers should verify subject digest, source repository, source revision, builder identity, build type, and mandatory policy conditions. If an attestation points to an unapproved commit or an unallowlisted builder, reject it even if the signature is valid.

A provenance policy may require:

- Subject digest equals the digest of the artifact being pulled.
- Source URI belongs to an approved repository/project.
- Commit/ref belongs to a protected branch or tag.
- Builder identity belongs to a governed pool or service.
- Workflow definition/revision is on the allowlist.
- Build parameters do not include options that weaken controls.
- Build took place in an environment meeting required isolation levels.
- Attestation is signed by an appropriate identity and untampered.

Not every system emits all of these claims. If critical claims are missing, define compensating mechanisms or mark evidence as incomplete; do not infer them from artifact names or tags.

## 12. Multi-Layered Content Security Checks

After verifying digest, signature, and provenance, the pipeline still needs to inspect content. Checks should cover source, dependencies, artifacts, and runtime configuration.

Common layers:

- Code review and branch protection for source/workflow changes.
- SAST and secure coding checks.
- Unit/integration tests and appropriate security tests.
- Secret scanning across source, history, build context, and artifacts.
- SCA for direct/transitive dependencies, licenses, and advisories.
- Container/package scanning across filesystems, layers, metadata, and binaries.
- Malware or suspicious behavior scanning commensurate with risk.
- Configuration checks for IaC, Kubernetes manifests, and deployment policies.
- SBOM, license obligations, and provenance consistency.
- Runtime policies and post-deployment monitoring.

No scanner provides an absolute guarantee that software is safe. Every tool has scope, false positives, and false negatives. Policy must specify mandatory check levels, handling of unknown results, time-bound exceptions, and accountable owners.

## 13. Why Signing a Malicious Artifact Can Still Be Cryptographically Valid

Digital signatures do not understand code intent or quality. If a signing service receives a signing request from an authenticated workflow and signs the exact bytes, the signature can be valid even when the bytes contain malware. Signing is an act of certifying content under an identity; it is not scanning, reviewing, or assuring safety.

Several scenarios:

- An authorized maintainer merges vulnerable code.
- An upstream dependency releases a malicious package while lockfile and digest still match.
- A release workflow is modified to build from unreviewed source.
- A signing credential is abused by a job with overly broad signing privileges.
- A scanner misses malicious behavior or dangerous configuration.

Therefore, signing policy should be invoked after necessary gates and accept requests only from jobs with valid identity, source revision, artifact digest, and approval. The signing service may require attestations or policy decisions as preconditions to sign. However, those preconditions must themselves be verified and protected—not trusted solely from a self-declared `SCAN_PASSED=true` variable set by the job.

## 14. Never Detach Scan Results from the Scanned Artifact

A scan result is meaningful only for the specific content that was inspected. If a pipeline scans an image tag `release`, and the tag is updated before deployment, the scan result may no longer apply. Similarly, a report attached to a filename without a digest can be mistakenly paired with a different artifact.

To prevent mix-ups:

- Scan the artifact after creation and record the input digest.
- Bind scan results to digest, tool version, database/feed timestamp, and policy version.
- Do not use mutable tags as the sole identifier of the scanned object.
- After promotion/copy across registries, verify the digest has not changed.
- If transforming, repackaging, or rebuilding the artifact, generate a new digest and rerun required checks.
- Release/deploy jobs verify the digest before consuming scan results and approvals.

A recompressed artifact can yield a different digest even when inner files are identical; a rebuilt container image can change layers or metadata. Define whether policy evaluates at the package, file-tree, or image-digest level and record relationships between objects.

## 15. Protecting Policy Decisions and Check Evidence

If a build job can modify scan reports, alter policies, or self-record a pass status, the entire gate can be bypassed. Policies, results, and decisions must be managed where write access is restricted.

Measures:

- Store policies in a protected repository or change-controlled policy service.
- Pin policy and scanner versions; record advisory data timestamps.
- Generate reports from trusted scanners/services and store them outside workspaces modifiable by jobs.
- Bind reports to digest, run ID, source revision, and tool version.
- Allow only the release controller or policy engine to aggregate gate decisions.
- Do not accept environment variables or job-generated JSON artifacts as sole evidence.
- Audit policy edits, finding suppressions, and exception approvals.

Exceptions must specify the finding, artifact/digest, environment, justification, mitigations, approver, and expiration. An exception for one digest should not automatically carry over to a new artifact solely because it shares a tag or version.

## 16. Example Release Decision When Signature Is Valid but Scan Fails

Suppose the release controller receives image digest `sha256:...`, a signature from an approved signer, and provenance pointing to a protected commit. SCA detects a runtime dependency with an advisory exceeding policy thresholds.

The right decision is to block the artifact from release/deployment, even though signature and provenance checks passed. The development team must upgrade or apply policy-accepted mitigations, build a new artifact, and rerun gates. If the organization permits exceptions, the exception must be scoped, time-bound, and approved by an authorized party.

Pseudocode:

```text
integrity = verify_digest(artifact, trusted_release_manifest)
signature = verify_artifact_signature(artifact, approved_signer_policy)
provenance = verify_provenance(artifact.digest, approved_builder_policy)
security = evaluate_content_scans(artifact.digest, current_security_policy)
approval = verify_release_approval(artifact.digest, target_environment)

if not integrity or not signature or not provenance:
    decision = REJECT
elif security == FAIL or security == UNKNOWN:
    decision = HOLD_FOR_REMEDIATION_OR_VALID_EXCEPTION
elif not approval:
    decision = HOLD_FOR_APPROVAL
else:
    decision = ELIGIBLE_FOR_DEPLOYMENT
```

This is illustrative logic. Actual policies must define handling for unavailable scanners, findings with exceptions, new advisories, and artifacts promoted across environments. Critically, a valid signature must never override a security gate.

## 17. Example: Unchanged Artifact Whose Signer Is No Longer Trusted

Suppose an artifact has an unchanged digest and its signature still verifies against a stored public key. Later, the organization discovers the corresponding private key was compromised. The mathematical signature check may still succeed, yet the trust decision has changed: it cannot be assumed the signature was produced by the legitimate owner.

In this situation:

- Revoke or disable the key/certificate/identity using supported mechanisms.
- Update trust policy to reject affected signers.
- Determine the window during which the key may have been exposed.
- Assess artifacts signed during that window and their related provenance.
- Re-sign verified artifacts with a new signer if required by policy.
- Verify that verifiers, registries, and deployment controllers have received the updated policy.

This example shows that integrity and authenticity depend on both data and trust state. Unchanged content does not mean a signature remains trustworthy after a key incident.

## 18. Evaluating Security by Time and Environment

Security is not a permanent property attached to a digest. An artifact with no known advisories at build time may be affected by vulnerabilities disclosed later. A configuration safe in staging may be unsafe when deployed with production privileges or data.

The pipeline should consider:

- Scan timestamp and advisory feed update timestamp.
- Signing timestamp and signer trust status.
- Policy versions applied at build, release, and deploy.
- Target environment, network exposure, secrets, and runtime permissions.
- External configuration changes after deployment.
- Support status of dependencies and base images.

For critical releases, advisories and policies may need re-evaluation immediately before deploy. If an approved artifact faces significant security data changes, the release controller must be able to hold deployment for reassessment. Reassessment should reference the same digest without requiring a rebuild if content is unchanged and policy allows reusing existing evidence.

## 19. Result Interpretation Matrix

The matrix below helps prevent confusion when one check layer passes while another fails:

| Integrity/signature/provenance | Security checks | Interpretation | Recommended Decision |
|---|---|---|---|
| Pass | Pass | Artifact matches origin and meets defined gates | May proceed if approval/deployment policies also pass |
| Pass | Fail | Artifact is intact and traceable, but has content issues | Block or hold to remediate finding/exception |
| Fail | Pass | Scans may have run on some content, but the artifact to be used cannot be verified | Reject; re-fetch or rebuild, then verify and scan exact digest |
| Missing evidence | Pass | Scanner found no issues, but origin/digest lacks sufficient trust | Reject or require generation of valid provenance evidence |
| Pass | Missing/unknown | Origin and integrity pass, but security data is insufficient | Hold per policy; never convert unknown to pass |
| Valid signature but signer revoked | Any | Signature is mathematically valid, but trust policy no longer accepts signer | Reject or re-evaluate under incident procedures |

"Pass" always means meeting specific configured conditions, not proving absolute security. Reports must record which checks ran and which lack results.

## 20. Propagating Evidence Across Promotion and Deployment Steps

An artifact may be promoted from a build registry to a release registry, then deployed to staging and production. Each copy or promotion must preserve linkage to the original digest. If a registry converts formats or tooling repackages an image, record the new digest and its relationship to the prior artifact.

A release manifest or deployment record should include:

- Artifact name, immutable digest, and package/image type.
- Source repository, commit, and workflow/run ID.
- Signer identity, signature reference, and verification result.
- Provenance reference, builder identity, and policy result.
- SBOM and scan report references bound to the digest.
- License decision, vulnerability decision, and active exceptions.
- Approval ID, target environment, and deployment timestamp.
- Actual digest pulled or deployed by the runtime.

The deployment controller should check digest and policy at the point of use, not merely trust status from an earlier job. This prevents tag swaps or artifact tampering after the release gate completes.

## 21. Handling Intact but Insecure Artifacts

If an artifact is signed and has valid provenance, yet a vulnerability, secret, or malware is discovered, the signature must not be treated as a reason to proceed with deployment. Place the artifact in quarantine or revoked status per registry capabilities, assess environments where it was used, and execute remediation.

Reference procedure:

1. Identify digest, source revision, workflow, signer, and builder.
2. Classify the finding: vulnerability, secret, malware, license, configuration, or behavior.
3. Identify where the artifact has been downloaded, promoted, or deployed.
4. Hold or revoke the artifact based on severity; block new deployments if needed.
5. If a secret was exposed, revoke the credential before cleaning up copies.
6. If a dependency is vulnerable, upgrade/replace it and build a new artifact.
7. If a signer or builder was compromised, revoke trust and reassess artifacts within the affected time window.
8. Rebuild/rescan/re-sign the remediated artifact; generate new digest and provenance.
9. Update deployments, audit records, and alerts for affected consumers.

If a vulnerability is discovered without an available patch, apply a time-bound exception process with approved mitigations. Do not delete findings or regenerate signatures to make release status appear passing.

## 22. Integrity and Security Evaluation Checklist

Before approving an artifact for release or deployment, confirm:

- [ ] Digest is obtained from an authenticated manifest or metadata, not solely from the same source as the artifact download.
- [ ] Artifact is referenced by immutable digest across promotion/deploy steps.
- [ ] Signature is verified against approved signer identity, issuer/trust root, and signing purpose.
- [ ] Signer revocation/rotation status is checked via the mechanism used by the organization.
- [ ] Provenance subject digest matches the artifact; source, commit, workflow, and builder satisfy policy.
- [ ] Attestation has a valid signature and claims are not accepted merely for syntactic validity.
- [ ] Results from SAST, tests, secret scan, SCA, artifact/container scan, and configuration checks bind to the exact digest/revision.
- [ ] Scanner/feed/policy versions and evaluation timestamps are stored.
- [ ] Failed, unknown, and excepted findings are handled distinctly; never converted to pass by default.
- [ ] SBOM and license obligations are linked to the specific artifact.
- [ ] Security gates cannot be modified or self-reported as pass by untrusted jobs.
- [ ] Release approval is bound to the exact digest and target environment.
- [ ] Deployment controller re-verifies digest and policy at the time of use.
- [ ] Audit records preserve links from source to build, signature, scan, approval, and deployment.

## 23. Guiding Principles

Integrity proves an artifact matches reference content; signatures bind content to a signer; provenance describes origin and creation process. None of those controls by itself proves software is secure. A malicious artifact can still be reproducibly built, signed with the right key, and carry valid provenance if the underlying source, dependency, or trusted process was initially compromised.

Verify digests, signer identities, and provenance against policy, then evaluate content via review, tests, SAST, SCA, secret scans, artifact scans, and configuration checks. Bind every result to the same artifact digest, keep integrity/provenance status separate from security status, and require approval before promotion or deploy. When one layer fails, the remaining layers must not be used to mask that failure. This approach enables pipelines to prove where an artifact came from, whether it was altered, and which safety checks it passed prior to release.
