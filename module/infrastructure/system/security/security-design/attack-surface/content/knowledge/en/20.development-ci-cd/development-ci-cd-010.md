# Signing keys

A signing key is a cryptographic key used to generate digital signatures for objects such as commits, release tags, software packages, container images, build artifacts, or release metadata. In a public-key model, the private key performs the signing operation; the corresponding public key is used to verify the signature. Signatures allow recipients to check whether content was altered after signing and which signer identity owns the key that produced the signature.

In development and CI/CD workflows, signing keys establish a trust boundary between source code, build systems, artifact repositories, and deployment environments. A signed artifact is not automatically safe: a signature has value only when the organization trusts the right key, the right signer identity, the right build process, and the right verification policy. If a pipeline is compromised or a private key leaks, attackers can sign malicious artifacts that look like legitimate releases.

Signing key management must span the full lifecycle: defining what must be signed, generating and protecting keys, restricting principals allowed to sign, binding signatures to provenance, verifying before deployment, rotating and revoking keys, retaining evidence, and responding to key compromise. This lesson focuses on signing keys across source control, build pipelines, package registries, container registries, and release processes.

## 1. Signing keys and digital signatures

In an asymmetric signature system, a mathematically linked key pair is generated:

- **Private signing key:** kept secret, used to create signatures.
- **Public verification key:** distributed to verifiers to validate signatures.
- **Digital signature:** output of signing over data or a digest of data.
- **Key identity:** identifier or certificate binding a public key to a subject.
- **Trust policy:** rules specifying which keys or signers are accepted.

A simple flow:

~~~mermaid
flowchart LR
    A[Artifact bytes] --> H[Cryptographic digest]
    H --> S[Private signing key]
    S --> G[Digital signature]
    A --> V[Verifier]
    G --> V
    P[Trusted public key / identity] --> V
    V --> R[Valid or rejected]
~~~

The verifier computes the artifact's digest, checks the signature using the public key, and evaluates the signer identity against the trust policy. If the artifact changes by even a single byte, the digest differs and the signature no longer verifies for the new content.

Digital signatures do not encrypt content. Anyone authorized to read the artifact can still read its contents. Signatures also do not prove the artifact is free of vulnerabilities, contains no malware, or was built from good source; they prove a cryptographic relationship between the verified data and the signing key.

## 2. Distinguishing signing keys from encryption keys and TLS keys

Key types serve distinct purposes. Misusing a key or reusing one key for multiple purposes increases impact upon key compromise.

| Key type | Purpose | Primary operations |
|---|---|---|
| Signing key | Authenticate origin and integrity | Sign / verify |
| Encryption key | Protect data confidentiality | Encrypt / decrypt |
| TLS private key | Authenticate endpoints in TLS | Handshake / certificate proof |
| SSH host/user key | Authenticate servers or users | Challenge-response / signature |
| Package repository key | Verify repository metadata or packages | Sign / verify |
| KMS wrapping key | Protect other key material | Wrap / unwrap |

A single key might support multiple algorithms or API operations, yet policies should separate by purpose. Never use a web server's TLS private key to sign releases without suitable design, certificates, and key usage. Never use encryption keys as signing keys.

For X.509 certificates, verify Key Usage and Extended Key Usage. Code-signing certificates must be issued specifically for that purpose, with clear trust chains and revocation policies.

## 3. Signing in the software supply chain

An artifact traverses multiple steps and systems before reaching production:

~~~mermaid
flowchart TD
    C[Source commit and tag] --> R[Review and protected branch]
    R --> B[Isolated build pipeline]
    B --> A[Artifact and image]
    B --> P[Build provenance and SBOM]
    A --> D[Digest]
    D --> S[Signing service]
    P --> S
    S --> G[Signature and attestations]
    G --> N[Package / container registry]
    N --> V[Deployment verification]
    V --> K[Production deployment]
~~~

Objects commonly signed or attested:

- Git commits or release tags.
- Source archives or source bundles.
- Binaries, installers, and packages.
- Container images by digest.
- Helm charts or deployment bundles.
- Firmware or mobile application packages.
- Release manifests and checksum manifests.
- Build provenance, SBOMs, or security attestations.
- Repository or update channel metadata.

