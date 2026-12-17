# Distinguishing Hashes, Signatures, and Build Provenance

In a CI/CD pipeline, an artifact should only be released or deployed when the organization can accurately identify its contents, verify who or which system signed it, and understand which source and process produced it. Three types of evidence commonly used for this goal are hashes, digital signatures, and build provenance. They are related, but they answer different questions.

- **Hash** answers: does the current content match a known digest value?
- **Digital signature** answers: was this data or digest signed with a key corresponding to an identity trusted by the verifier?
- **Provenance** answers: which source, builder, workflow, parameters, and inputs were used to create the artifact?

A valid hash does not by itself prove the artifact came from the intended provider. A valid signature does not prove the build process was secure or that the artifact has no vulnerabilities. Well-structured provenance is also untrustworthy if the verifier does not check the builder identity, signature, and policy. To protect the software supply chain, it is necessary to combine all three types of evidence and enforce decisions at the publish, promote, and deploy points.

## 1. Three Different Assurance Questions

| Mechanism | Target Checked | Primary Question | Does Not Prove by Itself |
|---|---|---|---|
| Hash/digest | Bytes of a file, image, or artifact | Does the content match a known digest? | Who created it, who distributed it, or whether the content is safe |
| Digital signature | Message, manifest, digest, or attestation | Did the signing key produce a valid signature for this data? | Whether the key owner was authorized to sign this artifact type; whether the build was secure |
| Provenance | Relationship among artifact, source, builder, and process | How and from which inputs was the artifact created? | Absolute correctness or security of the source, builder, or build output |

The mechanisms complement each other:

1. A hash creates a content identifier to detect modifications.
2. A signature binds a digest or statement to a verifiable key/identity.
3. Provenance describes the origin and creation process of an artifact.
4. Policy decides which identities, sources, workflows, parameters, and assurance levels are accepted.

For example, a registry returns an image digest using the SHA-256 algorithm. The digest helps identify the exact image bytes. A signature can prove the image digest was signed by the release builder's identity. A provenance attestation can show the image was built from a specific repository and commit using an approved workflow. The deployment gate must verify all three against policy.

## 2. Hashes and Digests: Checking Content Integrity

A hash is a one-way function that maps data of arbitrary length to a fixed-length string. In the software supply chain, a digest is commonly used to uniquely identify a file, package, container image, archive, or manifest.

Several important properties:

- **Determinism:** the same content and algorithm produce the same digest.
- **Preimage resistance:** given a digest, it is computationally infeasible to find another input that produces the same digest.
- **Collision resistance:** it is computationally infeasible to find two different inputs with the same digest.
- **Avalanche effect:** a small change in content typically alters the digest significantly.

SHA-256 and SHA-512 belong to the SHA-2 family and are commonly used for integrity digests. Do not use MD5 or SHA-1 as tamper-resistance mechanisms in new security workflows because they no longer meet modern collision-resistance requirements.

A hash is typically represented together with the algorithm name, for example sha256 followed by the hex digest. Keep both the algorithm and the digest; do not store only a hex string whose generation method is unclear.

### 2.1 How Does a Hash Detect Changes?

Suppose a pipeline creates `release.tar.gz` and computes its SHA-256. When the file is downloaded, the recipient recomputes SHA-256 over the exact received bytes and compares it with the reference digest.

- If the two digests match, the received content is identical to the content used to compute the reference digest, assuming the algorithm remains secure.
- If they differ, the file was modified, corrupted, or the two sides are hashing different content/representations.

A hash does not authenticate the origin of the reference digest itself. If an attacker can replace both the file and the checksum file, the comparison can still succeed. The digest must come from an independently trusted channel or statement, such as signed metadata or an authenticated registry API.

### 2.2 Common Pitfalls When Using Hashes

- Hashing a file before packaging but verifying the file after packaging.
- Using an image tag's mutable reference instead of a content-addressed digest.
- Hashing one manifest while deploying a different artifact.
- Omitting the algorithm and comparing only the hex string.
- Fetching the checksum from the same unauthenticated endpoint as the artifact.
- Canonicalizing or extracting content before hashing in a way that differs from the release process.
- Comparing an image manifest digest without understanding per-platform child manifests/layers.

The hash must be computed over the exact object that will be verified and deployed. For multi-architecture container images, understand both the index/manifest list digest and the per-platform manifest digests. For packages, verify the digest of the specific package file rather than relying only on name/version.

