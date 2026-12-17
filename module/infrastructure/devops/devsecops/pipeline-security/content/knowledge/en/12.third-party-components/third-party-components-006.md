# Cross-Checking Origins, Signatures, or Release Provenance When Available

In the **DEVSECOPS_PIPELINE_SECURITY** module, third-party components can enter the pipeline as libraries, packages, actions, plugins, container images, compilers, build tools, or directly downloaded binaries. Each component can affect executed code and final artifacts. Package names or download URLs only tell where the pipeline retrieves data; they do not prove the content came from the intended publisher or was not substituted.

Before using a third-party component, the pipeline must cross-check the supply origin, version identifier, and appropriate integrity evidence. Evidence may include checksums published via a trusted channel, digital signatures, signed tags/commits, provenance, or release attestations. When signatures or release evidence exist, the signing identity and associated attributes must be verified against policy; a valid signature alone does not prove software is safe.

## Learning Objectives

After this lesson, learners can:

- Distinguish between download origin verification, content integrity, publisher authenticity, and build provenance.
- Select appropriate evidence for packages, actions, plugins, container images, archives, and binaries.
- Cross-check checksums, digital signatures, signed tags/commits, and provenance/attestations before using a component.
- Define trust anchors, signing identities, issuers, permitted repositories, and permitted workflows.
- Design a component onboarding workflow that preserves evidence and rejects or quarantines unverifiable components.
- Re-verify components at build, publish, and deploy times to detect unexpected changes.

## 1. Four Questions When Onboarding a Third-Party Component

No single check answers every question about origin. Separate verification goals:

| Goal | Question | Typical Evidence |
|---|---|---|
| Origin | Which vendor, repository, or registry supplied the component? | Allowlisted registry/host, namespace, repository ID, publisher metadata, official release channel. |
| Integrity | Do the downloaded bytes match the approved content? | Digest/checksum, lockfile, content-addressed reference, image digest. |
| Authenticity | Who or which identity is responsible for signing the content? | Digital signature, trusted public key, certificate identity, issuer, and verification policy. |
| Provenance | From which source, builder, and workflow was the content produced? | Attestation/provenance, build identity, source commit, workflow, materials, and subject digest. |

For example, pulling a package from an official registry partially answers the origin question. Comparing SHA-256 detects content differing from a known checksum. Verifying a signature binds content to a signing identity. Provenance indicates which repository and workflow built the artifact. Evidence types complement one another; no single piece of evidence completely replaces the others.

## 2. Verifying Download Origin and Version Identifier

Before checking signatures or checksums, confirm the exact component and intended supply origin. Attackers can exploit lookalike package names, uncontrolled namespaces, misconfigured registry mirrors, or altered download URLs.

When onboarding a component, record:

- Canonical name, ecosystem, and namespace/package scope.
- Publisher or organization owning the repository.
- Approved registry, repository, or source URL.
- Specific version, tag, or release ID.
- Content digest or image digest if available.
- Required platform/architecture and binary variant.
- Release date, support status, and relevant security details.
- Verification evidence and applied policy.

Prefer official registries and repositories authorized by the organization. If using internal mirrors or proxies, define how mirrors sync content, preserve metadata/signatures, and record upstreams. Never let registry ordering or namespace resolution pick a package from an unwanted source over an internal package.

### Using Immutable Versions and Identifiers

- Pin dependencies to exact versions via lockfiles or equivalent mechanisms.
- For actions/plugins and build tools, prefer commit SHAs or immutable digests over moving tags.
- For container images, reference `image@sha256:...` when exact content must be guaranteed.
- Do not use `latest`, `stable`, or default branches as the sole identifier for sensitive components.
- Record both the version name and digest so humans can read it while machines pinpoint exact content.
- When updating versions, create reviewed changes and re-run verification steps.

Pinning a version prevents content from silently changing across builds, yet does not prove that version is safe. Pinned components still require origin, signature, vulnerability, and support-policy checks.

## 3. Verifying Checksums and Digests

A checksum or digest is a hash of the content. By computing the digest from a downloaded file and comparing it against a trusted reference value, pipelines detect altered or mis-fetched content.

Example computing SHA-256:

```bash
sha256sum vendor-tool.tar.gz
```

In PowerShell:

```powershell
Get-FileHash .\vendor-tool.zip -Algorithm SHA256
```

Results must be compared against checksums published by the vendor through a verified channel or against approved digests stored in a configuration repository. If both the file and checksum are fetched from the same compromised endpoint, an attacker can swap both; matching then proves nothing about origin.

### Notes When Using Checksums