Catalog precisely which objects are signed, at which stage, by which key or identity, and by whom they are verified. Signing a separate checksum file without binding that checksum to the deployed artifact does not establish a complete chain of trust.

## 4. Threat model for signing keys

Signing keys are assets that can allow attackers to forge release origins. Consider both key theft and abuse of legitimate signing privileges.

Scenarios:

- Private keys stored in repositories, CI variables, or images.
- Compromised runners reading key material.
- Pipelines from untrusted pull requests invoking production signers.
- Principals holding sign permissions across too many repositories or artifacts.
- Attackers altering workflows to sign different artifacts.
- Release tags edited or created by unauthorized individuals.
- Signing services accepting arbitrary digests or metadata supplied by callers.
- Public keys or trust policies substituted to accept forged signatures.
- Keys deleted or revoked, preventing verification of older releases.
- Expired certificates mishandled by verifiers regarding timestamps.
- Builds compromised prior to signing, producing malicious artifacts with valid signatures.
- Signing operation audit logs disabled or tampered with.
- Key rotation desynchronized across signers, registries, and deployment verifiers.

Threat models must distinguish key compromise, signer identity compromise, build environment compromise, and trust policy compromise. Each scenario demands different detection and remediation controls.

## 5. Inventorying signing keys and signed objects

You cannot protect keys without knowing which keys exist, where they are used, and who owns them.

Inventories should include:

| Field | Content |
|---|---|
| Key ID | Unique identifier, never the private key |
| Key purpose | Commit, package, image, release, firmware, or attestation |
| Algorithm | Algorithm and parameters per baseline |
| Key type | HSM, KMS, file-based, token, or keyless identity |
| Public key / certificate | Reference to public material |
| Signer identity | Principals or workloads permitted to sign |
| Key owner | Engineering team and business owner |
| Key custody | KMS, HSM, vault, or protective device |
| Scope | Repositories, projects, registries, environments |
| Trust policy | Verifiers and acceptance conditions |
| Created / expiry | Creation date and expiration if applicable |
| Rotation / revocation | Plan and current status |
| Audit source | KMS, signer, and pipeline logs |
| Dependencies | Build workflows, registries, and deployment gates |

Inventories never store private keys, passphrases, recovery codes, or tokens. Use key IDs, certificate fingerprints, and secret references. Include legacy keys still needed to verify historical artifacts.

## 6. Classifying signing keys by scope

Not every signing key requires identical protection. Control strength should reflect the impact of key abuse.

| Category | Examples | Impact level |
|---|---|---|
| Developer commit key | Signs personal commits or tags | Can forge a single developer's changes |
| CI build key | Signs artifacts from one pipeline | Can release a service's artifacts |
| Release key | Signs production packages or releases | Can forge official releases |
| Organization root key | Signs or endorses top-level trust metadata | Can impact numerous projects |
| Firmware / update key | Signs firmware or device updates | Can impact deployed devices |
| Attestation key | Signs provenance or security attestations | Can forge build evidence |
| Test key | Signs non-production artifacts | Trusted only in test environments |

Separate keys by environment and trust level. Never use test keys to sign production. Never share a single organization key across every repository if signers can be scoped per project or release domain.

## 7. Selecting a key management model

Three common models exist:

**File-based keys:** private keys are stored in encrypted or passphrase-protected files. Simple to deploy, yet key material can be copied onto runners or user machines.

**KMS/HSM-backed keys:** private keys stay inside a key management service or hardware device; pipelines request the service to perform signing without exporting raw private keys. Requires configuring IAM, key policies, and audits.

**Keyless signing:** pipelines use short-lived workload identities to obtain ephemeral certificates or signing authority; signatures bind to identity claims and evidence in transparency logs where supported. This reduces distributing long-lived keys, while depending on identity providers, issuers, and trust policies.

Every model still requires protecting signer identities and verifying build origins. No model is automatically safe if a pipeline can request signing for arbitrary digests.