## 3. Digital Signatures: Authenticating Signing Origin and Protecting Integrity

A digital signature uses a key pair or corresponding signing mechanism to produce proof that data was signed with a private key. The verifier uses the public key or trust mechanism to validate the signature.

A basic flow:

1. The signer or signing system prepares the data to be signed, typically a message or digest.
2. The system uses the private key to generate the signature.
3. The artifact or statement is distributed along with the signature and necessary metadata.
4. The verifier retrieves the trusted public key or signing identity.
5. The verifier validates the signature over the exact content.
6. Policy checks whether the signer is authorized to sign that artifact in this context.

Digital signatures can protect files, container images, release manifests, SBOMs, or provenance statements. In modern signing systems, private keys should be kept in a KMS, HSM, or controlled signing service; the pipeline only receives permission to request signing under policy instead of exporting private keys to runners.

### 3.1 Valid Signature and Trusted Identity Are Two Separate Steps

A signature check can confirm that a signature is mathematically valid against a public key. However, the verifier must still answer:

- Who or which workload does the public key belong to?
- Is the key trusted by the organization for this artifact type?
- Is the key still valid or has it been revoked?
- Was the certificate or identity token valid at signing time?
- Is the signer permitted to sign this repository, branch, environment, or release?
- Is there a policy restricting the signed content and signing purpose?

If the public key is fetched from the same untrusted source as the artifact, an attacker can replace both. The trust root, certificate chain, identity provider, or key distribution must be independently managed and verified against policy.

### 3.2 A Signature Does Not Prove Software Is Safe

A malicious artifact can still carry a valid signature if the signing workflow or signing key is abused. A signature only binds data to a key/identity; it does not prove that code review was thorough, dependencies have no vulnerabilities, or the build environment was not compromised.

Therefore, it is necessary to restrict who/what is allowed to sign, control sources and workflows, separate signing jobs from untrusted builds, and only sign artifacts that have passed security gates.

## 4. Provenance: Describing Origin and Artifact Creation Process

Provenance is a structured statement describing where and how an artifact was created. In a build pipeline, provenance typically links the subject artifact to information about source, builder, invocation, and relevant parameters.

Common fields:

| Component | Meaning |
|---|---|
| Subject | Artifact or digest described by the provenance |
| Builder identity | System or workload that executed the build |
| Build type | Type of process/build definition used |
| Source | Repository, commit, ref, or source archive |
| Invocation | Parameters, trigger, workflow run, and build context |
| Dependencies/materials | Inputs affecting the build such as dependencies, base image, or toolchain |
| Metadata | Timestamps, run ID, builder version, and execution info |
| Signature/attestation | Mechanism authenticating the statement and issuing origin |

Provenance can be represented in standards or formats such as SLSA provenance and in-toto Statement. An attestation packages a statement together with authentication evidence for other parties to inspect. Field names and granularity depend on the schema version and issuing system.

Provenance is useful when needing to prove an artifact was built from a reviewed commit, by an organization-managed builder, in an authorized workflow, and with recorded inputs.

## 5. Distinguishing Provenance from SBOMs and Checksums

Three types of documents often accompany an artifact, but they do not replace one another:

- **Checksum/digest:** identifies the artifact's bytes.
- **SBOM:** lists software components and dependency relationships within a product or described scope.
- **Provenance:** describes how the artifact was created, along with the source and builder involved.

| Evidence | Can Answer | Cannot Answer by Itself |
|---|---|---|
| Digest | Does the file/image match the referenced content? | Which dependencies are inside? Who built it? |
| SBOM | Which components does the artifact declare or contain? | Where were components obtained and which workflow built them? |
| Provenance | Which source/builder/materials produced the artifact? | Is the artifact completely free of vulnerabilities? |
| Signature | Which identity/key signed the evidence? | Is the content accurate or safe? |

An SBOM can be signed and have its own provenance. Provenance can reference the digest of an SBOM or artifact. A mature pipeline links them using explicit digests and subjects to avoid confusion across files or versions.

## 6. Evidence Chain from Source to Deployment

A typical assurance flow:

~~~mermaid
flowchart TD
    A["Reviewed source repository and commit"] --> B["Approved workflow/build definition"]
    B --> C["Verified builder identity"]
    C --> D["Build with recorded dependencies/toolchain"]
    D --> E["Artifact and digest"]
    D --> F["Provenance statement"]
    E --> G["Sign artifact or attestation"]
    F --> G
    G --> H["Registry stores artifact and evidence"]
    H --> I["Deployment gate verifies digest, signer, provenance"]
    I --> J{"Policy satisfied?"}
    J -->|Yes| K["Deploy exact digest"]
    J -->|No| L["Deny and record audit"]