- Prefer SHA-256 or stronger algorithms per current policy; do not use MD5/SHA-1 as security evidence for new artifacts.
- Obtain checksums via an independent or signed channel, such as a signed official release page, verified metadata, or a controlled internal store.
- Verify checksums match the exact file, version, platform, and architecture; do not apply checksums from another archive.
- For multi-platform files, store separate digests for each artifact.
- Bind digests into lockfiles, manifests, or component records so later builds can re-verify.
- If a checksum mismatches, halt usage, preserve evidence, and verify the source; never blindly update the checksum to match the newly downloaded file.

A checksum proves bytes match a reference value. It does not tell who built the file or whether the build process is trustworthy, unless the checksum value itself is authenticated by a signature or another trusted channel.

## 4. Verifying Digital Signatures

Digital signatures bind content or metadata to a signing key. To verify properly, pipelines must check both the signature and the identity authorized to use that key.

General process:

1. Fetch the artifact and signature/attestation from the designated source.
2. Identify the trust anchor: public key, certificate authority, identity provider, or signing identity accepted by policy.
3. Verify the signature over the exact content or digest.
4. Check signing identity, issuer, certificate validity period, and revocation status where supported.
5. Cross-check repository, workflow, package name, tag, or release against approved sources.
6. Record verification outcome, digest, signing identity, and policy version.

A valid signature only shows data was signed by a corresponding key or identity and remains unaltered since signing. If a key is stolen, a signing identity is overly broad, or the publisher is compromised, the signature can still be cryptographically valid. Hence, protect trust anchors, monitor vendor incidents, and enforce release-origin policies.

### Public-Key Signatures and Signing Identities

For public-key signatures, the pipeline needs a trusted public key or certificate chain. Do not fetch verification keys from the same unauthenticated location as the artifact and trust them automatically. Keys must be bootstrapped from trusted governance sources with owners, fingerprints, expiration dates, and rotation processes.

For keyless signatures, signing identities can be verified via short-lived certificates and transparency logs. Policies must strictly bind identity, issuer, and release context—such as repository and workflow. Never accept just any valid certificate merely because a major issuer issued it.

### Example: Verifying a Blob Signature with Cosign

The example below illustrates verifying a keyless-signed blob. Replace placeholders with actual approved artifacts, signatures, and identities:

```bash
cosign verify-blob \
  --signature vendor-tool.sig \
  --certificate vendor-tool.pem \
  --certificate-identity 'https://github.com/vendor/project/.github/workflows/release.yml@refs/tags/vX.Y.Z' \
  --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
  vendor-tool.tar.gz
```

Adapt the example to how the publisher creates signatures and your Cosign version. `certificate-identity` and `certificate-oidc-issuer` must match an independently confirmed release identity; do not copy identities merely from filenames or unverified artifact READMEs. For key-based signatures, use a securely bootstrapped public key and verify its fingerprint per policy.

## 5. Verifying Source Tag and Commit Signatures

Some projects sign Git tags or commits to link release milestones to maintainer identities. This helps confirm that a tag/revision came from an accepted key or identity.

Examples:

```bash
git verify-tag vX.Y.Z
git verify-commit <COMMIT_SHA>
```

Verification results must be checked against the organization's approved maintainer/key list or trust policy. A tag signed by a valid key that does not belong to an approved maintainer still fails policy. Furthermore, a signed tag does not prove a binary was built from that tag; provenance is needed to link the artifact digest to the commit and builder.

If a project does not sign tags/commits, record that evidence as unavailable and apply compensating controls: official repository, reviewed commit SHA, checksum from a trusted channel, provenance from an accepted build system, or verified internal mirror. Never conclude a component is safe simply because no signature was found.

## 6. Verifying Release Provenance and Attestations

Provenance is a verifiable description of how an artifact was created. An attestation is signed or protected evidence about a property of a subject, such as an artifact digest and build origin. Provenance may include:

- Subject: name and digest of the described artifact.
- Source: input repository, commit SHA, tag, or revision.
- Builder: system and identity that executed the build.
- Build definition: workflow, pipeline, build type, or build configuration.
- Materials: key dependencies, toolchains, or inputs.
- Invocation: parameters, triggers, and execution context.
- Metadata: timestamps, run ID, correlation info, and schema version.

When verifying provenance, do not merely check that an "attestation file exists". Verify the attestation's signature/signing identity, that the subject digest matches the artifact in use, that repository/commit match, that the builder is allowlisted, that the workflow is approved, and that materials meet policy.

### Questions When Evaluating Provenance

