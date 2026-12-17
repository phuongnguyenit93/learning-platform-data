# Verifying Signer Identity, Trust Roots, and Acceptance Conditions

In a CI/CD pipeline, the presence of a signature is insufficient to allow releasing or deploying an artifact. The recipient must determine who created the signature, which trust root authenticates that identity, whether the signer is authorized to sign that artifact type in the current context, and whether the evidence still satisfies policy at verification time.

Three steps must be separated:

- **Signature validation:** is the signature valid over the exact content or digest?
- **Identity verification:** which principal/workload owns the signing key or certificate, and is the trust chain valid?
- **Signing authorization:** is that principal permitted to sign this artifact for the specific repository, workflow, branch, environment, and release purpose?

A signature may be mathematically valid yet created by a key missing from the trust store. A certificate may be issued by a trusted CA yet contain an identity outside approved release workflows. A workload may hold the right identity yet be authorized to sign only staging artifacts, not production releases. Policy must verify all three layers before acceptance.

This lesson focuses on verifying signer identity, establishing trust roots, and defining acceptance conditions. It applies to signatures on artifacts, container images, packages, SBOMs, provenance, and attestations across the software supply chain.

## 1. Trust Decision Model

A signature acceptance decision needs to answer questions in sequence:

1. Which artifact or statement content is being verified?
2. Is the signature valid over that exact content?
3. Which identity does the key/certificate bind to?
4. Via which trust root or issuer is that identity authenticated?
5. Is that trust root within the organization's accepted set?
6. Is the principal authorized to sign this artifact type and scope?
7. Do claims about repository, workflow, ref, environment, and builder satisfy policy?
8. Was the certificate/key valid at signing time and unrevoked under policy?
9. Does the attestation bind to the exact digest, run, and context?
10. Does the active policy version accept this evidence?

The decision can be expressed as:

~~~text
ACCEPT IF
  signature_valid == true
  AND signer_identity_verified == true
  AND trust_root IN approved_trust_roots
  AND signer_authorized_for_artifact == true
  AND source_and_workflow_claims_match_policy == true
  AND certificate_or_key_status_is_acceptable == true
  AND attestation_subject_digest == artifact_digest
ELSE REJECT
~~~

This is conceptual logic. Claim names, certificate checks, revocation status, and policy structures depend on the signing system. Never replace these checks with a generic boolean like verified=true without knowing what the tool actually validated.

## 2. Distinguishing Signer, Key, Certificate, and Trust Root

These concepts are related but not synonymous:

| Component | Role | Question to Answer |
|---|---|---|
| Signer | Person, service, or workload requesting a signature | Which principal performed the signing operation? |
| Private key | Secret used to generate the signature | Which key signed the data? |
| Public key | Public counterpart for verifying the signature | Does the signature match this key? |
| Certificate | Document binding a public key to an identity and validity window | Which CA/issuer confirmed this binding? |
| Trust root | Key/CA/issuer configured as trusted by the verifier | Why does the verifier accept this certificate chain or identity? |
| Trust policy | Contextual rules for accepting signers | Which identity is permitted to sign which artifact? |

A key ID merely identifies a key; it does not prove ownership by a specific organization or workflow. A certificate can bind a public key to an identity, yet is trustworthy only when a chain builds to an accepted trust root and other criteria pass. A trust root does not grant authority to every identity beneath it.

A trusted CA can issue certificates to many services and organizations. Verifiers still need to check subject/SAN, issuer, usage, validity window, and identity policy. Similarly, an OIDC issuer can serve numerous repositories; trusting the issuer alone is insufficient to grant signing rights.

## 3. Validate Signatures Before Evaluating Identity

The first step is validating the signature over the exact payload or digest. Understand precisely what the tool is verifying:

- Artifact file directly vs. artifact digest.
- Manifest vs. image index.
- Attestation payload vs. envelope wrapping the payload.
- Signing algorithm and serialization format.
- Data canonicalization rules if required by the format.
- Certificate/key selected for verification.
- Whether the signature is checked over the exact bytes.

