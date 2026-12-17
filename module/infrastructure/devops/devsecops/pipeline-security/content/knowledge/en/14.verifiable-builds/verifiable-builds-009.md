# Building One Verified Package and Promoting the Same Package Across Environments

CI/CD pipelines typically move a change through multiple stages: build, testing, security scanning, staging, pre-production, and production. To trust inspection results, an organization must know exactly which package was created, by which builder, from which source and dependencies, under which workflow, and with which parameters. Having only a package name or tag makes it very difficult to prove that the package being deployed is the exact package that was inspected.

A verifiable build consists of two linked parts: the artifact and the evidence describing how the artifact was created. The artifact is identified by digest; provenance or attestation describes source, builder, materials, workflow, and invocation; a signature confirms the evidence came from a trusted identity. Consumers verify this evidence against policy before accepting the artifact. Once verified, that exact artifact is promoted across environments by digest, without creating another package at each stage.

Three properties must be distinguished. **Verifiable build** means having sufficient evidence to verify who built it, from which inputs, and by which process. **Reproducible build** means re-running the same inputs under defined conditions can produce equivalent or identical output according to defined criteria. **Artifact-preserving promotion** means the exact same inspected content moves across environments, confirmed by digest. A system can promote the same artifact without reproducible builds; conversely, a build can be reproducible yet still require checking that the actual deployed artifact is the exact one that was inspected.

This lesson guides building one verified package and promoting that same package across environments. It focuses on builder identity, source and materials, build isolation, digests, provenance, signatures, independent verification, chain of custody, environment-specific configuration, promotion gates, deployment records, and incident response.

## Learning Objectives

After this lesson, learners can:

- Explain the roles of artifact digests, provenance, signatures, and attestations in verifiable builds.
- Distinguish verifiable builds, reproducible builds, and artifact-preserving promotion.
- Identify builder identity, source revision, workflow definition, materials, and invocation parameters.
- Design isolated build environments with pinned inputs and least privilege.
- Generate and protect provenance/attestations bound to artifact digests.
- Verify signatures, signer identity, builder policy, and provenance contents before consumption.
- Promote the same artifact across staging and production, verifying digests at every hop.
- Separate deployment configuration and secrets from built packages.
- Retain evidence, approvals, and deployment records for auditing and rollback.
- Test cases of invalid provenance, changed digests, untrusted builders, and substituted artifacts.

## 1. Verifiable Build Model

### Artifacts Must Be Accompanied by Creation Evidence

An artifact can be a container image, binary, package, archive, firmware, or release file bundle. The artifact digest identifies specific content. Provenance provides information about the artifact's origin and creation process. Signatures or attestations protect the authenticity and integrity of the evidence.

An evidence bundle typically includes:

| Component | Question to Answer |
|---|---|
| Artifact subject digest | What exact content was created? |
| Source identity | From which repository and revision did the artifact originate? |
| Builder identity | Which system or workload executed the build? |
| Build definition | Which workflow, pipeline, or build recipe was used? |
| Materials | Which dependencies, base images, toolchains, and inputs participated? |
| Invocation | With which parameters and trigger was the build invoked? |
| Provenance | What is the relationship among source, builder, materials, and output? |
| Signature/attestation | Was the evidence produced by a trusted identity and unmodified? |
| Verification result | Which policy was applied and what was the outcome? |
| Promotion/deployment record | Through which environments did this digest pass and where is it deployed? |

Not every provenance format contains every field. Organizations must define mandatory fields based on threat models and policies. Missing critical fields must lead to rejection or an exception review rather than guessing values.

### Distinguishing the Builder from the Workflow Initiator

The person opening a pull request or clicking run on a pipeline is not necessarily the builder identity. Builder identity is the identity of the system executing the build and issuing evidence. Record separately:

- Actor or workflow initiator.
- Repository and source revision.
- Workflow definition and its revision.
- Runner or managed build service.
- Service account/workload identity of the builder.
- Principal signing provenance or artifacts.
- Principal approving and promoting.

