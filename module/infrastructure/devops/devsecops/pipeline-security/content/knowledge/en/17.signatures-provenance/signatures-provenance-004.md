# Sign Only After Verifying the Right Artifact and Conditions

In module `DEVSECOPS_PIPELINE_SECURITY`, digital signatures help confirm that an artifact or attestation was created by a specific signing identity and that the signed content has not been modified. However, a valid signature does not by itself prove software is safe, built from the right source, or passed security gates. If a pipeline signs the wrong file, signs a mutable tag, signs an unverified artifact, or grants signing rights to a job running untrusted code, the signature can legitimize an unauthorized output.

Therefore, the signing decision must occur after the pipeline identifies the exact artifact by digest, verifies build provenance, inspects test results and security gates, evaluates release conditions, and confirms the executing identity is permitted to sign. The signing job should receive the exact verified artifact and hold permission to sign only that object. Subsequent publish/deploy steps must consume the exact signed digest rather than re-downloading by name or tag and assuming the content remains unchanged.

## 1. What Signatures Confirm and What They Do Not Confirm

A digital signature binds cryptographic proof to data or a digest. The verifier can validate the signature using the corresponding public key or trust root, while evaluating signing identity and certificate/attestation details against policy.

A signature can help confirm:

- The verified content matches the data signed by the signing subject.
- The signature was created by the private key corresponding to the verified public key or identity.
- Identity, issuer, timestamp, and transparency records can be checked if provided by the signing system.
- An artifact or attestation can be linked to a build run, repository, revision, or workflow if the signed data includes those details and the verifier checks them.

A signature does not prove by itself:

- Source code contains no vulnerabilities or malicious behavior.
- Dependencies and toolchains were not compromised.
- The artifact passed tests, scans, or policy gates.
- The artifact was built from a reviewed commit if provenance is not verified.
- The signing person or workload had authority to release that artifact.
- Tags, filenames, or registry paths still point to the same content.

A malicious artifact can still be validly signed if the signing job has overly broad privileges or pre-signing checks are skipped. Thus, a signature is one part of an evidence chain; the signing decision must rely on independently verified conditions.

## 2. Identifying the Exact Artifact to Be Signed

Before signing, the pipeline must identify the target object by cryptographic digest. Filenames, package names, container tags, or release labels can be renamed or repointed to different content. Digests specify the exact bytes or manifest that the signature must protect.

Minimum information to record:

- Artifact type: archive, package, binary, container image, chart, or deployment file.
- Repository and source commit SHA.
- Workflow revision, run ID, and artifact-producing job.
- Artifact digest and hash algorithm.
- Registry/bucket or storage location and namespace.
- Build's provenance/attestation reference.
- Test evidence and security gate results bound to that digest.
- Release conditions: tag/ref, environment, approval, and policy version.

For container images, sign by manifest digest, such as `registry.example.com/payments/api@sha256:...`, rather than signing only tags like `v2.4.1` or `latest`. For package files, compute the digest of the exact file to be published and sign either the file or a statement containing that digest. For multi-file bundles, use an immutable archive or canonicalized manifest and sign the digest of the identified object.

Do not fetch the expected digest from the same untrusted directory holding the artifact if an attacker could alter both the file and checksum. Expected digests must come from build records, provenance, or protected and authenticated evidence stores. If the artifact is downloaded from a registry, verify the digest after download and continue using that exact digest in the signing step.

## 3. Preconditions Required Before Granting Signing Authority

Signing is a high-impact action because downstream consumers may treat signatures as trust signals. Prior to signing, the pipeline needs to evaluate a predefined, auditable set of conditions.