## 8. Generating signing keys securely

Key generation must occur in approved environments and workflows. Never generate production keys on shared runners or unmanaged machines.

Principles:

- Use platform-supported cryptographic random generators.
- Select algorithms, key sizes, and curves compliant with current organizational and platform standards.
- Avoid deprecated algorithms or parameters such as MD5 or SHA-1 for new signatures.
- Generate keys inside KMS/HSM when high protection is required.
- Set explicit key usage and purpose.
- Assign owners, key IDs, creation dates, and rotation policies.
- Export public keys or certificate chains for distribution.
- Record fingerprints via trusted channels.
- Restrict who can create, disable, rotate, or destroy keys.
- Test backups/recovery per policy without unauthorized private key export.

Never invent custom signing algorithms or signature formats. Use maintained, platform-supported implementations and libraries.

## 9. Protecting private keys with KMS or HSM

KMS/HSMs restrict direct access to key material. Pipelines can be granted permission to invoke sign operations over digests while private keys never leave the protected boundary.

Configure:

- Key policies allowing only specific principals to perform signing.
- Separation of sign permissions from administer, disable, or delete permissions.
- Key scoping by environment, project, and release workflow.
- No decrypt/export permissions if the signer does not need them.
- Private endpoints or network restrictions where supported.
- Audit logging for sign, verify, policy change, and key lifecycle events.
- Alerts when new principals invoke sign or request volume spikes unusually.
- Protection for administrative accounts and recovery processes.
- Verification of service quotas, latency, and availability.
- Contingency plans if KMS/HSM is unavailable during release windows.

KMS/HSMs do not stop a valid yet compromised pipeline from requesting signatures on malicious artifacts. Bind sign permissions to workflow identities, release contexts, and signer service policies.

## 10. Separating signing permissions from key administration

A single principal should not by default sign artifacts, edit policies, export keys, delete keys, and tamper with audits.

Separate permissions:

- **key:sign:** execute signing within permitted scope.
- **key:verify:** verify signatures if needed.
- **key:read-public:** read public keys or certificates.
- **key:rotate:** initialize new keys or switch versions.
- **key:disable:** temporarily suspend keys.
- **key:revoke:** revoke per procedure.
- **key:admin:** edit policies or configurations.
- **key:destroy:** destroy key material when eligible.

Separate key owners, policy change approvers, and workload signers. For high-impact release keys, enforce dual control for rotation, revocation, or destruction. Never grant key administration permissions to build runners.

## 11. Workload identities and CI/CD signing permissions

Pipelines must prove workflow identity before signers grant access. Prefer workload identities or OIDC federation with short-lived tokens over storing long-lived access keys.

Trust policies should verify appropriate claims:

- Issuer and audience.
- Repository or project identity.
- Protected branch or tag.
- Workflow file or workflow identity.
- Approved environment.
- Pipeline trigger event type.
- Runner group or execution environment.
- Release approval and commit reference.

Do not check repository name alone. Attackers can modify workflows inside repositories or run workflows from forks. Bind signers to reviewed workflows, protected refs, and specific environments.

Conceptual policy example:

~~~yaml
signingPolicy:
  issuer: trusted-oidc-provider
  audience: production-signing-service
  repository: org/service-a
  ref: refs/tags/v*
  workflow: .ci/release.yml
  environment: production
  allowedOperation: sign-artifact-digest
~~~

This is an illustrative model, not a specific vendor's schema. Implement using actual claims and policies supported by your platform.

## 12. Keyless signing and short-lived certificates

Keyless signing typically generates an ephemeral key pair inside a workflow, uses workload identity to obtain a short-lived certificate, and signs the artifact. The ephemeral private key is held only as long as needed and discarded; signatures and certificates may be recorded in transparency logs.

Controls required:

- Trusted, tightly configured OIDC issuer.
- Audience dedicated to the signer.
- Subject claims bound to repository, workflow, and ref.
- Short certificate lifetimes.
- Transparency logs or equivalent evidence.
- Verifiers checking identity claims, issuers, and timestamps.
- Rejection of arbitrary certificates from the same issuer.
- Production workflows bound to protected branches/tags.
- Policy verification whenever issuers or workflow identities change.