1. Does the attestation describe the exact digest of the file/image/package being installed?
2. Who created the attestation, and is that identity trusted?
3. Is the builder a managed build service rather than an arbitrary runner?
4. Do the source repository and commit match the approved upstream?
5. Is the workflow/build definition within policy scope?
6. Are dependencies and toolchains sufficiently recorded to assess risk?
7. Is the attestation signed and stored in a tamper-resistant manner?
8. Is there evidence that the artifact passed checks or the release was approved?

Provenance does not by itself prove source code is harmless. It reveals the origin and build process so consumers can enforce policy. A trusted builder can still build malicious code if source was compromised or review failed.

### Example: Verifying GitHub Artifact Attestations

For artifacts released through GitHub with corresponding attestations, GitHub CLI can verify against the expected repository:

```bash
gh attestation verify ./vendor-tool.tar.gz --repo vendor/project
```

This is an illustrative example; verify GitHub CLI version, artifact type, and attestation format provided by the publisher. Results must be evaluated against repository, workflow, source digest, and organizational policy. If artifacts come from another source or stricter binding is required, configure additional verification flags supported by the tool or inspect predicates using a policy engine.

## 7. Verifying Container Images

Container images are usually referenced by registry, repository, and tag. Tags can change, so resolve the digest and verify signatures/attestations for that exact digest.

Recommended workflow:

1. Identify permitted image registries and repositories.
2. Resolve the tag to a digest and record the digest.
3. Fetch metadata/signatures/attestations from the registry or transparency log per the publisher's mechanism.
4. Verify the signature and signing identity, including issuer and repository/workflow if keyless.
5. Verify digest-bound provenance; check source commit, builder, and build definition.
6. Scan the image and evaluate SBOM/vulnerabilities against security gates.
7. Deploy using the verified digest; do not re-resolve mutable tags in production.

Keyless Cosign example for images:

```bash
cosign verify \
  --certificate-identity 'https://github.com/vendor/project/.github/workflows/release.yml@refs/tags/vX.Y.Z' \
  --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' \
  registry.example.com/vendor/tool@sha256:<IMAGE_DIGEST>
```

Identity, issuer, registry, and digest values are placeholders. Policies must pinpoint exact publisher identities. Image signature verification does not replace vulnerability scanning, runtime configuration checks, or verifying base image origins.

## 8. Verifying Packages and Libraries by Ecosystem

Package ecosystems have differing version-locking, checksum, signature, or provenance mechanisms. Use each ecosystem's official mechanisms supplemented by internal policy.

| Ecosystem | Common Mechanisms | Points to Verify |
|---|---|---|
| npm | `package-lock.json`, integrity hashes, registry policies, and provenance if provided by publisher | Package name/scope, registry, version, integrity, and publisher identity. |
| Python/PyPI | Hashes in requirements/lockfiles, trusted publishers/provenance when available, project signatures/attestations | Source index, package/version, wheel/sdist digest, and release origin. |
| Maven/Gradle | Repository allowlists, checksums, PGP signatures, or corresponding metadata | Group/artifact/version, repository, signing key, and dependency resolution. |
| NuGet | Package source mapping, lockfiles, signature validation | Package ID, feed, signer, and certificate trust policy. |
| Go modules | `go.sum`, module proxy/checksum database | Module path, version, checksum, and module origin. |
| RubyGems | Gem checksums/signatures when available and `Gemfile.lock` | Gem name, source, version, and signer details if provided by project. |
| Container/OCI | Digests, Cosign signatures, provenance/attestations | Registry, repository, digest, signer identity, and builder. |

Not every package has signatures or provenance. When evidence is absent, explicitly document it and combine other controls: approved registry sources, lockfiles/hashes, dependency review, vulnerability scanning, internal mirrors, and version approval workflows. For high-privilege components like compilers, build plugins, or actions, enforce stricter acceptance thresholds.

### Lockfiles and Hashes Do Not Replace Publisher Verification

Lockfiles lock versions and sometimes contain content hashes. They do not independently verify the publisher or build process. If a lockfile is updated by a malicious change, the pipeline will reproducibly pull an unwanted package. Hence, lockfile changes require review, registry origin checks, and appropriate release evidence.

## 9. Actions, Plugins, and Build Tools

Actions and plugins can execute directly in CI jobs, often with job token, secret, and filesystem access. Compilers, build tools, and plugins can also execute code during install or build. This category warrants special scrutiny because it enters privileged environments.

Before using an action/plugin:

- Verify source repository and publisher; avoid unapproved clones or forks.
- Inspect releases/tags, commit SHAs, and change history.
- Pin by full commit SHA or immutable digest; do not pin moving tags alone.
- Verify tag/commit signatures or attestations if provided by the project.
- Read requested permissions, network destinations, install scripts, and post-execution hooks.
- Check transitive dependencies, runtime-downloaded binaries, and telemetry behavior.
- Constrain job permissions; actions must not receive tokens/secrets broader than needed.
- Monitor advisories, compromise notices, and owner/repository transfers.