Never verify a signature on a checksum file and assume every file in the directory is authenticated. Never verify a manifest signature and then deploy a tag that may point to a different manifest. Statement subjects must bind to the digest of the exact artifact to be published or deployed.

If the signature is invalid, payload mismatches, required data is missing, or digests mismatch, stop at this step. Never try to work around failures by loosening trust policy or ignoring verification errors.

## 4. Sources of Trust and Trust Roots

A trust root is the anchor for determining which certificates or identities may be accepted. Depending on the model, a trust root may be:

- A managed root CA or CA set.
- Public keys pinned and distributed via a trusted channel.
- An OIDC issuer with verified discovery metadata and signing keys.
- Fulcio or a CA issuing short-lived certificates in keyless models.
- Trust configurations of a signing service or transparency framework.
- Cloud-platform-authenticated service account/workload identities.

Trust roots must be configured outside paths modifiable by untrusted artifacts. If a build workflow holds permissions to update the trust store used by deployment gates, an attacker can add their own key and sign fake artifacts. Manage trust configurations via dedicated repositories/permissions, independent reviews, and audits.

Never fetch public keys or CA bundles from the same unauthenticated location as the artifact and treat them as trust roots. Use a trusted bootstrap channel: organization-managed config, verified OS packages, controlled secret/config management, or platform trust stores.

## 5. Building and Verifying Certificate Chains

In certificate-based models, the verifier validates the chain from signer certificate through intermediate CAs to a trust anchor. Typical checks include:

- Signature of every certificate in the chain.
- Chain termination at an accepted trust anchor.
- Validity window notBefore/notAfter.
- Appropriate key usage and extended key usage.
- CA basic constraints and path length.
- Name constraints or policy constraints if used.
- Subject Alternative Name (SAN) and required identities.
- Revocation status via mechanisms required by policy.
- Algorithms and key sizes meeting current standards.

A valid certificate chain confirms only that the issuer issued the certificate under that trust model. Verifiers must still check whether the identity inside the certificate matches the expected signer and whether that principal is authorized to sign the current artifact.

Do not check only Common Name when the system uses SANs or URI identities. Display names may lack uniqueness or stability. Policy must target security-meaningful identity fields guaranteed by the issuer.

## 6. Verifying Identity Inside Certificates

Certificates can carry identities in DNS SANs, URI SANs, email SANs, or subject fields depending on the system. For CI/CD workloads, URI SANs or equivalent claims typically describe repository, workflow, or workload identity more reliably than generic names.

When evaluating identity, determine:

- Which field carries the authoritative identity.
- Which issuer issued the certificate.
- Whether the value is guaranteed unique.
- Whether claims change when a repository is renamed or a workflow moves.
- Whether it includes organization, repository, workflow, ref, or environment.
- Whether production workflows can be distinguished from pull request workflows.
- Whether the identity could be spoofed via job-self-declared inputs.

Never use broad substring matching such as checking merely for a repository name in certificate identity. For instance, a string containing "payments" can match multiple repositories or organizations. Prefer exact matches or tightly bounded, well-tested expressions.

If an issuer does not provide granular claims to distinguish production workflows, add controls in other trust policy layers, isolate signing services/roles, or use a dedicated issuer/builder identity.

## 7. Verifying Workload Identity and OIDC Issuers

In keyless models, workloads typically receive OIDC tokens from the CI/CD platform. A signing service or CA verifies the token and either issues a short-lived certificate or signs on the workload's behalf.

Attributes to inspect:

- Exact issuer.
- Audience designated for the signing service.
- Subject claim.
- Organization/tenant ID.
- Repository ID/name.
- Workflow identity or reusable workflow.
- Commit/ref and event type.
- Environment and approval context if present.
- Token expiration, issued-at, and timing claims.
- Whether the signing service properly verifies token signatures and key discovery.