Keyless does not mean no keys exist. It replaces long-lived keys with ephemeral keys and relies on identity issuance trust. If OIDC tokens or workflows are hijacked, attackers can still obtain certificates and sign.

## 13. Protecting pipelines holding signing permissions

The signing stage is a sensitive point in CI/CD. If untrusted pull requests can reach the signer, attackers can use the pipeline to sign artifacts or digests they control.

Principles:

- Never grant production signing permissions to pipelines executing code from forks or untrusted pull requests.
- Separate build/test stages from release/sign stages.
- Sign only after reviews, tests, and policy gates pass.
- Use protected branches and protected release tags.
- Protect workflow definitions as privileged code.
- Use dedicated or ephemeral runners for releases.
- Restrict network egress and tools on signing runners.
- Do not run untrusted scripts inside the same job after signing credentials are issued.
- Use digest-pinned artifact handoffs between build and sign stages.
- Prevent pipelines from passing arbitrary digests unrelated to the build run.
- Restrict durations and signer invocation counts.
- Log workflow run, commit, builder identity, and artifact digest.

A secure workflow typically creates the artifact in a build job, stores it immutably by digest, and has a release signer verify provenance before signing that digest. The signer does not need to execute application source code.

## 14. Signing commits and release tags

Commit signing verifies commits were signed by trusted keys or identities. Tag signing authenticates release milestones created by authorized personnel or workflows.

Controls needed:

- Developer keys bound to verified identities.
- Public key fingerprints registered via trusted channels.
- Private developer keys protected on managed devices.
- Commit signature verification enabled in repository policies where appropriate.
- Protected branches requiring independent reviews.
- Release tags protected against arbitrary edits or force-updates.
- Tag signers possessing appropriate release authority.
- Bot identities not sharing keys across projects.
- Revocation and replacement workflows for lost or compromised keys.

Commit signatures do not replace code review, branch protection, testing, or dependency checks. A developer with a valid key can still sign malicious code if their account or workstation is compromised.

## 15. Signing binaries, packages, and container images

Artifacts should be signed after building and packaging complete. Signatures must bind to the digest of the exact distributed bytes.

Considerations:

- Sign the final artifact, never an intermediate file subsequently modified.
- Use strong digests and immutable artifact identifiers.
- For container images, verify by digest rather than solely by mutable tags.
- Sign package metadata or manifests per ecosystem format.
- Store signatures and artifacts in integrity-protected registries or storage.
- Verify signatures after downloading artifacts.
- Prevent registries from rewriting artifacts without updating signatures.
- Bind signatures to repository, version, and release channel.
- Maintain procedures for signed yet revoked packages.
- Verify all platform/architecture variants are signed.

Tags like `latest` or `stable` can change. Deployments should pin digests and verify the exact digest before execution.

## 16. Signing provenance and build attestations

An artifact signature shows a key or identity signed the artifact. Provenance attestations describe how the artifact was produced: source, builder, workflow, dependencies, parameters, and timestamps.

Provenance should state:

- Subject artifact and digest.
- Source repository and commit.
- Build workflow and builder identity.
- Build parameters and dependency references.
- Build start/end timestamps.
- Environment or runner class.
- Required policy check results.
- SBOM and other attestation references.

Provenance must be signed or protected with appropriate integrity mechanisms. Verifiers must check both signatures and provenance contents per policy. Provenance signed by an untrusted builder offers no assurance of build origin.

Do not confuse provenance with artifact signatures. The two pieces of evidence complement one another: signatures bind digests to signers; provenance describes the process producing those digests.

## 17. SBOMs and related attestations

SBOMs describe software components inside an artifact. SBOMs can be signed or have attestations issued linking the SBOM to the artifact's digest.

Requirements:

- Generate SBOMs from actual artifacts or trusted build evidence.
- Link SBOMs to exact artifact digests.
- Sign or attest SBOMs using controlled signers.
- Record generating tools and versions.
- Verify signatures and subject digests.
- Track versions, dependencies, and licenses.
- Update SBOMs when artifacts are rebuilt.
- Do not reuse old SBOMs for new artifacts merely because displayed versions match.