Pinning an action by SHA ensures the pipeline references a specific commit. It does not prove that commit was authored by the intended maintainer or lacks malicious code. Verify signatures/provenance when available; when absent, inspect source, history, owners, and job privilege levels.

### Tools Downloading Binaries Directly

If a pipeline downloads a binary from a URL:

1. Use an allowlisted official HTTPS URL.
2. Pin version and platform/architecture.
3. Download checksums and signatures from verified sources.
4. Verify checksums/signatures before extracting or executing.
5. Inspect archive paths and contents before installation.
6. Record digest and origin in the build manifest.

Never run `curl | sh` or download and execute scripts immediately without inspecting content and origin. If a vendor only supplies an install script, pin its revision, review its contents, verify signatures if available, and run in an isolated runner with least privilege.

## 10. Handling Missing Signatures or Provenance

Not every vendor signs artifacts or publishes attestations. Missing evidence must be categorized—neither automatically treated as tampering nor ignored without a decision.

An exception workflow may include:

1. Documenting which evidence is missing: signature, independent checksum, provenance, or release approval.
2. Verifying the official source, repository, maintainers, and release channel.
3. Freezing version and digest; storing checksums cross-checked via a trusted channel.
4. Reviewing source/release notes, change history, issues/advisories, and key dependencies.
5. Scanning code, dependencies, malware, and licenses per policy.
6. Evaluating component execution privilege; plugins/build tools may need stricter controls than application-linked libraries.
7. Requiring owner and approver risk acceptance, stating justification and review deadline.
8. Preferring internal mirrors, re-checking digests, and monitoring publisher changes.

For critical components impacting production, the organization may reject usage if minimum policy evidence is lacking. Exceptions must have scope, owner, compensating controls, and an expiration date; never turn missing evidence into a permanent acceptance state.

## 11. Integrating Verification into the Pipeline

Verification must run automatically when dependencies are resolved, artifacts are built, and before publishing/deploying. Do not check once at onboarding and assume all future builds use the same content.

| Stage | Checks | Records to Retain |
|---|---|---|
| Dependency onboarding | Registry origin, namespace, version, lockfile/hash, signature/provenance if present | Component identity, source URL, version, digest, and evidence. |
| Build | Re-verify dependencies/toolchains; inspect actions/plugins and downloaded binaries | Build input manifest, digests, builder identity, and verification results. |
| Artifact creation | Generate digest, SBOM, provenance, and signatures per policy | Artifact digest, subject, signer, and attestation. |
| Security gate | Verify origin, signatures, provenance, vulnerabilities, licenses, and policies | Pass/fail, exceptions, policy version, and rationale. |
| Publish | Re-verify artifact and publisher permissions | Package/version/digest, registry, and publish identity. |
| Deploy | Verify digest, signature, provenance, and approval | Deployed digest, target, approver, deployment identity, and result. |

### Gates Must Reject When Mandatory Evidence Cannot Be Verified

For mandatory conditions such as matching digests, valid signatures, correct signing identities, or valid provenance origins, pipelines should fail closed: do not publish or deploy when verification fails. Connection errors to transparency logs, registries, or identity providers must never be interpreted as verification success.

If policy permits unsigned components, enforce explicit per-component and per-owner exception rules. Never use a blanket flag like `skip-signature-check=true` across an entire workflow. Log the decision, approver, deadline, and compensating controls.

## 12. Protecting Trust Anchors and Verification Data

Verification systems are only as trustworthy as their trust anchors and policies. If an attacker can swap public keys, edit permitted identity lists, or tamper with verification policies, pipelines can accept forged artifacts.

Required safeguards:

- Store public keys/fingerprints and policies in independently reviewed repositories or configuration systems.
- Restrict who can add, remove, or change trust anchors.
- Track key/certificate rotation, expiration, and revocation.
- Protect OIDC issuers/audiences and signing identities; never accept certificates solely based on a generic issuer.
- Store transparency log references, attestations, and verification results in access-restricted audit stores.
- Separate registry admins, trust policy admins, and release approvers where appropriate.
- When a vendor announces key compromise, re-evaluate artifacts signed during the exposure window.
- Do not download new public keys from the same unverified channel as artifacts and trust them automatically.

### Handling Key Rotation and Revocation

When signing keys rotate, record the old key's retirement/effective date, new fingerprint, and which artifacts were signed by each key. Policy may accept old keys for artifacts released before a cutoff if justified with evidence, but must reject revoked or compromised keys per organizational procedures.

