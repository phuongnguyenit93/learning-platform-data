# Verifying Provenance, Integrity, and Package Signatures

Deployment artifacts such as container images, packages, binaries, or charts typically traverse multiple systems before reaching production: source repositories, CI runners, dependency registries, artifact registries, testing systems, and deployment tools. Without verifying where an artifact came from and whether it was altered, teams can inadvertently deploy a tampered package, a build from unapproved source, or output produced by an untrusted pipeline.

Three questions must be answered before deploying: **does the artifact match the exact content that was tested**, **who or which system built that artifact**, and **were the signatures/evidence issued by an identity the organization trusts**. Hashes, signatures, and provenance address different parts of these questions; they must be combined into a verification workflow backed by explicit policies.

## 1. Distinguishing integrity, authenticity, and provenance

Three properties are often checked together but are not identical:

- **Integrity:** whether the artifact's content remains byte-for-byte identical to the defined version. Cryptographic digests such as SHA-256 detect content modification.
- **Authenticity:** whether a signature was created by a trusted key or identity. Signature verification confirms the artifact was signed by the holder of the corresponding identity.
- **Provenance:** which source revision, builder, workflow, dependencies, and parameters produced the artifact. Provenance provides build-chain details to evaluate compliance with policy.

A matching hash alone does not prove who created the artifact. A valid signature does not prove the source is safe or that the pipeline was uncompromised. Provenance describes the build process, yet is trustworthy only when its issuing source and signature are verified. Evaluate all three properties rather than relying on a single signal.

## 2. Artifacts and immutable identifiers

An artifact is the output of a build or packaging process—such as a container image, executable, library, package, Helm chart, or deployment bundle. Each artifact requires a stable identifier so testing, signing, promotion, and deployment refer to the exact same content.

Common identifiers:

| Identifier | Example | Notes |
|---|---|---|
| Package name | `orders-api` | Identifies artifact type, not specific content |
| Version/tag | `2.5.0`, `release-candidate` | Tags can move if the registry allows overwriting |
| Digest | `sha256:...` | Identifies content via cryptographic hash; suitable for pinning artifacts |
| Build ID | `build-8421` | Links the artifact to a specific build run |
| Source revision | Commit SHA | Indicates the declared source input revision |
| Provenance reference | URI or attestation digest | References evidence about how the artifact was built |

For OCI images, deploy by digest instead of relying solely on mutable tags:

```text
registry.example.com/orders-api@sha256:0123...abcd
```

Tags remain useful for humans and release workflows, but pipelines must resolve tags to digests, store those digests in release records, and use the exact same digest across environments. If staging tested digest A, production must receive digest A—never re-pull a tag and accidentally deploy digest B.

## 3. What are hashes and checksums used for?

A cryptographic hash transforms arbitrary content into a fixed-length digest. Recomputing the hash of a received artifact and comparing it against a reference digest reveals content discrepancies.

Example using SHA-256:

```bash
sha256sum orders-api-2.5.0.tar.gz
```

Output resembles:

```text
0123456789abcdef...  orders-api-2.5.0.tar.gz
```

Basic verification process:

1. Obtain the artifact and reference digest from controlled sources.
2. Compute the digest of the received artifact using the same algorithm.
3. Compare the full digest without truncation before deciding.
4. Reject the artifact on mismatch; record source, timestamp, and check result.

Crucially, **the reference digest must come from a trusted source**. If an attacker replaces both the artifact and a checksum file stored alongside it in an unprotected location, the two values will still match. Hashes verify integrity relative to a trusted digest; they do not independently authenticate who published that digest.

## 4. What do digital signatures protect?

Digital signatures are created with a private key and verified with the corresponding public key. In artifact signing workflows, signers typically sign a digest or a statement bound to a digest rather than ambiguously signing a filename.

When verifying a signature, the system must check:

- The signature is mathematically valid for the content/digest under inspection.
- The certificate or public key belongs to a trusted identity.
- The signer identity is authorized to sign that artifact type and service.
- The signature binds to the expected digest, repository, environment, or policy scope.
- The certificate is valid and unrevoked under the trust model in use.
- Algorithms and key sizes meet organizational security standards.