A valid signature does not prove an SBOM is complete or accurate. Inspect tools, data sources, and SBOM generation workflows.

## 18. Trust roots, public key distribution, and verifier policies

Signatures are meaningful only when verifiers know which public keys are trusted and within what scope.

Ways to distribute public material:

- Certificate chains from organization-trusted CAs.
- Public key fingerprints via independent administrative channels.
- Trust bundles managed via configuration-as-code.
- Repository metadata signed by root keys.
- Transparency logs and identity claims under keyless models.

Trust policies must specify:

- Trusted issuers or root certificates.
- Allowed signer identities and subjects.
- Repositories, workflows, branches/tags, and environments.
- Artifact types and destinations.
- Algorithms and key usages.
- Validity periods and timestamp requirements.
- Revocation behavior.
- Transparency log requirements.
- Provenance predicates and builder identities.
- Exceptions and owners.

Never download a public key from the same untrusted location as the artifact and immediately trust that key. Attackers can swap both the artifact and public key to forge a consistent pair.

## 19. Verifying signatures prior to deployment

Verification must occur at the boundary where artifacts are accepted or deployed, not solely on developer machines.

A deployment gate should check:

1. Artifact digest matches the object being deployed.
2. Signature verifies against pinned trust roots.
3. Signer identity matches the repository, workflow, and release environment.
4. Certificates were valid at signing time or carry valid trusted timestamps.
5. Signature is not revoked per policy.
6. Transparency proofs are valid where required.
7. Provenance points to permitted source commits and builders.
8. Artifact resides in an accepted release channel.
9. SBOMs or security attestations satisfy policy where mandatory.
10. Digests remain pinned through deployment.

Conceptual policy example:

~~~yaml
verificationPolicy:
  requireSignature: true
  trustedSigner: release-workflow-service-a
  sourceRepository: org/service-a
  allowedRef: refs/tags/v*
  requireProvenance: true
  requireTransparencyProof: true
  deployByDigest: true
  onFailure: reject
~~~

This is a conceptual example. Verifiers must enforce policies server-side or at admission/deployment gates; never rely on checkboxes or self-declared information from pipeline callers.

## 20. Preventing artifact substitution after signing

A common failure is verifying one artifact and deploying another due to mutable tags or re-fetching from registries.

Controls:

- Compute digests immediately after building.
- Sign that exact digest.
- Store digests in release manifests.
- Verifiers validate signatures and subject digests.
- Deployments fetch artifacts using immutable digests.
- Do not re-resolve tags post-verification.
- Record actual digests in deployment records.
- Verify registry mirrors or proxies do not alter contents.
- If artifacts are repackaged, compute new digests and re-sign.
- Monitor tag mutations and registry overwrites.

Signatures protect only the signed bytes. Any post-signing transformation requires a new signing workflow or evidence binding the exact final contents.

## 21. Rotation, versioning, and distributing new keys

Signing keys must be rotated periodically, upon personnel/system changes, or when compromise is suspected.

Rotation workflow:

1. Generate new key in KMS/HSM or appropriate keyless model.
2. Assign key ID, owner, purpose, and policy.
3. Distribute public key/certificate to verifiers via trusted channels.
4. Verify verifiers accept the new key.
5. Update signers and pipelines in waves.
6. Sign test artifacts and verify end-to-end.
7. Switch new releases to the new key.
8. Monitor signing operations and verification failures.
9. Disable the old key once cutover completes.
10. Retain old public keys and metadata to verify historical artifacts per policy.

Rotation requires an overlap period if verifiers and pipelines cannot switch simultaneously. Never delete old public keys merely because private keys are disabled; historical artifacts may still need verification.

## 22. Revocation and handling expired keys

Distinguish normal retirement from revocation due to compromise.