| Condition | Evidence to Verify | On Failure |
|---|---|---|
| Valid source and revision | Repository ID, commit SHA, ref/tag, and review status | Do not sign; require source or review verification |
| Trusted builder | Provenance, builder identity, workflow revision, and run ID | Do not sign if build source is unknown or unauthorized |
| Intact artifact | Digest matches build record and downloaded object | Stop pipeline, preserve evidence for investigation |
| Passing tests | Test evidence referencing the same artifact digest and test suite revision | Do not sign if tests are missing, failed, or digest-mismatched |
| Passing security gates | Required SAST, dependency scan, container scan, secret scan, and policy results | Do not sign when mandatory gates fail or lack data |
| Complete SBOM/provenance | SBOM and attestation bound to exact artifact | Require regenerating evidence or approved exception handling |
| Authorized release | Protected tag/ref, environment rules, and approvals | Do not sign if release is not approved |
| Valid job identity | OIDC claims, runner identity, workflow/job identity, and audience | Reject signing request |
| Correct policy version | Active policy version and evaluation decision | Do not rely on results from outdated or unknown policies |

Not all artifact types require the exact same gate set. Organizations should define policies based on risk tier, product type, and target environment. However, mandatory conditions must be explicitly expressed; never infer "passed" solely because an earlier job exited with code 0.

If a gate did not run, a report is missing, or data cannot be bound to the digest, the outcome must be `unknown`/`incomplete` and must never count as a pass. Never convert missing evidence into a default success state.

## 4. Verifying Provenance Before Signing

Provenance describes how an artifact was created: source, builder, workflow, parameters, and related materials. It helps consumers evaluate whether the artifact came from an authorized build process.

Before signing an artifact, verify provenance against relevant attributes:

- **Subject:** the artifact digest in provenance must match the artifact about to be signed.
- **Source:** repository and commit must belong to an authorized source; the revision must satisfy branch/tag protection and review policy.
- **Builder:** builder identity, workflow, and build environment must be on the trusted allowlist.
- **Invocation:** run ID, workflow revision, build parameters, and event must align with release rules.
- **Materials:** critical dependencies, base images, and toolchains must be recorded per policy.
- **Authenticity:** the attestation/provenance must carry a signature or origin-authentication mechanism.
- **Freshness/context:** evidence must belong to the exact build run and not be reused from another run.

Do not check only that "a provenance file exists". An attestation may have a valid signature yet describe a different artifact, a different repository, or an unaccepted builder. Claims must be verified against policy and the digest compared with the object to be signed.

Provenance also does not prove source is secure. It provides information about origin and creation process; tests, scans, and reviews still require separate evaluation. If the build pipeline or builder identity is compromised, provenance can accurately describe an untrustworthy build. Therefore, builder trust policies and workflow modification rights must be protected.

## 5. Binding Test Evidence and Security Gates to the Exact Digest

Test results have value only for the exact artifact that was tested. If tests ran against digest `A` but the signing job receives digest `B`, test results from `A` must not authorize signing `B`.

Each piece of evidence should record:

- Artifact digest evaluated.
- Source commit and build run ID.
- Test suite revision and runner/test image identity.
- Scanning tool and rule/database version where applicable.
- Per-gate result, policy thresholds, and evaluation timestamp.
- Report digest or immutable evidence storage location.
- Policy version and identity that generated/approved the decision.

Security gates can include SAST, SCA/dependency scans, secret scans, container/image scans, IaC scans, license policies, test coverage, or SBOM checks. Include product-appropriate gates in policy, while clearly defining acceptance thresholds, exceptions, and authorized approvers.

Do not sign when a scanner fails due to infrastructure errors and treat that as zero findings. Distinguish `pass`, `fail`, `error`, and `not_run`. If a mandatory gate reports `error` or `not_run`, the pipeline must halt or route to controlled exception handling. Do not let test code or third-party actions write a `passed.json` file that the signing job blindly trusts; verify report origin, run ID, digest, and schema.

## 6. Checking Release Conditions and Approvals

An artifact may pass build/test yet still lack authorization for release. Before signing, inspect release context:

- Tag or ref follows release conventions and is protected.
- The commit pointed to by the tag is the exact reviewed revision.
- The release workflow is an approved workflow and has not been altered without authorization.
- Environment protection rules are satisfied.
- Required reviewers or independent approvals are recorded when required by policy.
- Release windows, change tickets, or operational requirements are met if applicable.
- No active incident/deny rules block the artifact, commit, dependency, or builder.