~~~

Crucially, deployment must use the exact artifact digest that was verified. If the gate checks a tag but deployment later pulls a tag that moved, the deployed artifact may differ from the verified artifact.

The evidence chain should preserve immutable identifiers end-to-end:

- Repository and commit SHA.
- Workflow run ID and workflow revision.
- Builder identity.
- Dependency snapshot or materials.
- Artifact digest.
- Signature/attestation identity.
- Deployment environment and release record.

When a field is missing or not guaranteed by the platform, policy must handle it explicitly: reject, require supplemental evidence, or apply a time-bound exception.

## 7. Trust Root and Builder Identity

The verifier needs to know which builders are trusted. A trust root can be a managed public key, certificate authority, workload identity provider, or signing service trust policy.

For CI/CD, builder identity should be bound to verifiable, hard-to-forge attributes:

- Exact platform/issuer.
- Organization and repository.
- Approved workflow or reusable workflow.
- Protected commit/ref or branch.
- Environment, if building or signing depends on approval.
- Managed builder service/account.
- Unique run ID or invocation ID.

Do not trust only a runner's display name or a string self-written into provenance by the workflow. If untrusted code can craft an arbitrary statement and sign it with an overly broad key, provenance no longer proves the actual builder.

Prefer provenance issued by a build service or control plane with its own identity, separate from build code. If a runner generates an attestation itself, bind the identity token to the repository/workflow/ref and ensure the signing service only accepts verified claims.

## 8. Policy-Based Verification of Signatures and Provenance

Verification must not stop at a "signature valid" message. The recipient needs to evaluate the contents against policy.

A verification policy can check:

1. The digest in the attestation matches the artifact under evaluation.
2. The signature or certificate chain is valid.
3. The signer identity is in the allowlist.
4. The issuer and audience are correct.
5. The repository and commit are within approved scope.
6. The workflow/build type matches release policy.
7. The builder identity belongs to a trusted system.
8. The source ref satisfies branch/tag protection.
9. Dependencies/materials comply with policy.
10. Provenance contains required fields and a supported schema.
11. The attestation has not been tampered with or replayed in the wrong context.
12. The artifact has not been revoked or flagged as non-deployable.

Conceptual logic example:

~~~text
ALLOW DEPLOY IF
  artifact.digest == verified_attestation.subject.digest
  AND signature.identity IN approved_builder_identities
  AND provenance.source.repository == approved_repository
  AND provenance.source.commit == reviewed_commit
  AND provenance.build.workflow == approved_release_workflow
  AND provenance.builder == trusted_builder
  AND environment == approved_target
ELSE DENY
~~~

This is an illustrative policy, not direct syntax for a specific provider. Fields must be mapped to the actual schema and verification system. Do not ignore missing fields just because a tool returns a generic success status.

## 9. Secure Artifact Signing Process

Signing keys are high-value assets. If a private key is extracted from a runner or a workflow can sign arbitrary content, an attacker can create artifacts carrying valid signatures.

Principles:

- Prefer KMS, HSM, or a signing service over storing long-lived private keys in a runner secret store.
- Grant signing permissions via short-lived workload identity.
- Restrict signers by repository, workflow, ref, and environment.
- Only allow signing digests of artifacts that have passed gates.
- Separate the build job and signing job; the signing job receives artifacts by digest and does not run scripts from source.
- Protect signing policy and trust roots from modification by regular workflows.
- Log audit records for every signing request, identity, digest, and outcome.
- Maintain key rotation, disablement, and suspected-compromise response procedures.
- Do not use the same key for development, staging, and production when trust separation is needed.
- Limit the ability to sign unrelated artifact types or namespaces.

The signing job should be as small and least-privileged as possible. It does not need compilers, package managers, or permission to modify source. It only needs to verify inputs and request the signing service to sign the exact digest under policy.

## 10. Long-Lived Key Signing vs. Short-Lived Identity Signing

Two models are common:

**Managed long-lived keys:** private keys are held inside a KMS/HSM or key-protection system. Workflows are authenticated and authorized to invoke signing operations. The advantage is explicit key control; it requires managing rotation, access policy, and audit.