- **Retirement:** key replaced per schedule; historical signatures may continue to be trusted per policy and timestamps.
- **Revocation:** key or certificate is no longer trusted due to compromise, mis-issuance, or security decisions.
- **Expiry:** certificate or credential reaches end of validity; verifiers must evaluate timestamps and policies.
- **Disable:** prevents new signing operations without necessarily invalidating prior signatures.

Trust policies must define how verifiers treat signatures created before and after revocation times. Upon key compromise, do not assume all historical signatures are safe; establish when compromise began and assess timestamp/audit reliability.

Synchronize revocation lists, certificate statuses, and trust bundles across all verifiers. If verifiers are offline or cache policies, define maximum propagation windows before new policies take effect.

## 23. Trusted timestamps and transparency logs

Trusted timestamps prove a signature existed at a specific point in time. Transparency logs provide auditable records of certificates or signing events, helping detect anomalous issuance or signing.

Usage considerations:

- Timestamp authorities or logs must be independently trusted.
- Verifiers validate proofs and certificate chains.
- Record timestamps per supported standards.
- Define clock sources and clock skew tolerances.
- Do not treat timestamps as proof artifacts are safe.
- Do not treat transparency logs as substitutes for authorization.
- Check inclusion proofs and log identities.
- Monitor logs for unexpected signers or certificates.
- Retain sufficient metadata for long-term verification.

In keyless models, transparency logs can be vital evidence of signer identities and certificate issuance. Verifiers must validate both identity claims and log proofs.

## 24. Release approvals and threshold signing

For high-impact artifacts, multiple independent conditions may be required before signing or releasing.

Example:

- A reviewer approves source changes.
- A release manager approves tags or releases.
- A build service generates provenance.
- A security policy gate inspects dependencies and tests.
- The signing service signs only when all conditions pass.
- Deployment policies verify signatures and provenance.

Threshold or multi-party signing may require multiple keys or participants. Design so no single compromised individual or pipeline can complete the entire chain alone.

Do not add multiple approvals purely as ceremony. Every approval must bind to independent evidence or accountability and carry an audit trail.

## 25. Managing signing keys on developer workstations

Developers may sign commits or tags with personal keys. Workstations face risks from malware, credential theft, or insecure backups.

Controls:

- Use managed, up-to-date devices.
- Protect private keys using hardware-backed storage or appropriate passphrases.
- Never share private keys among developers.
- Never sync keys across unapproved personal services.
- Use separate keys per identity or purpose.
- Register public key fingerprints via trusted channels.
- Revoke keys when devices are lost or users leave the organization.
- Restrict signing keys authorized for production releases.
- Separate developer commit signing from release signing.
- Verify signature status and key rotation in repository policies.

Developer keys should not serve as organizational root keys. Release signing should belong to controlled, independently audited pipelines or release services.

## 26. Auditing, monitoring, and abuse detection

Signing services must generate evidence for every signing operation and trust policy change.

Useful audit fields:

| Field | Purpose |
|---|---|
| Timestamp | Point in time |
| Key ID / certificate fingerprint | Key used |
| Signer principal | Identity requesting signature |
| Workflow run ID | Executing pipeline |
| Repository / ref | Source context |
| Artifact digest | Signed content |
| Artifact type | Package, image, binary, or attestation |
| Approval reference | Release approval evidence |
| Provenance reference | Build evidence |
| KMS/HSM operation ID | Operation reconciliation |
| Result | Success, denied, or failed |
| Policy version | Applied rules |
| Client / runner identity | Environment invoking signer |

Never log private keys, passphrases, or tokens in audits. Large payloads can be stored separately; audits retain digests and references.

Alerts to detect:

- New signer principals or unfamiliar workflows.
- Sign requests from unprotected branches/tags.
- A key signing artifacts outside repository scope.
- Sudden spikes in signing volume.
- Signing artifacts without provenance or approvals.
- Changes to key policies, trust roots, or verifier configs.
- Public key fingerprint changes outside rotation schedules.
- Keys disabled, revoked, or exported anomalously.
- Pipelines attempting to call signers from untrusted pull requests.
- Verification failures or transparency log anomalies.
- Release artifacts deployed without verification evidence.