This separation helps identify who requested the build, which system executed it, and who has authority to validate results.

### Provenance Is Evidence, Not an Absolute Guarantee

Provenance with a valid signature only proves the evidence came from an authenticated signer and was not altered after signing. It does not by itself prove the builder is safe, source is non-malicious, or dependencies are vulnerability-free. Consumers must still inspect signer, builder identity, source, materials, workflow, and policy.

If a compromised builder still uses the legitimate signing identity, it can produce signed provenance for a malicious artifact. Therefore, protecting the builder and verifying provenance contents are two mandatory layers.

## 2. Defining the Trust Boundary of the Build Process

### Source and Workflow Must Have Clear Origins

Builds need to accurately identify:

- Repository and immutable commit/revision.
- Submodules, generated source, and source bundles.
- Executed workflow file or build definition.
- Workflow revision if the workflow is pulled from another repository.
- Trigger: push, pull request, release tag, schedule, or manual dispatch.
- Branch/ref and protection status.
- Actor that initiated the workflow.
- Policy specifying which workflows are permitted to produce release artifacts.

Do not use branch names or mutable tags as sole source identifiers. Store the commit ID and ref information at build time. For reusable workflows or external actions, record pinned revisions rather than only action names or version aliases.

### Materials Must Be Pinned and Recorded

Materials are inputs that affect the output:

- Base images and image digests.
- Compilers, SDKs, runtimes, and build tools.
- Package dependencies and lockfiles.
- Build plugins, actions, reusable workflows, and scripts.
- Generated source, schemas, or code generators.
- Toolchain containers and build environments.
- External inputs fetched during the build.

Prefer pinning by immutable versions and digests/checksums. If a material cannot be pinned, record source, observed version, and rationale. Do not record only package names; two packages sharing a name from different registries or with different digests are not the same material.

### Build Arguments and Environment

Record parameters affecting output content, such as target platform, build mode, compiler flags, feature selection, and version metadata. Do not write secret values into provenance or logs; instead, record secret reference names or confirm that a secret class was used if required by policy.

If parameters contain sensitive data, design provenance schemas so values are not exposed. Evidence must be sufficient to verify build policy without becoming a credential store.

## 3. Designing a Trustworthy Builder

### Separating Release Builds from Untrusted Code Builds

Pull requests from forks or unreviewed branches can execute arbitrary scripts. Those jobs must not hold authority to produce release artifacts trusted by production, use release signing identities, or write to release registries.

Separate trust tiers:

- PR/test builder: runs untrusted code without production secrets or release signing identities.
- Trusted build builder: runs accepted revisions with permission to produce candidate artifacts.
- Release/promotion service: verifies evidence and transfers artifacts after gates.
- Signing service: signs per policy after authenticating builder and digest.
- Deploy service: reads only approved artifacts and deploys by digest.

Do not rely on conditions inside a workflow modifiable by pull requests to guard signing keys or release credentials. Authority must be enforced by the control plane, identity provider, secret manager, or an independent signing service.

### Build Runners Must Be Isolated and Reproducible

Builders are part of the software supply chain. You need to:

- Use managed runner images or managed build environments.
- Provision ephemeral runners or reset state between jobs of different trust tiers.
- Isolate workspaces, caches, processes, networks, and identities.
- Restrict egress to dependency proxies and required services.
- Never mount Docker sockets or broad host filesystems into untrusted jobs.
- Prevent jobs from altering runner agents, toolchains, or build policies.
- Revoke tokens and workload identities after jobs finish.
- Stream logs to systems external to the runner.
- Rebuild runners from verified images upon drift or incidents.

If a job can alter builder binaries, scripts, or configuration before provenance is generated, output evidence can describe a different process from the one approved by policy.

### Least Privilege for Builders