Audience restricts where the token may be used. Subject and other claims restrict the workload. Never accept a token solely because it comes from a familiar issuer. Ensure the token was issued for the exact audience and contains claims matching policy.

Do not assume claim names or structures match across GitHub Actions, GitLab CI, cloud build services, and internal platforms. Capture sample tokens from non-production test jobs, cross-reference issuer docs, and validate actual behavior.

## 8. Binding Signers to Repository and Organization

A signer permitted to sign artifacts must belong to the proper governance domain. Trust policies should identify organizations and repositories using stable identifiers when supported by the issuer.

Conditions may include:

- Approved organization or tenant ID.
- Repository ID or full namespace.
- Repository owner.
- Repository is not an external fork.
- Repository is protected by branch rulesets.
- Repository belongs to an inventory approved for publishing.
- Repository owners are accountable for workflows and dependencies.

Repository names can change or transfer ownership. Verify how claims behave upon rename/transfer and update policies intentionally. Relying only on short names risks mistakenly accepting a similarly named repository in another namespace.

Across many repositories, maintain managed allowlists or per-product roles/signer identities. Avoid org-wide wildcards when only a subset of repositories is authorized for production signing.

## 9. Binding Signers to Workflow and Execution Origin

An approved repository may still house experimental workflows, pull request workflows, and release workflows. Not every workflow in a repository is authorized to sign.

Trust policies must specify allowed workflows or build definitions:

- Workflow path or workflow identity.
- Repository housing the workflow.
- Reusable workflows and pinned revisions.
- Workflow commit/ref if provided by the issuer.
- Event type and trigger source.
- Protected branch/tag.
- Production or release environment.
- Reviewed workflow revision.
- Workflow edit permissions constrained by review/CODEOWNERS or equivalents.

If certificates identify only the repository, any workflow inside that repository could request accepted signatures. When signer identities lack sufficient granularity, segregate signing permissions via dedicated release workflow roles or services.

Workflows can invoke external reusable workflows. Verify both the reusable workflow's source and revision; never check only the wrapper file in the application repository.

## 10. Binding Signers to Branch, Tag, and Event

Release signers should only be granted within controlled source contexts. A branch name or tag pattern is a necessary condition, yet often insufficient on its own.

Conditions may include:

- Ref is a protected branch.
- Commit was merged through mandatory review.
- Tag was created by an authorized principal and cannot be overwritten without permission.
- Event is not a pull request from a fork.
- Release workflow runs from the official repository.
- Commit SHA in provenance matches the approved commit.
- Branch protection/ruleset is active.
- Never accept refs passed via arbitrary workflow inputs without verification.

A tag name like v* is merely a pattern. It does not prove the tag was created by an authorized user, protected from force-updates, or pointed at a reviewed commit. Verify tag protection, signatures if applicable, and the actual commit SHA.

## 11. Binding Signers to Environment and Approval

Production signing may need binding to a protected environment. However, environment claims are meaningful only when the platform guarantees tokens are issued after approval criteria pass.

Verify:

- Environment name and stable identifier if available.
- Branches/tags permitted to target the environment.
- Required reviewers or approval groups.
- Token issuance timing relative to approval.
- Approvers and approval status.
- Whether workflows can bypass environment protection via alternate paths.
- Whether the role/signing service checks environment claims.
- Whether staging and production maintain separate signer identities or permissions.

Never allow pull request jobs to select a production environment and receive signing rights. Signing services should require identities from gated release workflows carrying issuer-verified environment claims.

## 12. Exact Identity Matching and Avoiding Dangerous Wildcards

Identity policies frequently fail due to overly broad rules or over-reliance on display names.

Good practices:

- Prefer exact matches for issuer, audience, repository ID, and signer identity.
- When using wildcards, tightly bound segments with clear rationale and testing.
- Never use patterns relying solely on substrings.
- Never accept every subject under an issuer.
- Never accept every repository in an organization if a role applies only to select repos.
- Never accept every workflow in a repo when only release workflows sign.
- Separate staging and production policies.
- Retain policy versions and reviewer records.
- Test lookalike invalid values.