A valid signature proves the content was signed by an identity possessing the corresponding key within the trust model's bounds. It does not prove the artifact is vulnerability-free, contains no malware, or was built cleanly. Signatures must therefore accompany provenance, tests, scans, and policy gates.

## 5. Provenance describes how an artifact was built

Provenance is evidence detailing the artifact creation process. Strong provenance traces an artifact back to a specific source and builder while capturing parameters and dependencies that affect the output.

Typical required fields:

- **Subject:** artifact and digest described by the provenance.
- **Source:** repository, commit/revision, and source reference details.
- **Builder:** system, workflow, or identity that executed the build.
- **Build definition:** pipeline/configuration revision or build definition.
- **Invocation:** parameters and execution context affecting the build.
- **Dependencies/materials:** base images, packages, source inputs, and key dependencies.
- **Timestamps:** start/end times or statement creation time.
- **Environment:** toolchain or build environment needed to assess reproducibility.

Provenance must link strictly to the artifact's digest. If provenance lists only `orders-api:2.5.0` without a digest, tags can shift and weaken the link between evidence and deployed content.

## 6. Attestations and evidence formats

An attestation is a structured statement issued by an actor describing a property or result associated with an artifact. For instance, provenance describes the build; an SBOM attestation lists software components; a scan attestation records security scan results; a test attestation records test suite outcomes.

Common formats and models in the supply chain ecosystem include:

- **in-toto Statement:** represents a subject and a predicate describing evidence.
- **SLSA provenance:** describes source and build process following the SLSA provenance structure.
- **DSSE:** wraps and signs attestation payloads in a verifiable envelope.
- **OCI artifacts/manifests:** store signatures or attestations associated with images in registries where supported by tooling.

An attestation requires verifying both its content and its issuing identity. Reading an arbitrary JSON provenance file is insufficient; an attacker can craft arbitrary JSON. Verify the signature/envelope, subject digest, and builder/source policy before trusting claims inside the statement.

## 7. Linking source, build, and artifact via digest

The chain of custody should establish verifiable links:

```mermaid
flowchart TD
    A[Source repository and commit] --> B[Build workflow and builder identity]
    B --> C[Artifact and digest]
    B --> D[Provenance attestation]
    C --> E[Signature bound to digest]
    D --> F[Sign attestation]
    E --> G[Verification policy]
    F --> G
    G --> H[Tests, scans, and release gate]
    H --> I[Promote same digest across environments]
    I --> J[Deploy production]
```

Release records should retain the source revision, build execution ID, artifact digest, provenance reference, signature/signer identity, and policy verification results. During an incident, teams can trace a running digest directly back to the commit and build that produced it.

Never rebuild a separate new artifact for production when the goal is promoting the exact tested artifact. Rebuilding from the same source does not guarantee identical bytes if dependencies, timestamps, base images, compilers, or build environments have changed.

## 8. Signing workflow in CI/CD

Signing should be a controlled pipeline step. Signers may sign an artifact only after mandatory build and verification conditions succeed.

Reference workflow:

1. Check out the designated source revision.
2. Build the artifact in a managed builder with a clear identity.
3. Compute the digest and publish the artifact to a controlled registry.
4. Run tests, vulnerability scans, license/policy checks, and required gates against that exact digest.
5. Generate provenance and required attestations, binding the subject to the digest.
6. Sign the artifact digest and attestations using an authorized identity.
7. Store signatures, attestations, check results, and metadata in the registry/evidence store.
8. Prior to deployment, re-verify signatures, signer, provenance, and policy on the target digest.
9. Promote the identical digest to subsequent environments without altering content between stages.

Signing privileges must not be granted indiscriminately to every job in a repository. Restrict workflows, branches/tags, builder identities, environments, and key access according to least privilege.

## 9. Example: signing and verifying an OCI image

With tooling supporting Sigstore Cosign, you can sign an image referenced by digest and verify its signature before deployment. Example using separately managed public/private keys:

```bash
# Sign image by digest
cosign sign --key cosign.key registry.example.com/orders-api@sha256:0123...abcd

# Verify using trusted public key
cosign verify --key cosign.pub registry.example.com/orders-api@sha256:0123...abcd
```

This is an illustrative syntax example; verify your Cosign version, registry configuration, and key management procedures. Private key files must never reside in repositories, artifacts, or logs. With keyless models, tools use workload/OIDC identities and short-lived certificates; policies must then verify the exact signer issuer and identity, not merely the presence of any signature.

For package managers or custom package formats, workflows may use detached signatures, signed metadata, or signed repository metadata. Use the package ecosystem's standard verification mechanism with properly configured trust roots; never substitute a checksum fetched from the same untrusted source.

## 10. Verifying the signer and issuing identity

A signature is useful only when the signer identity is tied to specific release permissions. Policies should define who or which workload may sign artifacts for a service, from which repository, branch/tag, and workflow.

For certificate-based signatures, verify:

- Issuer or certificate authority belongs to the configured trust root.
- Subject/SAN or workload identity matches the expected CI identity.
- Repository, workflow, branch, tag, or environment claims comply with policy.
- Certificate is valid under verification rules and associated timestamps.
- Signature references the exact artifact digest.

For static public-key signatures, retrieve public keys from a managed trusted store with an owner, versioning, and rotation process. Never fetch a public key bundled next to the artifact from an unauthenticated location and treat it as a trust anchor.

## 11. Managing signing keys and workload identities

Signing keys are high-value assets because anyone controlling a key can produce valid-looking signatures. Protect private keys and restrict their usage.

Core principles:

- Store private keys in a controlled KMS, HSM, or secret manager; restrict export where supported.
- Separate build, signing, and deployment permissions when risk warrants it.
- Use short-lived workload identities / keyless OIDC where appropriate to minimize long-lived private keys.
- Grant signing rights only to authenticated workflows and repositories.
- Audit signing operations, policy changes, key creation, and key revocation.
- Maintain rotation, backup/restore, and compromise revocation procedures.
- Never write private keys, tokens, or credentials to logs, build caches, or artifacts.

Keyless signing does not eliminate trust requirements. Verifiers must still trust the issuer, inspect identity claims, and enforce workflow policies. If a pipeline is hijacked while retaining a valid identity, an attacker may attempt to misuse granted signing rights; therefore, protect source, runners, and pipeline definitions.

## 12. SBOMs and dependency evidence

A Software Bill of Materials (SBOM) inventories software components present in an artifact or used during build, depending on tool scope. SBOMs support tracking dependencies, versions, licenses, and matching against vulnerability advisories.

An SBOM should be bound to a specific artifact digest and can be issued as a signed attestation. If an SBOM is attached only to a mutable name/version, it becomes unclear which exact image it describes.

An SBOM does not prove an artifact is safe. It may omit components, miss runtime-loaded dependencies, or become stale after build changes. Verify generation source, format, scope, and timestamp. When a new vulnerability is disclosed, digests and SBOMs help pinpoint affected artifacts and deployments.

## 13. Reproducible builds and builder trust

Reproducible builds are the ability to recreate byte-for-byte identical artifacts from identical inputs and deterministic processes. They allow independent verification of published artifacts, though they are not always easy to achieve.

Factors affecting reproducibility:

- Pinning dependencies by version and digest instead of pulling floating latest versions.
- Explicitly specifying base images, compilers, build tools, and plugins.
- Avoiding unstable environment inputs such as random timestamps or unpinned network downloads.
- Controlling locale, timezone, file ordering, and build-affecting environment variables.
- Tracking build scripts and pipeline definitions with clear revisions.

Provenance identifies the builder and inputs; reproducible builds add independent output verification. A build may have strong provenance without being reproducible; conversely, reproducible artifacts still require verifying source, builder, and policies.

## 14. Pre-deployment verification policies

Do not simply run a generic signature check and accept any signer. Deployment gates need policies with explicit conditions.

A policy may require:

- Artifact digest pinned in the release manifest.
- Valid signature from an authorized CI signer identity for that service.
- Provenance whose subject digest matches the artifact being deployed.
- Source repository and revision from permitted origins.
- Builder/workflow on the trusted allowlist.
- Build/test/scan attestations with passing results and current policy versions.
- Presence of an SBOM if required by workload type or policy.
- Artifact not marked revoked or blocked in inventory/security policy.
- Evidence is sufficiently fresh and unaltered since issuance.

Conceptual policy example:

```yaml
verificationPolicy:
  artifact:
    requireDigest: true
    allowedRegistry: registry.example.com
  signature:
    required: true
    allowedSigner: ci://trusted/orders-api/release
  provenance:
    required: true
    allowedSource: https://git.example.com/platform/orders-api
    allowedBranch: main
    allowedBuilder: ci://production-builders/standard
  attestations:
    requireTests: true
    requireVulnerabilityScan: true
    requireSBOM: true
  onFailure: deny
```

This is an illustrative policy, not a standard product schema. In real systems, check the policy engine's syntax, semantics, identity verification, and evidence sources. Never assume a YAML field is enforced unless the deployment tooling actually evaluates it.

## 15. Checking provenance and signatures in admission/deployment gates

Verification must occur at the point an artifact enters the target environment, not only inside the build pipeline. If someone can bypass CI and directly deploy another image, build-stage checks alone are insufficient.

Policy enforcement points may include:

- Release pipeline before granting deployment permissions.
- Deployment controller before applying manifests.
- Kubernetes admission controller or policy engine before workload creation.
- Artifact registry policy on pull or promotion.
- Runtime security controls at workload startup, where supported.

Admission gates should reject artifacts lacking digests, having invalid signatures, signed by unauthorized signers, or failing provenance policies. Log clear denial reasons so operators know whether to fix trust configuration or the artifact. There must be no production deployment path bypassing gates without a controlled, audited exception process.

## 16. Rotation, revocation, and handling untrusted signatures

Signing keys or workload identities may be exposed, revoked, or changed by policy. You need a workflow to transition trust from old keys to new ones without breaking verification of valid artifacts.

A rotation process may include:

1. Create a new key or identity in the trust system.
2. Update the signer to issue new signatures using the new identity.
3. Update verifier policies to accept the new key; if needed, retain the old key during a bounded transition period.
4. Test signing and verifying a new artifact under the updated policy.
5. Stop issuing signatures with the old key.
6. Revoke or remove the old key from the trust store after evaluating artifacts still requiring verification.
7. Audit the timestamp, scope, and reason for rotation.

If key compromise is suspected, treat it as a security incident: revoke signing rights, identify the timeframe and potentially affected artifacts, inspect audit logs, re-sign valid artifacts with a new identity if appropriate, and block unverified artifacts. Never blindly trust older signatures merely because their timestamps predate discovery; evaluate the system's timestamp model, transparency logs, and revocation evidence.

## 17. Handling verification failures

When verification fails, do not ignore warnings just to ship a release. First classify the failure:

| Error | Possible cause | Remediation |
|---|---|---|
| Digest mismatch | Artifact tampered, corrupted download, or manifest references wrong hash | Reject artifact, re-fetch from trusted source, and investigate discrepancy |
| Signature missing | Unsigned, signature not published, or registry omitted it | Check signing step and signature storage; never bypass policy |
| Invalid signature | Content does not match signature, corrupted signature, or wrong algorithm/key | Check exact digest, signer, and trust configuration |
| Unknown signer | Verifier does not trust public key/issuer or identity not allowlisted | Verify identity via trusted source and update policy per process |
| Provenance subject mismatch | Attestation describes a different digest than the artifact being deployed | Generate/collect provenance for the exact artifact; never manually edit claims |
| Untrusted builder/source | Built from disallowed repository, branch, or workflow | Inspect source and builder; rebuild in trusted environment if needed |
| Expired/revoked certificate | Certificate expired or was revoked | Evaluate timestamp/trust policy, rotation, and revocation status |
| Missing attestation | Build/test/scan step failed to produce or publish evidence | Supply verifiable evidence from a valid run; never fabricate results |