Approvals must bind to the artifact digest and target environment. If the artifact changes after approval, the new digest must be re-evaluated and re-approved. Never bind approvals solely to a release name or mutable tag.

Anyone able to edit workflows or signing policies should not by default serve as the sole release approver. For high-impact artifacts, separate proposer, reviewer, build identity, signer, and release approver; for small teams, apply compensating controls such as two-person approval or independent audit.

## 7. Separating Build, Verify, Sign, and Publish Permissions

Never grant private signing keys or signing-service access to the entire workflow. Separate responsibilities into jobs or services with distinct identities and permissions.

| Role | Responsibility | Recommended Permissions | Permissions to Avoid |
|---|---|---|---|
| Build | Create artifact from source | Read source/dependencies, write temporary artifacts | Release signing, production deployment |
| Verify | Verify digests, provenance, tests, and gates | Read artifacts and evidence | Modify artifacts, use signing keys |
| Sign | Sign exact digest when policy passes | Submit signing requests with claims; receive signature output | Modify source, rebuild, or publish arbitrarily |
| Publish | Push signed artifacts to registry | Read artifacts and write to exact namespace | Sign arbitrary content or administer registry |
| Deploy | Deploy signed and approved artifacts | Read digest and update target environment | Alter artifacts or trust policies |

The signer should validate requests from authorized workflows/jobs and receive resolved digests. If the signing service supports policy enforcement, let the service verify identity, repository, workflow, ref, audience, and attestations rather than trusting any caller able to hit the API.

Never pass signing keys through artifacts, outputs, caches, or environment variables readable by build code. Prefer keyless signing via workload identity or keys held in KMS/HSM. If file-based keys are unavoidable, restrict read permissions, lifetime, and dedicated runners; never store long-lived keys on runner images.

## 8. Choosing a Signing Model and Protecting Keys

### Signing with Managed Keys

Private keys reside inside a KMS, HSM, or signing service; pipelines hold permission only to request signing under policy. This keeps key material off runners and creates signing-service audit logs. Restrict principals, key usage, resources, and request conditions. Never grant private key export permissions unless strictly necessary.

### Keyless Signing with Workload Identity

In the keyless model, a job proves its identity via an OIDC token; the signing system issues short-lived certificates or binds signatures to the identity and issuer. Consumers verify signatures along with certificate identity, issuer, and transparency evidence per policy.

Keyless does not mean anyone running CI is permitted to sign. Trust policies must constrain issuer, audience, subject, repository, workflow, ref, and environment appropriately. Jobs running pull request code or untrusted actions must have no permission to request release signatures.

### Static Keys on Runners

This is a higher-risk option because key material can be read, copied, or persist after a job. When unavoidable:

- Store inside a secret manager or HSM-backed service whenever possible.
- Use dedicated keys per product/environment rather than one org-wide key.
- Restrict signer process and filesystem access.
- Never allow keys to appear in logs, command lines, caches, artifacts, or crash dumps.
- Rotate keys and maintain procedures for suspected key exposure.
- Log key IDs and caller identities, never private keys.

## 9. Sign Immutable Digests, Never Mutable Names

Tags and artifact names are reference labels. A tag like `stable`, `latest`, or `v3` can be moved to another digest if the registry permits it. If a pipeline signs or verifies solely by tag, a later change can cause consumers to pull different content.

Safe sequence:

1. Build and produce the artifact.
2. Compute the digest.
3. Store the artifact by digest in a suitably permissioned store.
4. Verify provenance, test evidence, and security gates for that digest.
5. Request the signer to sign the specific digest.
6. Publish/promote the exact signed digest.
7. Verify the digest at the target registry.
8. Attach tags after publishing if needed, ensuring tags point to that same digest.

If the registry supports immutable tags or retention locks, enable them per policy. Even then, downstream consumers should still verify digests. Tag immutability is a registry control, not a substitute for content identification.