Conceptual policy logic example:

~~~text
issuer == approved_ci_issuer
AND audience == approved_signing_service
AND organization_id == approved_org_id
AND repository_id == approved_repository_id
AND workflow_identity == approved_release_workflow
AND ref == protected_release_ref
AND environment == production
~~~

This is conceptual logic. Actual syntax depends on IAM, CA, or signing service. Verify how wildcards, case sensitivity, URI normalization, and claim mapping behave.

## 13. Verifying Certificate Validity Windows and Signing Time

Short-lived certificates shrink exposure windows if tokens or certificates are stolen, yet verifiers must handle time properly.

Checks:

- Certificate notBefore and notAfter.
- Token issued-at and expiration if using OIDC.
- Signing or attestation creation timestamp.
- Permitted clock skew.
- Certificate revocation timestamp.
- Policy for verifying signatures after certificate expiration.
- Timestamp or transparency log evidence if supported by the system.

A certificate expired today does not necessarily invalidate a signature created legitimately while valid; outcomes depend on policy, timestamps, revocation, and timing evidence. Conversely, never rely solely on self-declared timestamps inside payloads to prove a signature predated key compromise.

For releases needing long-term verification, retain timestamp/transparency evidence and certificate metadata. Explicitly define whether policy accepts historical signatures post-expiration and which conditions trigger retroactive invalidation of evidence.

## 14. Revoking Keys, Certificates, and Signer Identities

When a key or identity is compromised, prevent new signatures and identify artifacts signed during the risk window.

Revocation mechanisms may include:

- Certificate Revocation Lists (CRL).
- Online Certificate Status Protocol (OCSP).
- Disabling/deleting keys in KMS or signing services.
- Revoking workload identities or OIDC trust policies.
- Blocking signer identities or certificate issuers in verifier policy.
- Revoking tokens/sessions and updating trust stores.
- Blocking affected artifact digests or releases.

Not every keyless system mirrors traditional PKI revocation. You may need to update trust policies, certificate identity allowlists, or transparency log policies. Determine how verifiers reflect revocation status and cache propagation delays.

Handling procedure:

1. Identify key/certificate/identity and suspected exposure window.
2. Prevent the signer from creating new signatures.
3. Revoke credentials and sessions.
4. Locate signatures/attestations issued during the affected window.
5. Identify associated artifacts and deployments.
6. Evaluate historical signatures via timestamps and independent evidence.
7. Rebuild and re-sign valid artifacts.
8. Update verifier policy and audit logs.

Preserve old signatures for investigation while marking their trust status as revoked or pending reassessment. Never delete evidence merely to tidy registries.

## 15. Keyless Signing and Short-Lived Certificates

Keyless signing reduces the need to store long-lived private keys on runners. Workloads prove identity via OIDC tokens; the signing service validates tokens and issues short-lived certificates or creates signatures.

Benefits:

- Fewer long-lived private keys in runner environments.
- Certificates bound to workload identity.
- Short lifetimes limit exploitation windows.
- Transparency logs can aid auditing.
- Trust policies can restrict repository/workflow/ref.

Risks to manage:

- Overly broad OIDC issuer or trust policy configuration.
- Tokens issued for inappropriate audiences.
- Untrusted workflows granted signing identities.
- Verifiers failing to check certificate identity and issuer.
- Signing services trusting workload-self-reported claims instead of verified claims.
- Transparency logs or trust roots improperly verified.

Keyless is not automatically secure. It trades managing long-lived private keys for managing issuers, claims, trust policies, certificates, and verifier policies.

## 16. Managed Keys, KMS/HSM, and Signing Privileges

For managed long-lived keys, private keys should reside inside KMS/HSM or a signing service. Runners never need to export private keys; they only require identities authorized to invoke signing operations.

Design requirements:

- Explicit key purpose and algorithms.
- Key policies restricting principals and signing operations.
- Short-lived workload identities instead of static credentials wherever possible.
- Restrictions on which digests/artifact namespaces a principal can sign.
- Separation of duties between key administration and release operations.
- Audits for sign, verify, rotate, disable, and delete.
- Backup/restore and key recovery procedures.
- Controlled rotation and overlap periods.
- Compromise and revocation response procedures.

Sharing one key across all repositories or environments impairs distinguishing signing origins. Where appropriate, separate keys or signing identities by environment, product, or artifact type. Never grant build jobs key administration permissions or ability to edit their own trust policies.

## 17. Inspecting Trust Stores and Updating Trust Roots

Trust stores hold CAs, public keys, issuers, or metadata used for verification. Manage them as security configurations impacting every artifact.

Requirements:

- Trust root origins verified independently.
- Trust stores carry versions and owners.
- Changes reviewed and audited.
- Defined procedures for adding, rotating, revoking, and removing trust anchors.
- Checks for duplicate, expired, or weak keys/certificates.
- Separate development, staging, and production trust stores when needed.
- Untrusted pipelines prevented from writing trust configurations.
- Safe rollback when updating CAs/keys.
- Verifier cache and propagation delays checked post-change.

When adding a new trust root, do not verify only that it carries a valid signature. Establish the owning organization/issuer, purpose, scope of accepted certificates, expiration, revocation method, and which identities can be issued beneath that root.

Never trust every certificate from a CA solely because the CA sits in the trust store. Identity policy must still restrict subject/SAN, issuer, and purpose.

## 18. Acceptance Conditions by Artifact Type and Environment

Requirements may differ by artifact impact:

| Artifact/Target | Suggested Minimum Conditions |
|---|---|
| Experimental artifact | Valid digest; signer identity from an approved test workflow |
| Internal package | Digest, allowlisted signer, source repo/commit, and provenance |
| Staging container | Digest, staging signer, builder, and workflow; passing scan policy |
| Release package | Digest, release signer identity, provenance, source/ref, and SBOM per policy |
| Production container | Immutable digest, authorized production signer, valid provenance, vulnerability gate, and approval |
| Signing key/config | Independently approved change, audit, and privileged access control |

Never apply an overly weak policy to all artifacts just for convenience. Nor enforce conditions impossible to verify. Every policy needs an owner, rationale, evidence sources, and handling for missing data.

## 19. Example: Verifying Container Image Signer Before Deployment

Suppose a registry holds images for a payment service. The deployment gate must verify the image was signed by the release workflow in the official repository and its provenance binds to a reviewed commit.

Steps:

1. Pull the image by digest, never by mutable tag.
2. Compute/verify the digest of the deployed platform's image manifest.
3. Fetch signatures and attestations linked to the digest.
4. Verify signature and certificate chain or key trust.
5. Check issuer and signer identity.
6. Match repository ID, workflow identity, ref, and environment against the allowlist.
7. Confirm provenance subject matches the image digest.
8. Check commit SHA and builder identity.
9. Confirm signer/certificate is not revoked under policy.
10. Check SBOM and vulnerability gate if required by policy.
11. Log policy version and outcome.
12. Deploy only that exact verified digest.

If the signature is valid yet the signer is a test workflow, reject. If the signer matches yet provenance points to a fork repository, reject. If identity matches yet the certificate is revoked, reject or route through defined exception handling.

## 20. Testing Policy with Valid and Invalid Cases

Do not test only a valid release. Prove policy rejects lookalike out-of-scope identities.