Builders only need permissions to read source/materials, write candidate artifacts, and submit build metadata. They do not need permissions to delete releases, modify registry policies, grant principals, approve production, or alter trust roots.

Credentials should be short-lived with specific audiences and scopes. Raw signing keys should not appear in build process environments; use a signing service or keyless signing with workload identity and verification policies.

## 4. Creating Artifacts and Recording Digests

### Computing Digests After Artifact Finalization

Digests must be computed over the exact content to be released. For container images, identify the digest of the manifest or image index; for packages/archives, compute checksums on the final file after packaging. Do not compute a digest on an intermediate directory and use it to represent a different artifact.

Basic procedure:

1. Complete building and packaging.
2. Identify artifact path/type and platform.
3. Compute the digest using a policy-accepted algorithm.
4. Upload to the candidate repository.
5. Read the artifact back by digest from the registry.
6. Verify the digest after upload.
7. Generate provenance with the subject pointing to the final digest.
8. Store artifact, provenance, and verification metadata in a retrievable manner.

If the registry creates a new manifest or normalizes content upon upload, verify the object consumers will actually download. Do not take a local digest and assume the registry stored identical content.

### Artifact Identity Independent of Filename

Filenames, package coordinates, or tags help locate artifacts but can be reused. Attach metadata for consumers:

- Artifact type and package coordinate.
- Version/tag to assist lookup.
- Immutable digest.
- Source revision and build run ID.
- Builder identity.
- Provenance/attestation reference.
- SBOM reference.
- Signature reference.
- Trust tier and verification status.

Names and versions should align with policy, but the digest is the basis for content verification.

### Multi-Platform Artifacts

An OCI image index can reference multiple architecture manifests. Provenance must specify whether the attested subject is the index, child manifests, or both. When runtimes select a platform manifest, consumers must verify the relationship between the child manifest and the approved index.

Do not collapse multiple platform builds into a vague identity. Record the index digest and the list of associated manifests/platforms so scanners and deployers can verify exact executed content.

## 5. Generating Provenance and Attestations

### Provenance Content Must Suffice for Policy Verification

A provenance statement should describe:

- Subject: artifact name/type and digest.
- Builder: stable identity of the build service/workload.
- Build definition: workflow or build recipe and revision.
- Source: repository, commit, and ref.
- Materials: dependencies, base images, toolchains, and digests.
- Invocation: trigger, parameters, and relevant context.
- Metadata: run ID, timestamps, and build environment.
- Predicate: information following an organization-accepted provenance schema.

Standards or ecosystems such as in-toto/SLSA provenance can be used where appropriate. Choose an explicit, versioned schema and define mandatory fields. Do not invent arbitrary JSON and treat it as interoperable provenance across systems without corresponding schemas and verifiers.

### Distinguishing Build Provenance from Other Attestations

Attestations serve different purposes:

- Build provenance describes how an artifact was created.
- SBOM describes software components inside the artifact.
- Vulnerability attestation records vulnerability evaluation results.
- Test attestation records test or quality gate results.
- Promotion attestation records artifact movement across repositories/environments.
- Deployment attestation records the actual deployed artifact and configuration.

Do not replace provenance with scan reports or deployment records. They are distinct forms of evidence and must be linked via subject digest.

### Subject Digest Must Match

Every attestation must explicitly identify the artifact it describes. Consumers verify the subject digest against the actual artifact digest. If provenance lists digest A while the downloaded package has digest B, reject it. Never accept solely because package name or version matches.

If an artifact contains multiple files, a manifest can list paths and per-file digests alongside the overall archive digest. Digest calculation rules must be consistent so producers and consumers verify identical content.

## 6. Signing and Protecting Evidence

### Signatures Confirm Evidence Origin

Signatures protect integrity and authenticity of artifacts or attestations. Verifiers need to know:

- Signer key/certificate or identity.
- Trust root and certificate chain.
- Issuer/audience and workload identity subject if keyless.
- Signing timestamp and time policy.
- Algorithm and key status.
- Signed digest or payload.
- Current revocation status or trust policy.

Do not accept arbitrary cryptographically valid signatures. Signers must belong to an allowlist and hold authority to sign that specific artifact/attestation type.

### Separating Build Identity from Signing Authority

The build process produces outputs and provenance; the signing service checks identity and policy before signing. This design limits arbitrary private-key access by jobs. The signing service should verify:

- Permitted builder identity.
- Workflow/ref/repository satisfy policy.
- Digest was recorded from a trusted build.
- Provenance schema and subject are valid.
- Build did not originate from a prohibited trigger or trust tier.
- Request carries valid run ID and correlation ID.

When using keyless signing, issuer and claims still require inspection. A valid token from an arbitrary repository does not confer authority to sign release artifacts.

### Protecting and Retaining Evidence

Store artifacts, provenance, signatures, SBOMs, and attestations in registries or evidence stores with restricted write access. Protect against modification/deletion and maintain appropriate retention and backups. If a registry stores referrers or signatures in separate repositories, ensure replication/promotion does not drop them.

Never leave evidence solely in temporary runner logs. After jobs complete, consumers and auditors must be able to retrieve evidence by digest or durable reference.

## 7. Independent Verification Before Artifact Consumption

### Producers and Consumers Must Separate Roles

Producers create artifacts and evidence; consumers verify before use. Consumers can be scanners, release gates, deployment controllers, or downstream pipelines. Verification must not rely solely on a self-reported boolean from the producer.

An independent verifier should:

1. Download the artifact by digest.
2. Fetch provenance/attestation by reference or subject digest.
3. Verify signature and signer identity.
4. Check schema and subject digest.
5. Check builder identity and workflow allowlist.
6. Verify source repository/revision and trigger.
7. Check materials and build parameters against policy.
8. Evaluate SBOM, scan, and test evidence.
9. Output pass/fail with policy version and rationale.
10. Store the verification record for downstream consumption.

Verifiers should execute under an identity with read access to evidence and no write access to modify artifacts. Verification results must bind to the digest and policy version.

### Example Verification Policy

```text
ACCEPT artifact only when:
  subject.digest == downloaded_artifact.digest
  signature.signer in approved_builder_identities
  provenance.builder.id in approved_builders
  provenance.source.repository in approved_repositories
  provenance.source.revision is immutable
  provenance.workflow.definition is approved
  provenance.materials are pinned or policy-approved
  provenance.trigger is allowed for release
  sbom.subject.digest == downloaded_artifact.digest
  required_scan.attestation.subject.digest == downloaded_artifact.digest
  artifact.status is not revoked or quarantined
```

This is illustrative logic, not syntax for a specific verifier. When implementing, map each condition to actual schemas and claims; if a condition cannot be checked, explicitly state the limitation and policy decision rather than silently skipping it.

### Verification Results Must Be Auditable

Retain:

- Artifact digest and repository.
- Attestation/provenance digest or reference.
- Signer identity and verification status.
- Verified builder/source claims.
- Policy version and per-rule outcomes.
- Timestamp, verifier identity, and request ID.
- Rejection reason or approved exception.

Do not store pass/fail outcomes without context. When policies change, the organization needs to know which policy version evaluated the artifact.

## 8. Scanning and Checking the Exact Artifact

### Every Check Must Bind to Digest

Vulnerability scans, malware scans, license checks, tests, and SBOMs must reference the exact artifact digest. If scans run against a mutable tag, the tag can point to different content before deployment.

- Scanners pull artifacts by digest.
- Scan reports record subject digest.
- Test attestations record digest or build output identity.
- Gates check that reports are not stale per policy.
- If the artifact changes, regenerate scan/test evidence.
- If a scanner cannot address by digest, record the explicit artifact reference and verify content before/after.