Never re-fetch an artifact by tag after signing. If re-downloading from a registry is necessary, compare the digest against the signed value before use. If digests mismatch, block deployment and investigate the discrepancy.

## 10. Example: Signing a Container Image with Cosign After Verification

The following example illustrates keyless signing sequence with Cosign. Variables must come from trusted build records; never take tags or digests from arbitrary pull request inputs.

```bash
set -euo pipefail

IMAGE="registry.example.com/payments/api"
DIGEST="sha256:<VERIFIED_IMAGE_DIGEST>"
IMAGE_REF="${IMAGE}@${DIGEST}"

# verify-provenance.sh and evaluate-release-gates.sh must verify
# subject digest, builder, source, test evidence, and policy.
./ci/verify-provenance.sh "$IMAGE_REF"
./ci/evaluate-release-gates.sh "$IMAGE_REF"
./ci/verify-release-approval.sh "$IMAGE_REF"

# Only jobs whose workload identity is restricted by trust policy may sign.
cosign sign --yes "$IMAGE_REF"

# Verify signature against expected identity and issuer.
cosign verify \
  --certificate-identity "https://github.com/acme/payments-api/.github/workflows/release.yml@refs/tags/v*" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "$IMAGE_REF"
```

`<VERIFIED_IMAGE_DIGEST>` is a placeholder; replace it with an actual verified digest. The example illustrates keyless Cosign commands, not a complete policy. Exact certificate identity depends on workflow/ref and issuer configuration; avoid broad wildcards if policy requires a specific workflow/ref. OIDC trust policies and publishing permissions must be configured on the CI platform. The `verify-*` scripts are critical components that must be protected and reviewed; they must evaluate real evidence rather than merely returning a success exit code.

In real systems, separate the verification and signing steps. If the signing job runs scripts from the same untrusted revision it is signing, that code could alter check logic or invoke the signer directly. The signing job should execute only controlled verification logic, pull artifacts by digest, and accept requests governed by explicit policy.

## 11. Example: Controlling the Signing Decision in a Pipeline

The following pseudocode shows a fail-closed decision. It is not a schema for any specific CI platform.

```text
function authorize_signing(request):
    require request.repository in approved_repositories
    require request.workflow_revision in approved_workflows
    require request.ref matches protected_release_ref
    require request.environment == "release"

    artifact = fetch_by_digest(request.artifact_digest)
    require digest(artifact) == request.artifact_digest

    provenance = verify_attestation(request.provenance_reference)
    require provenance.subject_digest == request.artifact_digest
    require provenance.builder in approved_builders
    require provenance.source_commit == request.source_commit

    evidence = load_test_and_security_evidence(request.evidence_reference)
    require evidence.subject_digest == request.artifact_digest
    require evidence.policy_version == current_policy_version
    require evidence.all_required_gates == "passed"

    approval = verify_release_approval(request.approval_reference)
    require approval.artifact_digest == request.artifact_digest
    require approval.environment == request.environment

    return signing_service.sign(request.artifact_digest)
```

Each `require` must inspect signed evidence or appropriately authenticated sources. Do not trust values self-reported by caller jobs unless bound to OIDC claims, attestations, or an approval system. If any piece of evidence is missing, expired, digest-mismatched, or unverifiable, reject signing.

## 12. Signing Packages, Files, and Attestations

Not every artifact is a container image. For packages or binaries, you can sign files directly or create attestations containing subject digests. The process must still identify exact signed bytes and define how consumers verify them.

For files:

- Compute the file digest after building and before signing.
- Verify provenance and gates referencing that same digest.
- Sign the file or a statement containing its digest in an organization-supported format.
- Store signatures/bundles separately in a retrievable location without overwriting the original file.
- When verifying, inspect signature, certificate/identity, issuer, and subject digest.

For attestations:

- Specify the subject as the exact artifact by digest.
- Record appropriate predicates such as provenance, SBOM, or test results.
- Sign the attestation with a controlled identity.
- Verify schema, issuer, signer identity, and claim contents.
- Store the attestation alongside the artifact reference and policy version.

A signed SBOM only proves that the SBOM was signed by the corresponding identity and remained unmodified. It does not by itself prove the SBOM is complete or accurately reflects the artifact. Verify the SBOM was generated from the exact artifact/build materials and check its subject digest.

## 13. Preventing TOCTOU Between Verification and Signing

TOCTOU (time-of-check to time-of-use) occurs when an object changes after checking but before signing or publishing. A pipeline might verify a file, after which another process swaps the file at the same path before the signer reads it.

Mitigations:

- Use content-addressed immutable objects or versioned object storage.
- Move artifacts to read-only locations prior to verification.
- Restrict write permissions to artifact stores; test/scan jobs must not overwrite objects.
- Have the signer fetch the artifact by digest and verify the digest immediately before signing.
- Avoid shared workspace directories writable by other processes.
- Avoid symlinks or dynamic paths that could point elsewhere after verification.
- Publish by digest and re-verify at the target registry.
- Bind approvals and evidence to digests rather than filenames/tags.

If a signer accepts only a local path, ensure no other process has permissions to modify the file or parent directories between verify and sign. A stronger pattern is for the signer to read from an immutable store by digest, recompute the hash itself, and sign only after verifying policy.

## 14. Handling Exceptions and Failed Gate Results

Do not allow workflow callers to pass a `skip-signature-check` flag, `force-release` option, or environment variable to bypass signing preconditions. Exceptions must be governed as high-impact release decisions.

If policy permits exceptions:

- Record which gate is waived and why.
- Bind the exception to artifact digest, release, environment, and expiration.
- Require an approver with independent authority from the artifact producer.
- Document the risk owner and compensating controls.
- Never waive integrity checks, signer identity verification, or baseline provenance validation.
- Include exception references in attestations/audit records so downstream systems can evaluate them.

If provenance is invalid, digests mismatch, or builder/signer identity is unauthorized, do not sign. If a scanner or test encounters an infrastructure error, the status must be incomplete/error rather than pass. Recovery requires rerunning gates or processing an approved exception; never sign automatically just to stay on schedule.

## 15. Verifying Signatures After Signing and Before Deployment

A signer returning success is insufficient to prove an artifact was published properly. The pipeline must verify signatures and digests after signing, after uploading, and prior to deploying.

Consumers/downstream systems need to check:

- Signature is valid under an accepted algorithm and trust root.
- Subject digest in the signature/attestation matches the downloaded artifact.
- Certificate identity or key ID belongs to an authorized signer.
- Issuer is accurate and certificate/identity still satisfies policy.
- Transparency evidence or timestamps are valid if required by workflow.
- Provenance points to a trusted builder, source, and workflow.
- Test/security evidence references the exact digest and policy version.
- Release approval binds to the exact digest and environment.

Do not check merely "signature exists". An artifact may carry a signature from a valid key that is unauthorized to sign that product. A signature may be valid while its subject digest differs from the downloaded artifact. Verification policy must validate both cryptographic validity and authorization context.

Before deployment, pull the artifact by the digest recorded in the release record, re-verify signature and provenance, and deploy that exact digest. Never re-resolve a tag at deploy time if the tag could have changed after release approval.

## 16. Auditing Signing Operations and Responding to Signer Compromise

Audits should show who or which workload requested signing, which artifact was signed, what evidence was checked, and which policy authorized the decision.

Fields to retain:

- Artifact name/type and digest.
- Repository, source commit, ref/tag, workflow revision, run ID, and job ID.
- Builder identity, runner image/identity, and provenance reference.
- Test evidence, security gate results, and policy version.
- Approval identity, environment, and change/release reference.
- Signer identity, issuer, certificate/key ID, and signing timestamp.
- Signature/attestation bundle reference and transparency record if available.
- Registry destination, post-publish digest, and deployment reference.
- Downstream verification results and signing rejections.