If an artifact's provenance cannot be verified, the safe choice is keeping it out of production until trustworthy evidence exists. Rebuilding from approved source inside a trusted builder can restore integrity, though it produces a new digest requiring all gates to re-run.

## 18. Example: promoting the same image from staging to production

Suppose the pipeline builds `orders-api` from commit `a1b2c3d`, publishes image digest `sha256:0123...abcd`, generates provenance, and signs the image. Staging deploys that exact digest and tests pass.

When promoting to production:

1. The release manifest references digest `sha256:0123...abcd`.
2. The deployment gate fetches metadata and signatures matching that digest.
3. The verifier confirms the signature belongs to an authorized CI signer.
4. The verifier checks that provenance has a matching subject digest and source revision `a1b2c3d` from an allowed repository.
5. Policy verifies mandatory test/scan attestations and finding statuses.
6. Once all gates pass, the exact digest tested on staging is deployed.
7. The deployment record stores the digest, provenance reference, signer identity, and verification outcome.

If the production manifest lists only tag `2.5.0` and the tag has moved to another digest, the pipeline must re-resolve and verify the new digest. Never reuse test results from an old digest for a new digest simply because they share a tag name.

## 19. Provenance and package signature verification checklist

**Identifiers and integrity**

- [ ] Artifacts carry immutable identifiers and digests.
- [ ] Release manifests pin the exact digest to be deployed.
- [ ] Digests are recomputed or verified by trusted registries/tools.
- [ ] Releases do not rely solely on mutable tags or checksums fetched from untrusted sources.

**Signatures and signers**

- [ ] Artifacts or related statements are signed per policy.
- [ ] Signatures verify against the exact digest.
- [ ] Public keys/issuers come from a trusted store.
- [ ] Signer identities are constrained by service, repository, workflow, and environment.
- [ ] Private keys are protected in KMS/HSM/secret manager or use appropriate workload identities.
- [ ] Rotation, revocation, and auditing processes exist.

**Provenance and attestations**

- [ ] Provenance subject matches the artifact digest.
- [ ] Source repository/revision and builder identity are verified.
- [ ] Build definitions, toolchains, and key dependencies are recorded.
- [ ] Test, scan, and SBOM attestations are evaluated per policy.
- [ ] Attestations are signed or otherwise authenticated at issuance.

**Deployment gates and evidence**

- [ ] Verification executes prior to deployment with no uncontrolled bypasses.
- [ ] Staging and production use identical artifact digests during promotion.
- [ ] Verification failures halt the pipeline per policy.
- [ ] Release records store digest, signer, provenance, policy outcome, and deployment ID.
- [ ] Procedures exist for handling artifacts lacking evidence or untrusted signers.

## 20. Common mistakes

- **Treating checksums as signatures:** matching hashes do not authenticate who issued the digest.
- **Trusting signatures without checking the signer:** signatures from unauthorized identities must be rejected.
- **Signing tags instead of immutable content:** tags can point to different artifacts after signing.
- **Checking only signature existence:** failing to verify whether the signature binds to the exact digest or authorized signer.
- **Treating provenance as self-authenticating:** unsigned provenance or unverified identities can be forged.
- **Rebuilding in production:** artifacts can differ from tested builds even from identical source revisions.
- **Granting signing rights to all workflows:** a compromised pipeline can sign malicious artifacts with a valid identity.
- **Storing private keys in repositories or logs:** leaks the ability to forge artifact signatures.
- **Treating SBOMs as safety certifications:** SBOMs only describe components within their collection scope.
- **Bypassing verification failures to ship:** defeats the purpose of policy gates.
- **Not verifying the running artifact:** release records may show the expected tag while actual workloads pull a different digest.

Provenance, integrity, and package signature checks must operate on the exact digest being deployed. Hashes detect tampering, signatures authenticate signers under a trust model, and provenance documents how artifacts were produced. When evidence is linked, verified against policies, and stored alongside release records, teams can safely promote a single artifact across environments and reject packages lacking verifiable trusted origins.