Source code test results do not by themselves prove the final binary matches tested code. Organizations must link test evidence to build outputs or prove tests ran on the exact candidate package.

### Risk-Based Gates

Gates can check:

- Build provenance and builder trust.
- Signatures and signer identity.
- Dependency inventory/SBOM.
- Vulnerability severity and exploitability policy.
- Licensing/compliance.
- Malware or suspicious files.
- Test coverage and quality thresholds.
- Artifact policies, package metadata, and image configurations.
- Active exceptions/waivers bound to digests.

Do not allow blanket waivers by package name if content can change. Waivers must bind to digest/version, justification, owner, expiration, and scope.

## 9. Promoting the Same Artifact Across Environments

### Move the Artifact, Do Not Recreate the Artifact

After an artifact passes verification gates, the pipeline promotes that exact artifact from candidate to staging and subsequent environments. It may be copied across repositories or registries, provided the digest is verified at the destination.

Procedure:

1. Identify the candidate digest that passed gates.
2. Verify the artifact is not revoked/quarantined.
3. Copy manifest/blobs or package contents to the target repository.
4. Read the artifact back from the target repository.
5. Compute or retrieve the digest using the same rules.
6. Compare the digest against the candidate.
7. Verify provenance, signatures, SBOM, and attestations remain retrievable.
8. Record the promotion event with source/destination, principal, approval, and timestamp.

If a registry converts manifest/media types causing the digest to change, do not proceed as if the artifact remained identical. Investigate semantics, identify the new content, and create appropriate evidence/approvals.

### Separating Configuration by Environment

Application artifacts should not contain production secrets or single-environment endpoints. Each environment can use:

- Separate versioned deployment manifests/configurations.
- ConfigMaps or runtime configuration.
- Secret manager references or workload identities.
- Network policies and service bindings.
- Resource limits, replica counts, and rollout policies.
- Feature flags and telemetry configurations.

Deployment records must store configuration revisions/digests without recording secret values. If configuration must be compiled into packages, treat each variant as a distinct artifact with separate digest, provenance, scans, and approvals.

### Approvals Bound to Digest and Environment

Staging approvals and production approvals can differ. Each decision must reference:

- Artifact digest.
- Provenance/verification record.
- Target environment.
- Deployment configuration revision.
- Policy version.
- Approver or policy engine.
- Change/run ID and timestamp.

If the digest changes after approval, the old approval no longer applies. Gates must re-run per policy.

## 10. Recording Chain of Custody and Deployment Records

### Tracking Artifacts from Source to Runtime

Chain of custody connects events:

1. Source revision accepted.
2. Workflow/build definition selected.
3. Builder executes build.
4. Artifact digest generated.
5. Provenance and signature issued.
6. SBOM, scans, and test evidence bound to digest.
7. Verifier accepts artifact per policy.
8. Promotion moves digest across repositories/environments.
9. Approval authorizes deployment.
10. Runtime receives exact digest and configuration.

Each event needs timestamp, principal, resource, outcome, and correlation ID. Do not rely solely on tag names or unlinked log lines.

### Deployment Records

A deployment record should store:

- Service and environment.
- Artifact coordinate and digest.
- Source repository/revision.
- Builder identity and build run ID.
- Provenance/signature/SBOM references.
- Verification policy version and result.
- Scan/test evidence references.
- Deployment configuration revision/digest.
- Secret reference/version or workload identity binding.
- Approval/change record.
- Promotion event ID and deploy run ID.
- Runtime/platform manifest digest if applicable.
- Timestamp and rollout status.

This record helps answer which artifact is running, who built it, which evidence was verified, and who approved deployment.

### Retention and Log Integrity

Evidence must persist at least as long as an artifact can be deployed, rolled back, or investigated. Store with separate write/delete permissions, backups, and appropriate retention. Never grant artifact-producing jobs permission to delete their own provenance, scan reports, or deployment records.

## 11. Rollback Using Verified Artifacts