Never log private keys, tokens, or credentials in audits. Retain sufficient metadata for traceability and protect logs from modification/deletion by audited jobs.

When suspecting signer or key compromise:

1. Halt issuing new signing privileges to the affected identity/key.
2. Revoke or disable credentials/sessions and update trust policies.
3. Identify relevant time windows, artifact digests, repositories, and run IDs.
4. Review signatures/attestations generated during that window and inspect signing service logs.
5. Add suspect digests to denylists or consumption-blocking policies; never assume deleting tags invalidates signatures.
6. Audit published/deployed artifacts and decide on revocation, rebuild, or redeployment.
7. Rotate keys or transition to a new identity; test consumer trust policies.
8. Record evidence, timestamps, owners, and recovery decisions.

Previously issued signatures do not automatically vanish when a key is revoked. Consumers require updated policies to reject affected signers/keys or digests, and the organization must identify which artifacts to block. With keyless setups, trust policy and issuer identity changes must also propagate to consumers so they do not continue trusting a compromised identity.

## 17. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Signing immediately after build | Artifact may have skipped tests, scans, or reviews | Place verification and security gates before signer |
| Signing only tags or filenames | Tags/names can point to different content | Sign immutable digests |
| Fetching digests from same untrusted workspace | File and checksum can both be altered | Fetch digests from authenticated build records/provenance |
| Not verifying provenance subject | Valid provenance may describe a different artifact | Compare subject digest, source, builder, and run ID |
| Unbound test evidence | Test results may belong to another artifact | Bind reports to digest, suite revision, and run ID |
| Granting keys to entire workflow | Build/test code can sign arbitrary artifacts | Isolate signer and use KMS/HSM or keyless policies |
| Trusting any valid OIDC token | Unauthorized workflows can obtain signing credentials | Bind issuer, audience, subject, ref, workflow, and environment |
| Republishing by tag after signing | A different digest may be released | Publish and deploy the exact signed digest |
| Skipping gates on scanner error | Artifact lacking evidence gets signed | Fail closed; distinguish fail/error/not_run |
| Checking only presence of signature | Does not verify whether signer or subject is permitted | Check identity, issuer, digest, and policy |
| Assuming revoking a key deletes old signatures | Consumers may still accept previously issued signatures | Update trust policies/denylists and assess affected artifacts |

## 18. Checklist for Signing Only After Verification

- [ ] Artifact is identified by digest and fetched from a controlled storage source.
- [ ] Expected digest comes from trusted build records/provenance, not unverified inputs.
- [ ] Provenance is verified for subject, source, builder, workflow, run ID, and materials per policy.
- [ ] Test evidence and security gates reference the same artifact digest.
- [ ] Gates distinguish `pass`, `fail`, `error`, or `not_run`; missing evidence never counts as pass.
- [ ] Release refs/tags are protected and approvals bind to digest and environment.
- [ ] Signing job uses an isolated identity and trust policy restricting repository, workflow, ref, audience, and environment.
- [ ] Signing keys reside in KMS/HSM/services or use keyless; no long-lived private keys on runners.
- [ ] Signer independently verifies artifact digest and policy immediately before signing.
- [ ] Original artifact is immutable across verify, sign, and publish steps; no competing write paths exist.
- [ ] Signatures/attestations bind to digest, signer identity, and matching evidence.
- [ ] Publish and deploy use the exact signed digest; re-verify at registry and consumer.
- [ ] Audits log source, builder, evidence, approval, signer, digest, and policy version.
- [ ] Procedures exist to block digests, revoke identities/keys, and assess artifacts on signer compromise.

Signatures generate trust value only when pipelines sign the right object under the right conditions. Verify digests, provenance, test evidence, security gates, release approvals, and signer identity before granting signing authority; then publish and deploy that exact signed digest. When build, verify, sign, and publish responsibilities are separated, the pipeline can prove not only who signed an artifact, but why that artifact qualified to be signed and promoted to the next environment.