Audit logs should ship to an independent system protected against tampering/deletion by signer operators.

## 27. Responding to leaked signing keys or signer compromise

When private key exposure, pipeline takeover, or forged signatures are suspected:

1. Identify key ID, certificates, signer identities, and potential impact window.
2. Pause affected pipelines or signer principals.
3. Disable or revoke keys/certificates per procedure.
4. Revoke affected OIDC trusts, tokens, runner credentials, and sessions.
5. Preserve audit logs, transparency proofs, workflow runs, and registry metadata.
6. List artifacts signed during the suspected window.
7. Determine which artifacts were downloaded or deployed.
8. Block suspicious digests at registries, admission gates, and deployment systems.
9. Rebuild artifacts from verified sources and builders.
10. Generate new keys and update trust policies via independent channels.
11. Re-sign valid artifacts and issue necessary notifications.
12. Check for persistence in workflows, runners, repositories, and identity providers.
13. Conduct post-incident reviews and add tests to prevent recurrence.

If the build environment was compromised while key material stayed safe, signatures can still be cryptographically valid on malicious artifacts. Investigate source, workflows, builders, and dependencies rather than merely rotating keys.

## 28. Scoped signing and verification testing

Testing should use test keys, test registries, and non-sensitive artifacts. Never attempt to publish forged artifacts to production or alter production trust roots to prove controls.

### 28.1. Test matrix

| Scenario | Test | Expected outcome |
|---|---|---|
| Valid signature | Sign test artifact and verify | Accepted |
| Modified artifact | Alter bytes after signing | Verification fails |
| Wrong key | Use key outside trust policy | Rejected |
| Wrong identity | Certificate claims wrong repository/workflow | Rejected |
| Untrusted branch | Pipeline from unprotected ref calls signer | Signing permission denied |
| Unauthorized principal | Non-allowlisted principal calls KMS sign | Rejected |
| Mutable tag | Tag points to different digest post-verify | Deployment still pins verified digest or rejects |
| Missing provenance | Artifact lacks mandatory attestation | Policy rejects |
| Invalid timestamp | Invalid timestamp/proof | Rejected per policy |
| Revoked key | Verify artifact against revoked key | Handled per revocation policy |
| Rotation | Verifier accepts new key and handles old key per policy | Controlled transition |
| Auditing | Perform sign/deny/rotate | Fully logged |
| KMS outage | Sign service unavailable | Release fails closed or uses approved contingency |
| Compromised workflow simulation | Test workflow alters metadata or artifact | Policy detects and rejects |

### 28.2. Methodology

- Use artifact fixtures and test keys.
- Verify digests before and after signing.
- Check signer identities and trust claims.
- Use policy simulators where available.
- Inspect audit events and transparency proofs.
- Test rotations in staging environments.
- Test deployment gates with fixed digests.
- Record key IDs, artifact digests, workflow run IDs, and results.
- Revoke and clean up test keys post-testing.

### 28.3. Safety boundaries

- Never export production private keys for testing.
- Never sign malicious or forged artifacts for introduction into production registries.
- Never disable production verification gates.
- Never alter production trust roots during tests.
- Never place real keys in test repositories or test runners.
- Halt immediately if a test pipeline can invoke production signers out-of-scope.

## 29. Common mistakes

**Treating signed artifacts as safe artifacts.** Signatures only prove signed bytes and signers per trust policy. Inspect provenance, source, and build processes.

**Storing private keys as long-lived CI secrets.** Compromised runners can steal keys. Prefer KMS/HSM or short-lived workload identities.

**Sharing signing keys across all pipelines.** One breached project can sign artifacts for others. Separate keys and policies by scope.

**Allowing untrusted pull requests to call production signers.** Attackers can sign attacker-controlled content. Grant signing rights only to protected release workflows.

**Verifying signatures without checking identities.** Any accepted key could sign artifacts. Bind issuer, repository, workflow, and ref.

**Verifying tags yet deploying via mutable tags.** Artifacts can swap after verification. Pin digests end-to-end.

**Deleting old keys immediately on rotation.** Can break historical artifact verification. Retain public material and metadata per retention policy.