Rollbacks should select a previously deployed digest that remains valid under security policy. Do not rebuild from an old tag and assume the output matches the prior release.

Before rolling back:

- Verify artifact digest, signature, and provenance remain valid.
- Check whether the artifact was revoked or quarantined.
- Check current vulnerability status and active waivers.
- Verify compatibility with databases/schemas and configurations.
- Record approval or incident decision.
- Deploy by digest and log a new deployment event.

If an old artifact was revoked due to compromise, do not use it merely for a fast rollback. Select a verified safe digest or build a new candidate through the full process.

## 12. Example: Building, Verifying, and Promoting the Same Image

Suppose service A must be released through staging and production. The pipeline uses a dedicated builder, candidate registry, and release repository.

1. Trusted workflow runs on an accepted commit.
2. Ephemeral builder pulls pinned source and dependencies.
3. Builder creates image, computes digest, and uploads candidate.
4. Builder issues provenance with source revision, builder identity, workflow, materials, and subject digest.
5. Signing service verifies claims and signs provenance/attestation.
6. SBOM and scan reports are generated, all referencing the same digest.
7. Independent verifier checks signer, builder, source, materials, subject digest, and policy.
8. Release gate accepts only when all mandatory evidence passes.
9. Promotion service copies image and evidence to the staging repository, verifying digest after copy.
10. Staging deploy job pulls by digest and applies separate staging config.
11. Staging results are tested; approval records the same digest and config revision.
12. Promotion service moves that exact digest to the release repository and re-verifies.
13. Production deploy job pulls by digest and applies separate production config.
14. Deployment record stores digest, evidence, approvals, and run ID.

Image reference example:

```yaml
image: registry.example/release/service-a@sha256:<VERIFIED_DIGEST>
```

Release tags can be attached for discovery, but runtime must use the digest. If a promotion step yields a different digest, the pipeline halts and treats the destination object as a candidate requiring re-verification.

Flow model:

```mermaid
flowchart TD
    SRC["Source revision + protected workflow"] --> BUILD["Isolated trusted builder"]
    BUILD --> ART["Artifact + digest"]
    BUILD --> PROV["Provenance"]
    ART --> SIGN["Signing service"]
    PROV --> SIGN
    SIGN --> EVID["Signed evidence"]
    ART --> VERIFY["Independent verifier"]
    EVID --> VERIFY
    VERIFY --> GATE{"Policy and security gate"}
    GATE -->|Fail| HOLD["Reject / quarantine"]
    GATE -->|Pass| PROMOTE["Promote same digest"]
    PROMOTE --> STAGE["Staging + staging config"]
    STAGE --> APPROVE["Production approval"]
    APPROVE --> PROD["Production + production config"]
    PROD --> RECORD["Deployment and custody record"]
```

## 13. Testing Verifiable Builds

Run on staging registries and runners. Use test artifacts to confirm both allowed and rejected cases.

| Test Case | Expected Outcome |
|---|---|
| Artifact has valid provenance and signature from approved builder | Verifier accepts |
| Provenance subject digest differs from downloaded artifact | Reject |
| Signature valid but signer outside trust policy | Reject |
| Builder identity outside allowlist | Reject |
| Source revision is mutable branch/tag without commit identity | Reject or require additional evidence per policy |
| Unapproved workflow definition | Reject |
| Material digest mismatches lock/build record | Reject |
| Provenance missing mandatory fields | Reject |
| PR builder attempts to create release attestation | Signing service rejects |
| Candidate artifact copied to staging | Destination digest equals source digest |
| Registry copy drops signatures/referrers | Promotion halts |
| SBOM or scan report references different digest | Gate rejects |
| Tag moves after scanning | Consumer detects digest mismatch |
| Staging and production configs differ but are versioned | Allowed per policy |
| Job attempts to rebuild in promotion stage | Policy rejects |
| Approval bound to old digest while artifact changed | Requires new approval |
| Artifact revoked or quarantined | Cannot promote/deploy |
| Deployment record missing evidence or digest | Gate does not complete |