**Short-lived identity/keyless signing:** a workload obtains an identity token from CI/OIDC, and the signing service verifies issuer/subject/audience and generates a signature or short-lived certificate. Evidence may be recorded in a transparency log depending on the system. The advantage is reducing the need to distribute long-lived private keys; it requires protecting trust policies and issuer claims.

Keyless does not mean no trust root is needed. The verifier must still trust the CA/issuer, verify certificate identity, and enforce workflow policy. If a trust policy accepts any workflow from an organization, an untrusted workflow can be granted a signing identity.

Regardless of the model, verify the signature over the exact digest and check the identity against an allowlist. Do not rely solely on the presence of a certificate or signature.

## 11. Preventing Attestation Tampering and Replay

Attestations must be bound to a specific artifact and context to prevent copying or misuse.

Controls:

- The subject in the statement must include the artifact's digest.
- Verify the signature over the exact payload/statement.
- Check issuer, audience, and identity.
- Bind source repository, commit, and workflow.
- Use run ID/invocation ID and timestamps to support traceability.
- Do not accept an attestation from another artifact solely because name or version matches.
- Do not use mutable tags as artifact identifiers.
- Check revocation status and current trust policy.
- Enforce validity periods or freshness if required by the process.
- Store evidence where artifact-producing jobs cannot arbitrarily modify it.

An older attestation may still have a valid signature while no longer meeting current policy, for example if the builder was revoked or the workflow was found compromised. Verifiers need to check the current status of the signer, builder, and artifact rather than verifying a signature once and caching the result indefinitely.

## 12. Reproducible Builds and Their Role in Verification

A reproducible build is the ability to generate identical output from the same source, toolchain, dependencies, and controlled build conditions. When two independent builders produce artifacts with the same digest, that serves as additional evidence that the output can be reproduced.

However:

- A non-reproducible build does not automatically mean an artifact is malicious; timestamps, paths, randomness, or metadata can alter output.
- A reproducible build does not by itself prove source or toolchain security.
- Two builders using the same compromised dependency or image can reproduce the same malicious artifact.
- Comparison requires normalizing environments and understanding non-deterministic output components.

Reproducibility complements provenance and signatures. Provenance states which builder created the artifact; reproducible builds help independently verify whether the output can be recreated from declared inputs. For critical systems, independent builders or rebuild verification can be used to raise assurance.

## 13. Verifying Provenance for Container Images

Container images are often referenced by human-readable tags, but tags can move. Deployments should use immutable digests and verify evidence for the exact digest.

Steps:

1. Pull or query the image by digest.
2. Verify the digest against registry metadata.
3. Check the image signature or attestation.
4. Verify the signer identity and trust policy.
5. Check that the provenance subject matches the image digest.
6. Verify source repository, commit, and workflow.
7. Check builder identity and build type.
8. Check SBOM, materials, and vulnerability policy.
9. Verify the image has not been revoked or blocklisted.
10. Deploy the exact verified digest, without re-resolving a mutable tag.

Illustrative command example with an image-signing tool:

~~~bash
cosign verify registry.example/team/service@sha256:IMAGE_DIGEST
~~~

This example only illustrates signature checking under the tool's trust configuration. In practice, you must supply or configure the exact certificate identity, issuer, and policy. A signature verification command does not by itself replace provenance, SBOM, or vulnerability policy checks.

## 14. Verifying Provenance for Packages and Binaries

For packages or binaries, determine the digest of the exact downloaded file and its corresponding build evidence.

Controls:

- Use full package coordinates: ecosystem, namespace, name, version, and registry.
- Verify checksums from trusted metadata or signatures.
- Check that the provenance subject matches the package digest.
- Verify the builder and source repository/commit.
- Inspect the dependency snapshot, toolchain, and build parameters.
- Check license and vulnerability policies.
- Do not trust only metadata self-declared inside the package archive.
- Store digests and attestations alongside the release record.

If a package manager provides integrity fields in a lockfile, use them to verify downloaded content. If a package is signed by the vendor, verify keys/certificates and trust chains independently. If provenance is issued, verify it binds to the exact digest rather than only matching name/version.

## 15. Provenance for Build Components and Dependencies

The final artifact does not depend only on direct source. Compilers, build plugins, base images, dependencies, and scripts can all affect the output.

Provenance should record important materials:

- Source repository, commit, and submodules.
- Lockfile and dependency graph.
- Base image and image digest.
- Compiler, linker, and build tool versions.
- Build plugins and action/workflow revisions.
- Build flags, target platform, and impactful configurations.
- Generated source or code generators.
- External materials downloaded during the build.
- Builder image or worker identity.

Not all systems capture every material completely. Identify which inputs are critical for the risk level and supplement metadata where missing. For builds that cannot capture all dependencies, lockfiles/SBOMs and builder image digests can provide supporting evidence.

A provenance statement that lists only repository and commit while omitting builder or dependencies may be insufficient for high-risk release policies.

## 16. Storing and Distributing Evidence

Signatures, provenance, and SBOMs should be stored alongside the artifact or in an evidence system queryable by digest.

Requirements:

- Artifacts and evidence have clear linking identifiers.
- Evidence cannot be modified or deleted by untrusted jobs.
- Retention matches product lifecycle and audit requirements.
- Queryable by artifact digest, repository, commit, workflow run, and release ID.
- Access control ensures only authorized principals can publish or modify evidence.
- Appropriate backups or recovery mechanisms exist.
- Audits cover upload, download, verify, revoke, and delete events.
- Do not store private keys or secrets inside provenance.

With transparency logs, understand what data is recorded, how inclusion proofs are checked, and how to handle signer/certificate revocation. Transparency logs aid detection and historical inspection, but do not by themselves decide whether an artifact is permitted to deploy.

## 17. Security Gates at Publish, Promote, and Deploy

Evidence checks should happen at risk decision points. Checks can occur when publishing an artifact, promoting across environments, and immediately before deploying.

| Control Point | Conditions to Verify |
|---|---|
| Build complete | Builder identity and workflow match; source/materials recorded |
| Sign/attest | Artifact digest matches; signing identity is authorized |
| Publish | Signature/provenance/SBOM attached to artifact; correct registry |
| Promote | Digest unchanged; evidence still satisfies policy |
| Deploy | Digest, signer, provenance, source, environment, and approval satisfy policy |
| Runtime audit | Running artifact matches approved digest |

If an artifact is promoted from staging to production, its digest should remain unchanged. Rebuilding in each environment creates a new artifact requiring new provenance/signatures. If policy mandates per-environment builds, explicitly record the relationship between source, build, and corresponding artifacts.

Gates should fail closed on mandatory conditions. If the verification system cannot reach the trust root or evidence store, there must be an explicit decision to halt or use an emergency exception. Never silently bypass checks just to keep deployments moving.

## 18. Revoking Signers, Builders, or Artifacts

Previously valid evidence can lose trust when a key, identity, builder, or source is compromised.

Scenarios to handle:

- Private signing key exposure.
- Overly broad misconfiguration of workload identity or OIDC trust policy.
- Compromised builder image or runner.
- Unauthorized modification of release workflow.
- Repository/maintainer account takeover.
- Artifact digest flagged as malicious.
- Revoked certificate or signing identity.
- Provenance generated by a builder that is no longer trusted.

Procedure:

1. Identify affected signers/builders/artifacts and the potentially impacted time window.
2. Block the signer or builder from generating new evidence.
3. Revoke keys/certificates or update trust policy.
4. Locate artifacts and attestations signed during the relevant window.
5. Assess affected releases and deployed environments.
6. Rebuild from verified source and builder.
7. Re-sign new artifacts with a valid identity.
8. Update blocklists or policies to block old artifacts.
9. Record audit logs and notify per internal procedures.

Do not delete old evidence merely because it was revoked. Retain evidence for investigation, while clearly marking its status as no longer acceptable for publish/deploy.

## 19. Testing Hash, Signature, and Provenance Mechanisms

Test both valid paths and rejection paths.

| Case | Expected Outcome |
|---|---|
| Unchanged artifact, accurate reference digest | Hash verification passes |
| One byte of artifact modified | Digest mismatch |
| Artifact and checksum replaced from untrusted source | Not treated as origin authentication; requires signature/trust channel |
| Valid signature from authorized signer | Signature verification passes |
| Valid signature from signer outside allowlist | Policy rejects |
| Tampered signature or digest mismatch | Verification fails |
| Provenance subject differs from artifact digest | Rejected |
| Source repository or commit outside allowlist | Rejected |
| Unapproved builder/workflow | Rejected |
| Provenance missing required fields | Rejected or routed to exception per policy |
| Attestation replayed for another artifact | Rejected due to subject mismatch |
| Revoked builder/signing identity | Evidence rejected under current trust policy |
| Artifact deployed using a tag that moved | Rejected; requires verified digest |