| Case | Expected Outcome |
|---|---|
| Valid certificate from allowed trust root, matching identity | Proceed to authorization checks |
| Certificate from untrusted CA | Reject |
| Valid signature but signer identity outside allowlist | Reject |
| Matching issuer but wrong audience | Reject |
| Same repository name in different organization/ID | Reject |
| Allowed repository running test workflow instead of release | Reject |
| Matching workflow on unprotected ref | Reject |
| Staging environment requesting production rights | Reject |
| Certificate expired at verification time | Handle per timing policy; never auto-accept |
| Revoked certificate/key | Reject per revocation state |
| Subject/SAN missing mandatory claim | Reject |
| Wildcard accidentally matching out-of-scope repository | Test must catch and policy must reject |
| Provenance subject differs from artifact digest | Reject |
| Valid signature from blocked signer | Reject |
| Unapproved trust store edit | Block change and alert |

Use test certificates, keys, and workload identities. Never generate dummy private keys and insert them into production trust stores. Record expected/actual results, policy version, and rejection rationale.

## 21. Common Mistakes

- **Checking only signature validity:** omitting signer identity verification.
- **Trusting every certificate from a trusted CA:** skipping subject/SAN and authorization checks.
- **Trusting only OIDC issuer:** failing to restrict audience, repository, and workflow.
- **Substring identity matching:** permitting lookalike or out-of-namespace identities.
- **Org-wide wildcards:** untrusted workflows can gain signing privileges.
- **Not binding workflow/ref/environment:** differing trust tiers inside one repo share signers.
- **Treating key IDs as identity:** key identifiers do not prove ownership.
- **Ignoring time and revocation:** expired or compromised certificates/keys remain accepted.
- **Using one key across all environments:** hinders narrowing and revoking privileges.
- **Letting runners hold long-lived private keys:** raises key theft risk.
- **Letting workflows edit trust stores:** untrusted code can add its own signers.
- **Skipping negative tests:** policy may silently accept wrong identities.

## 22. Completion Criteria for a Signer Identity Verification Cycle

A signer verification workflow has sufficient foundation when:

1. Signatures are verified over the exact artifact or attestation payload.
2. Keys/certificates bind to signer identities via independently verified trust roots.
3. Certificate chains, usages, validity windows, and revocation states are checked per policy.
4. Issuer, audience, and identity claims are verified.
5. Organizations/repositories are constrained via unambiguous identifiers.
6. Workflows, reusable workflows, refs, and events meet release criteria.
7. Environments/approvals are verified at the proper time when required by policy.
8. Signers are authorized for the specific artifact type, namespace, and environment.
9. Provenance subject matches the artifact digest.
10. Trust stores and policies have owners, versions, reviews, and audits.
11. Procedures exist to rotate/disable/revoke keys, certificates, issuers, and signers.
12. Negative tests prove out-of-scope identities are rejected.
13. Deployments use verified digests and log decisions.
14. Artifacts trace back to signer, builder, repository, and workflow.

If an issuer or certificate lacks necessary claims, document the limitation and add alternate boundaries such as dedicated signing roles, separate repositories, or isolated builder identities. Never infer identity from display names or workflow-self-reported metadata.

## 23. Frameworks and Reference Documents

The following documents support signer identity and trust root verification:

- **RFC 5280, Internet X.509 Public Key Infrastructure Certificate and CRL Profile:** certificate chains, extensions, and CRLs.
- **RFC 6960, Online Certificate Status Protocol (OCSP):** checking certificate status.
- **OpenID Connect Core:** identity claims and OIDC-based authentication.
- **RFC 7519, JSON Web Token (JWT):** token structure and claims.
- **Sigstore documentation:** keyless signing, certificate identity, and transparency logs.
- **SLSA Provenance:** builder identity and build provenance.
- **in-toto Attestation Framework:** attestation statements and verification.
- **NIST FIPS 186-5, Digital Signature Standard:** digital signature algorithms.
- **NIST SP 800-57 Part 1:** cryptographic key management, lifecycle, and protection.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** securing development and release processes.

Claim names, certificate profiles, trust roots, and revocation mechanisms depend on signing systems and tool versions. Consult current documentation, verify issuers and trust stores independently, and test both valid signers and out-of-scope identities. The goal is to accept signatures only when signer identity is authenticated, trust roots are controlled, and signing privileges match the artifact and release context.