Do not delete old keys from inventory without preserving fingerprints, validity windows, and revocation status. This data is essential for investigations and historical artifact verification.

## 13. Attack Scenarios and Mitigations

| Scenario | Weakness | Core Controls |
|---|---|---|
| Lookalike spoofed package | Checking only name, not namespace/registry | Registry allowlists, package source mapping, dependency review, and lockfiles. |
| Replaced downloaded file | No digest check or checksum fetched from same untrusted channel | Approved digests, independent-channel checksums, and signatures. |
| Moved release tag | Pipeline uses mutable tags | Pin commit SHAs/digests and verify tag/commit signatures. |
| Compromised vendor key | Checking only signature validity | Trust policies, compromise/revocation monitoring, provenance, and origin evaluation. |
| Malicious action published under old tag | Pinning by tag instead of commit SHA | Pin SHA, review diffs, and verify signatures/provenance if available. |
| Artifact lacks source linkage | Checking only checksums | Require provenance binding subject digest to repository, commit, and builder. |
| Valid attestation from unpermitted workflow | Checking only signature, not identity/predicate | Policy binding signer, issuer, source, workflow, and build type. |
| Misconfigured registry mirror | Not verifying upstream and digests | Mirror controls, sync audits, and post-mirror content verification. |
| Unsigned components auto-accepted | No exceptions/owners | Exception workflow with scope, rationale, compensating controls, and expiry. |

A component can pass checksum verification while being malicious from original release. A valid signature can come from a hijacked identity. Accurate provenance can show an artifact was built from compromised source. Thus, origin verification must work alongside code review, dependency management, vulnerability scanning, security gates, and release auditing.

## 14. Evidence to Retain per Component

To enable investigations and re-verification, retain component records keyed by immutable identifiers rather than only names and versions.

A record should include:

- Name, namespace, version, and component type.
- Download source, registry/repository, and publisher.
- Digest/checksum, algorithm, and checked file/variant.
- Signature, certificate identity, issuer, fingerprint, or trust anchor used.
- Provenance/attestation reference, subject digest, source commit, and builder identity.
- Verification timestamp, tool and tool version, and policy version.
- Outcome: pass, fail, unavailable, or exception.
- Exception approver/team and expiration date if applicable.
- Workflow/run ID, commit SHA, and consuming artifacts.

Never store private keys or secret values in records. Protect verification metadata from tampering; as artifacts promote across environments, maintain links to the exact same digest and original evidence.

## 15. Origin and Release Evidence Cross-Check Checklist

- [ ] Canonical name, namespace, publisher, registry/repository, and exact version identified.
- [ ] Download sources allowlisted; mirrors/proxies have clear upstreams and verification mechanisms.
- [ ] Components pinned via version locks, commit SHAs, or immutable digests as appropriate.
- [ ] Checksums verified against trusted references; artifacts and checksums are not blindly trusted from the same unauthenticated channel.
- [ ] Signatures verified over exact content/digest with signing identities/issuers matching policy.
- [ ] Tag/commit signatures checked against approved maintainers/keys where provided by the project.
- [ ] Provenance/attestations verified for signer, subject digest, source repository/commit, builder, and workflow.
- [ ] Actions/plugins/build tools pinned, code-reviewed, and checked for permissions, dependencies, and post-execution hooks.
- [ ] Container images referenced by digest and verified for signatures/provenance prior to deployment.
- [ ] Components lacking signatures/provenance have risk assessments, owners, time-bound exceptions, and compensating controls.
- [ ] Security gates reject when mandatory evidence is invalid or unverifiable.
- [ ] Trust anchors, public keys, identity policies, and rotation/revocation workflows protected.
- [ ] Records retain digests, origins, signing identities, provenance, policy versions, run IDs, and verification results.
- [ ] Artifacts re-verified before publish/deploy; no reliance on mutable tags or stale digest-unbound results.

If an item fails, record the component, origin, missing/invalid evidence, affected workflows and artifacts, owner, and remediation required before use or release.

## Conclusion

Cross-checking origins, checksums, signatures, and provenance helps pipelines confirm where third-party components came from, whether content changed, who signed them, and which process built artifacts. Verify exact digests, signing identities, and builders against policy; pin immutable versions; retain evidence; and fail closed when mandatory conditions are unmet. When signatures or provenance are unavailable, explicitly document the gap and enforce time-bound exceptions with compensating controls. Combine these practices with code review, vulnerability scanning, and least privilege to reduce risks from dependencies, actions, plugins, images, and build tools across the entire CI/CD pipeline.