**Lacking revocation workflows.** Compromised keys may stay trusted. Synchronize revocations and verifier policies.

**Using the same key for signing and encryption.** Increases risk and complicates key usage governance. Separate purposes and key material.

**Trusting provenance solely because it is signed.** Untrusted builders can still emit cryptographically valid provenance. Verify builder identities and workflows.

**Signing artifacts before final packaging.** Contents can change post-signing. Sign exact final bytes or final digests.

**Failing to audit signing operations.** Hard to identify what was signed during compromise windows. Log signers, workflows, key IDs, and digests.

## 30. Signing key review checklist

- [ ] Signing keys, certificates, signer identities, and signed objects are inventoried.
- [ ] Each key has a purpose, owner, scope, and rotation policy.
- [ ] Signing keys are separated from encryption keys and TLS keys.
- [ ] Algorithms and parameters conform to current cryptographic baselines.
- [ ] Private keys are protected in KMS/HSM or approved custody.
- [ ] Build runners cannot export or read private keys unnecessarily.
- [ ] Sign permissions are separated from key administration, rotation, and destruction.
- [ ] Workload identities/OIDC bind issuer, audience, repo, ref, and workflow.
- [ ] Untrusted pull requests/forks have no production signing rights.
- [ ] Release signers sign only artifact digests from approved build runs.
- [ ] Commits, tags, packages, images, and release metadata have suitable signing policies.
- [ ] Provenance and SBOMs bind to exact artifact digests.
- [ ] Public keys/trust roots are distributed via trusted channels.
- [ ] Verification validates signer identities and policies, not just signature math.
- [ ] Deployments pin digests and verify exact bytes prior to running.
- [ ] Rotation, overlap, retirement, and revocation procedures exist.
- [ ] Trusted timestamps or transparency evidence exist where required.
- [ ] Audits log key IDs, principals, workflows, digests, and policy versions.
- [ ] Alerts exist for anomalous sign requests and trust policy changes.
- [ ] Key compromise and artifact quarantine/rebuild playbooks exist.
- [ ] Tests cover valid/invalid signatures, identities, provenance, rotation, and revocation.
- [ ] Test keys and production keys are separated.

## 31. Required deliverables

A CI/CD signing key review should produce:

1. **Signing key inventory:** key IDs, purposes, owners, custody, scopes, and lifecycles.
2. **Signing architecture:** source, builds, artifacts, signers, registries, verifiers, and deployments.
3. **Signer permission matrix:** principals, workflows, repositories, refs, artifact types, and sign operations.
4. **Key custody standard:** KMS/HSM, key generation, backup/recovery, and administrative separation.
5. **OIDC/keyless trust policy:** issuers, audiences, subjects, workflows, environments, and certificate validation.
6. **Artifact signing standard:** digests, formats, signature storage, and immutable references.
7. **Provenance/SBOM policy:** subject digests, builder identities, source commits, and attestation verification.
8. **Verifier policy:** trust roots, signer identities, algorithms, timestamps, revocations, and failure behaviors.
9. **Rotation/revocation runbook:** overlap, key retirement, compromise response, and historical verification.
10. **Audit and monitoring plan:** sign events, key lifecycles, trust policy changes, and anomalies.
11. **Test evidence:** artifact fixtures, key IDs, digests, workflow runs, and verification results.
12. **Exception register:** legacy unsigned artifacts, external signers, and remediation deadlines.
13. **Incident playbook:** disable signers, revoke keys, identify affected releases, quarantine, and rebuild.

Deliverables must link keys with principals, workflows, source revisions, artifact digests, provenance, trust policies, and deployment decisions. Whenever new repositories or release pipelines are added, teams can determine which signers apply, who can invoke them, which artifacts get signed, and which verifiers accept them.

Signing keys are a crucial control point in the software supply chain. When private keys are protected, signing permissions bind to approved workload identities and workflows, signatures bind to immutable digests, provenance is verified, and verifiers enforce trust policies prior to deployment, organizations improve their ability to detect substituted artifacts or releases from untrusted pipelines.