Use test artifacts and non-production keys/identities. Record the digest, signer identity, statement, policy version, and outcome. Do not test by exposing private keys or writing sensitive tokens to logs.

## 20. Auditing and Tracing Release Evidence

Audits should allow tracing backward from deployment to artifact, build run, source commit, and signer.

Fields to log:

- Artifact name, version, and digest.
- Repository, commit SHA, ref, and source revision.
- Workflow ID/revision, run ID, and trigger.
- Builder identity and build type.
- Materials/dependency snapshot or SBOM digest.
- Provenance/attestation digest and schema.
- Signer identity, issuer, certificate/key ID, and signing timestamp.
- Results of hash, signature, and provenance verification.
- Policy version, allow/deny decision, and rationale.
- Registry location, promotion record, and deployment environment.
- Approver or approval reference if applicable.

Do not write private keys, tokens, or raw secrets to audit logs. Verification logs should be stored where release or deploy jobs cannot arbitrarily alter them. Attach correlation IDs across CI runs, signing services, registries, and deployment controllers.

## 21. Common Mistakes

- **Treating hashes as signatures:** matching digests do not prove who created the artifact.
- **Fetching checksums from the same source as the file:** an attacker can replace both.
- **Checking only mathematical signature validity:** failing to verify signer identity and authorization.
- **Assuming signatures prove artifact safety:** signers or workflows can be abused.
- **Treating provenance as quality certification:** statements may lack materials or come from untrusted builders.
- **Not binding subject digest:** provenance may be mistakenly attached to another artifact.
- **Deploying by tag after verifying digest:** tags can move and point to different content.
- **Storing signing keys on runners:** increases the risk of private key theft.
- **Not separating build and signing:** untrusted build code can abuse signing permissions.
- **Not checking builder identity:** self-reported builder names in workflows are not sufficiently trustworthy.
- **Not updating trust policies after incidents:** revoked signers may still be accepted.
- **Not storing evidence with releases:** hinders investigation and origin verification later.

## 22. Completion Criteria for a Hash, Signature, and Provenance Verification Cycle

An artifact has sufficient evidence to proceed when:

1. The artifact is identified by digest over the exact content to be published/deployed.
2. The hash algorithm meets current policy.
3. The reference digest comes from an independently authenticated source or statement.
4. The signature is verified over the exact artifact or attestation payload.
5. Signer identity, issuer, and signing permissions are in the allowlist.
6. The provenance subject matches the artifact digest.
7. Source repository, commit, workflow, and builder satisfy policy.
8. Critical materials/toolchain are sufficiently recorded for the risk level.
9. SBOM and provenance are linked by digest if required by policy.
10. The artifact is published/promoted/deployed by immutable digest.
11. Security gates verify evidence at the right decision points.
12. Revocation procedures exist for signers, builders, and artifacts.
13. Audits link deployment to run, commit, digest, signer, and policy version.
14. Negative tests prove out-of-scope artifacts or evidence are rejected.

If one type of evidence is missing, explicitly state which question remains unanswered and what decision level can be made. Never treat a hash, signature, or provenance alone as comprehensive supply-chain proof.

## 23. Frameworks and Reference Documents

The following documents support designing hash, signature, and provenance controls:

- **NIST FIPS 180-4, Secure Hash Standard:** standard for SHA hash functions.
- **NIST FIPS 186-5, Digital Signature Standard:** digital signature algorithms and requirements.
- **RFC 8032, Edwards-Curve Digital Signature Algorithm (EdDSA):** EdDSA signatures.
- **RFC 7515, JSON Web Signature (JWS):** signature representation over JSON/web content.
- **in-toto Attestation Framework:** statements and attestations for software supply chains.
- **SLSA Provenance:** describing artifact origin and build process across assurance levels.
- **Sigstore documentation:** artifact signing and signing identity verification in software workflows.
- **DSSE (Dead Simple Signing Envelope):** envelope format for signing typed payloads.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** practices for developing and securing build processes.
- **NIST SP 800-161 Rev. 1:** cybersecurity supply chain risk management.

Field names, schemas, and verification commands depend on the specific tools and versions in use. Check current documentation, verify trust roots independently, and enforce policies based on digest, signer identity, and provenance. The goal is to prove that the released artifact is indeed the one created by an authorized builder and source, through an auditable process.