### Acceptance Criteria

- Builder identity and workflow definition are explicitly identified.
- Source revision and critical materials are pinned or recorded per policy.
- Builds run in isolated environments with least privilege.
- Artifact digest is computed on final content and verified after upload.
- Provenance uses an accepted schema with matching subject digest.
- Signatures are verified against approved signer identities/trust roots.
- Independent verifier checks builder, source, materials, invocation, and policy.
- SBOM, scan, and test evidence reference the exact digest.
- Promotion moves the same artifact and verifies digest at destination.
- Environment configs are versioned separately; secrets are not embedded in artifacts.
- Approvals and deployment records reference specific digests.
- Rollbacks use verified artifacts rather than rebuilding from old tags.
- Logging and response procedures exist when provenance, signatures, or digests fail.

## 14. Monitoring and Responding When Evidence Is Invalid

### Signals to Monitor

Alert when:

- Builder identity or workflow definition changes outside policy.
- Provenance lacks materials or records invalid source revisions.
- Signatures come from unapproved signers.
- Subject digest mismatches artifact.
- Scan/SBOM/test evidence references a different digest.
- Artifact is altered after verification or approval.
- Promotion drops referrers or alters digests.
- PR jobs request signing/release identities.
- Deployments use mutable tags or unverified digests.
- Evidence is deleted, modified, or unreachable.

### Response

When an invalid artifact or provenance is detected:

1. Halt further promotion/deployment.
2. Preserve digest, provenance, signature, verification result, and run ID.
3. Quarantine suspicious artifacts and evidence.
4. Identify involved builder, workflow, source revision, and principals.
5. Revoke workload identities or signing permissions at risk of abuse.
6. Identify environments and consumers that received the artifact.
7. Inspect registries, caches, runner images, and signing services.
8. Rebuild from verified source/materials if necessary; generate new digests and evidence.
9. Re-run scans, verification, and approvals.
10. Update deployment records and preserve audit evidence.

If a builder or signing service is compromised, evaluate every artifact signed during the affected window. Valid signatures from that period are insufficient to conclude artifacts are trustworthy.

## 15. Checklist for Reviewing Verifiable Builds and Promotion

- [ ] Source repository, immutable revision, and workflow definition are recorded.
- [ ] Builder identity is separated from initiating actor and approving principal.
- [ ] Runners/build services are protected, isolated, and reproducible.
- [ ] Materials, dependencies, base images, and toolchains are pinned or have digests recorded.
- [ ] Output-affecting build arguments are recorded; secret values do not appear in evidence.
- [ ] Artifact digest is computed on the final output.
- [ ] Digest is verified after upload to candidate registry.
- [ ] Provenance includes subject digest and accepted schema.
- [ ] Signing services or keyless identities are protected and enforce allowlists.
- [ ] Independent verifier checks signer, builder, source, materials, and policy.
- [ ] SBOM, scan reports, and test evidence reference the exact digest.
- [ ] Promotion copies the same artifact and verifies digest at destination repository.
- [ ] Signatures/referrers/attestations remain retrievable after promotion.
- [ ] Environment configs and secrets are managed outside the artifact.
- [ ] Approvals bind to digest, environment, and config revision.
- [ ] Deployment records store source, builder, evidence, digest, and principal.
- [ ] Rollbacks use verified and still-permitted digests.
- [ ] Alerts and response procedures exist when builder, signer, provenance, or digest is compromised.

Building one verified package and promoting the same package across environments connects build process evidence to actual deployed content. Builders are authenticated, inputs are recorded, artifacts have immutable digests, provenance is signed, and independent verifiers check prior to promotion. When every environment uses the same digest with separate configurations and approvals, organizations can prove the inspected package is the exact deployed package while maintaining chain of custody from source revision to runtime.
