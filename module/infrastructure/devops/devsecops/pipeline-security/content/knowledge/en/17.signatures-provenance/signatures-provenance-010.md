# Verifying Signatures at Publication and Deployment Points

Artifact signatures protect the supply chain only when consumers actually verify them before promoting artifacts into release channels or running them in target environments. Generating signatures inside a build job is insufficient: signatures can be skipped, verified against untrusted keys, or detached from the exact digest. A secure pipeline needs two distinct checkpoints: a **publication gate** before an artifact is published/promoted to a release channel and a **deployment gate** before an artifact is deployed or executed.

At publication, the system verifies the artifact stored in the registry, its signature, signer identity, provenance, and release policy criteria. At deployment, the deployment controller or admission control re-verifies the exact digest to be run, inspects signer/provenance against target-environment policies, and confirms approvals remain valid. These two points guard two distinct boundaries: entering official distribution channels and entering live operational environments.

For `DEVSECOPS_PIPELINE_SECURITY`, verification must rely on immutable digests, independently governed trust policies, and auditable evidence. Never treat a successful signing command as verification; never treat an approved tag as a content identifier; and never allow deployment to proceed merely because an artifact passed verification in a different environment.

## 1. Two Checkpoints and Protection Objectives

The **publication point** is where an artifact transitions from build/staging storage to a release repository, release channel, or location accessible to consumers for release. Before publishing, the system must confirm the artifact is genuinely produced by an authorized build and satisfies mandatory criteria. Uploading to a staging registry may happen beforehand; critically, the artifact is not yet promoted as a consumable release.

The **deployment point** is where an artifact is selected to run in staging, production, clusters, servers, or devices. Here, verify the actual referenced artifact, target-environment policy, approvals, and current trust state. A previously validly published artifact may later be revoked, its signer may be compromised, policy may tighten, or a tag may be repointed to different content.

| Checkpoint | Primary Question | Evidence to Inspect | Action on Failure |
|---|---|---|---|
| Post-build, pre-publication | Does the staged artifact have the exact digest, signer, and authorized build origin? | Digest, artifact signature, provenance, scan/SBOM, policy results | Hold in quarantine, do not promote |
| Post-promotion, pre-release visibility | Did content in the release repository preserve digest and evidence? | Source/target digests, retrievable signature/attestation, registry audits | Halt publication and investigate discrepancy |
| Pre-deployment | Is the exact artifact approved for this environment? | Digest, signer identity, provenance, scan freshness, approval, policy version | Deny admission or hold deployment |
| Runtime image/package pull | Does downloaded content match the verified digest? | Immutable digest and verification results at control plane/runtime | Refuse to execute mismatched content |

Not every organization needs four separate services. However, clearly define who verifies, where, using which policy, and where outcomes are stored at each boundary.

## 2. Distinguishing Upload, Publication, and Deployment

Pushing an artifact to a registry does not equate to publishing a release. A staging registry or namespace can store outputs before policy gates finish. Publication is the act of elevating an artifact into a release accepted by consumers or deployment environments. Deployment is the act of placing an artifact into an execution environment.

Separating these states enables pipelines to fail safely:

- **Built:** builder produced output and recorded digest.
- **Staged/quarantined:** artifact stored, not yet trusted by release consumers.
- **Verified:** signature, provenance, and policy checks passed for the specific digest.
- **Published/promoted:** artifact moved into release channels after gates passed.
- **Deployable:** artifact still satisfies target-environment policy and holds required approvals.
- **Deployed:** environment runs the exact approved digest.

Never represent the `verified` state via an overwritable tag or a self-set build job variable. Record decisions in the release controller/control plane, bound to digest, policy version, and verification timestamp.

## 3. Identifying the Exact Object to Verify

Before checking signatures, pinpoint the exact object. For package files, the target may be the file bytes. For OCI images, the target may be the manifest or image index. For release bundles, the target may be an archive or a manifest listing per-file digests.

Fields to retain:

- Registry/repository or artifact location.
- Artifact name/type and display version.
- Full digest including algorithm.
- OCI index digest and platform manifest digests for multi-platform images.
- Build run ID, source commit, and producer workflow.
- Signature/attestation references bound to the digest.

Never rely on filenames, tags, or version strings as sole keys. When a release manifest describes multiple files, verify the manifest signature and each file's digest against the allowed list; never ignore unexpected extra files inside an archive.

Immutable OCI reference example:

```text
registry.example.internal/team/service-api@sha256:<full-digest>
```

Digests must come from registries or authenticated release metadata. Never accept digests self-reported by pull request jobs and treat them as approved targets.

## 4. Trust Policy Must Be Independent of Checked Artifacts

Verifiers require a trust policy specifying permitted signers, issuers, repositories, workflows, builders, and artifact types. If the artifact-producing job can also edit trust policies or swap public keys used by the verifier, signature checking can be bypassed.

Trust policies should reside in protected repositories or policy governance services with restricted write access. Policy changes require review, audit, versioning, and effective timestamps. Untrusted jobs must never be allowed to:

- Add public keys or signer identities to allowlists.
- Disable verification steps or switch verifiers to permissive mode.
- Alter issuer/subject conditions to accept different workflows.
- Lower provenance requirements or skip scan/approval gates.
- Overwrite verification results consumed by the release controller.

Verifiers should retrieve policies from trusted control planes and log the policy version in results. If a policy cannot load or its version cannot be determined, the status must be `unknown/error` and handled under defined rules—never treated as a pass.

## 5. Signature Verification Has Two Layers

A signature can be mathematically valid while violating policy. Thus, verification requires two layers:

1. **Cryptographic verification:** the signature matches the content/statement and corresponding public key or certificate; payload was unmodified post-signing.
2. **Trust/policy verification:** signer identity, issuer, repository, workflow, ref, environment, and signing purpose fall within authorized bounds.

For example, a certificate issued by a valid issuer might belong to a different repository. If policy checks only the issuer without checking identity, another project's workflow could sign artifacts accepted by your pipeline. With key-based signing, the right public key is insufficient if that key is authorized only for staging artifacts yet used to publish to production.

Outcomes should distinguish at minimum: missing signature, invalid signature, unauthorized signer, identity mismatch, subject digest mismatch, policy load failure, and valid evidence. Different statuses require distinct reporting and handling.

## 6. Verifying Key-Based Signing

In key-based models, signers use private keys protected in KMS/HSM or a signing service; verifiers use public keys or certificates distributed through trusted channels. Never extract public keys from the unverified artifact itself and trust them by default.

Procedure:

1. Load public keys from governed trust stores or verifier configurations.
2. Fetch signatures bound to the artifact digest.
3. Verify signatures over the exact object.
4. Check key ID, purpose, and trust/rotation status per policy.
5. Match keys against permitted artifact types, repositories, and environments.
6. Store results alongside digest and policy version.

Example with Cosign and a reliably distributed public key:

```sh
IMAGE="registry.example.internal/team/service-api@sha256:<full-digest>"

cosign verify --key /etc/release-trust/cosign.pub "$IMAGE"
```

This is an illustrative command template; pin Cosign versions and inspect how your registry stores signatures. Public keys must originate from governed trust stores. When keys rotate or are revoked, verifiers must enforce updated policies and reassess artifacts signed during affected windows.

## 7. Verifying Keyless / Workload Identity Signing

Keyless signing uses issuer-authenticated workload identities, typically via short-lived certificates. Consumers must inspect exact issuers and certificate identities rather than checking merely that a certificate came from a trusted CA.

With Cosign, constrain identity and issuer during verification:

```sh
IMAGE="registry.example.internal/team/service-api@sha256:<full-digest>"

cosign verify \
  --certificate-identity "https://ci.example.internal/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://issuer.example.internal" \
  "$IMAGE"
```

Identity/issuer values above are illustrative examples. Obtain actual claims from your OIDC system and signer, then enforce strict constraints for repository, workflow, ref, or environment. Overly broad identity regexes can accept unauthorized workflows. Avoid generic `--certificate-identity-regexp` patterns without explicit justification and testing.

Keyless does not eliminate trust management. Protect issuers, OIDC audiences, workflow permissions, and token issuance conditions. If an untrusted job can claim an identity authorized for production signing, valid certificates can still be issued to the wrong workflow.

## 8. Publication Gate: Verifying Before Promoting Artifacts

A secure publication workflow can follow these steps:

1. Build jobs create artifacts inside isolated runners/builders.
2. Artifacts upload to a staging or quarantine registry; the registry returns a digest.
3. The signing service signs the exact digest using an authorized identity.
4. The builder or control plane issues provenance bound to the subject digest.
5. Scanners produce SBOMs and scan results bound to the same digest.
6. The release verifier checks signatures, signer identity, provenance, subject digest, and policy.
7. The release controller inspects scans, licenses, approvals, and exceptions.
8. If all gates pass, promote the exact digest to the release repository/channel.
9. Verify digest post-promotion and save release records.

Reference diagram:

```mermaid
flowchart TD
    A[Build in isolated runner] --> B[Push to staging/quarantine]
    B --> C[Receive digest from registry]
    C --> D[Sign artifact and issue provenance]
    D --> E[Generate SBOM and scan attestation]
    E --> F[Publication verifier]
    F --> G{Signature, identity, provenance, and security policy pass?}
    G -- No --> H[Keep in quarantine and raise finding]
    G -- Yes --> I[Promote exact digest]
    I --> J[Verify digest at release registry]
    J --> K[Mark published and log audit]
```

Artifacts may be pushed prior to signing because staging registries need objects for signers to reference. However, access permissions between staging and release channels must remain separated. Consumers must never treat staged artifacts as released merely because they exist in a registry.

## 9. Publication Verifiers Must Not Trust Build Jobs Alone

Build jobs routinely run repository code, build scripts, and dependencies. If the same job builds artifacts, self-reports `signature_verified=true`, and records release decisions, control boundaries collapse into one place.

For critical releases, establish independent verification components:

- Build jobs hold narrow permissions only to push to staging and request signing.
- Signing services authenticate caller identities and sign only permitted objects/origins.
- Attestation services issue provenance from authenticated build events.
- Release controllers fetch artifacts and evidence from registries/control planes and verify against policy independently.
- Only release controllers or promotion services hold write access to release channels.

Independence does not strictly mandate a separate commercial product. It can be a dedicated job with isolated identity and permissions, provided it pulls policies and evidence from trusted sources rather than trusting assertions written by prior jobs.

## 10. Verifying Provenance at Publication Points

Publication gates must confirm provenance accurately describes the artifact and build process. Typical claims to cross-check:

- Subject digest matches the staged artifact digest.
- Source repository/project is on the allowlist.
- Commit SHA/ref belongs to a protected branch or tag.
- Workflow definition and revision are reviewed versions.
- Builder identity belongs to a governed pool/service.
- Build type and parameters satisfy policy.
- Invocation/run ID links to build records.
- Attestation signer is authorized to issue provenance.

Verifying only the provenance signature is insufficient. Attestations can carry valid signatures from an allowed identity while naming unauthorized sources or builders. Verifiers must parse statements against schemas, check subjects, and evaluate claims.

If provenance lacks mandatory claims, treat the evidence as incomplete. Never infer builder identity from artifact names, runner names, or environment variables emitted by jobs.

## 11. Verifying Security Evidence at Publication Gates

Signatures and provenance prove links to signers and creation processes; they do not replace security gates. Before publishing, release controllers should verify results bound to the exact digest:

- SBOM reflects the exact artifact with documented generation scope.
- SCA checked dependencies and advisories per policy.
- Container/package scans inspected actual contents.
- Secret scans and configuration checks detected no disallowed data or settings.
- License decisions satisfy distribution obligations.
- Test/security results belong to the exact source revision and artifact.
- Exceptions carry valid approvers, scopes, and expirations.

Reports require scanner/tool versions, feed timestamps, policy versions, and subject digests. If a scanner crashes or returns `unknown`, policy must govern explicitly; never flip it to pass solely because the report signature is valid.

## 12. Promotion Must Preserve Digests or Issue New Evidence

After publication gates, artifacts may copy from staging to release registries or from internal registries to distribution registries. If content is unchanged and registries preserve object digests, signatures/attestations still reference that digest. If promotion repackages, converts, or modifies hashed objects, a new digest emerges.

Promotion workflow:

1. Fetch verified artifacts by source digest.
2. Copy/promote via controlled mechanisms.
3. Read the digest at the target registry.
4. Compare identical digest types and confirm invariance when exact copying is expected.
5. Verify signatures/attestations remain retrievable at the destination.
6. If digests change, create authenticated transformation links and rerun mandatory checks.
7. Log actor, timestamp, source/target registries, digests, and outcomes.

Never copy only tags and assume contents match. Never copy `verified` labels if a new digest has not been verified. Registry replication may require syncing referrers or signatures; test push, discover, pull, and post-replication verification.

## 13. Deployment Gate: Re-Verifying Immediately Before Execution

The deployment gate is the final check before artifacts enter execution environments. It should run inside deployment controllers, admission controllers, or governance components empowered to block deployments. A shell step inside the same job can help, yet if anyone able to edit manifests or omit the shell step can skip verification, enforcement lacks independence.

Before deployment, check:

- Images/packages are referenced by immutable digest.
- Actual digests match approved release records.
- Artifact signatures are valid and signer identities are authorized for the target environment.
- Provenance subject/source/builder/workflow satisfy policy.
- Security scans and SBOMs bind to the exact digest and remain fresh per policy.
- Approvals bind to the exact digest, target environment, and validity window.
- Signers, keys, issuers, and policies have not been revoked or altered in ways that invalidate trust.
- Artifacts are not quarantined or revoked.

Deployment controllers must use the exact verified digest. If deployment configs specify tags, resolve the tag once inside a trusted process, store the approved digest, and deploy by digest. Never let runtimes re-resolve tags after approvals complete.

## 14. Re-Checking in Staging and Production

Staging and production can enforce different policies. Artifacts permitted in test environments may lack production eligibility due to missing approvals, scan freshness, signer requirements, or data controls.

Example:

| Condition | Staging | Production |
|---|---|---|
| Artifact digest and signature | Mandatory | Mandatory |
| Signer identity | Permitted staging builder/release identity | Allowlisted production release signer |
| Provenance | Valid source and builder | Source/ref/workflow/builder meeting higher assurance tiers |
| Vulnerability policy | May permit select findings with remediation SLAs | Stricter blocking thresholds per organizational policy |
| Approval | Dev team or automated per workflow | Authorized approvers / environment approvals |
| Scan freshness | Per release schedule | May require re-evaluation near deploy time |
| Rollback artifact | Only stored and verified digests | Only approved and still-trusted digests |

This is a tiered example, not universal mandatory thresholds. Organizations must define concrete policies. Never use `verified in staging` as sole evidence for production if policies or evaluation timestamps differ.

## 15. Enforcing Verification in Kubernetes

Kubernetes does not automatically verify container image signatures simply because images are referenced by digest. Digests identify content, while signature/provenance checks must be enforced by admission controllers, policy controllers, or appropriate runtime integrations.

Common pattern:

1. Deployment controllers submit Pod/Deployment manifests carrying digest-based image references.
2. Admission control extracts image references and queries linked signatures/attestations.
3. Verifiers inspect signer identity, issuer, provenance, and policy for the namespace/environment.
4. On failure, admission rejects workload creation or updates.
5. On success, Pods are created; runtimes pull images by digest.
6. Audit logs capture policy version, digest, identity, and decision.

Policy engines or solutions like Sigstore Policy Controller, Kyverno, or Gatekeeper paired with verifiers can be used. Capabilities and schemas vary across tools; test versions, registry querying, attestation checks, and cache/offline behavior.

Conceptual policy example in pseudocode:

```yaml
policy:
  scope:
    namespaces: ["production"]
  image_reference:
    require_digest: true
    deny_mutable_tag_only: true
  signature:
    required: true
    allowed_issuer: "https://issuer.example.internal"
    allowed_identity:
      - "https://ci.example.internal/workflows/release.yml@refs/heads/main"
  provenance:
    required: true
    allowed_repository: "https://scm.example.internal/team/service-api"
    allowed_builder: "https://ci.example.internal/builders/protected-release"
  security_evidence:
    require_sbom: true
    require_scan_attestation: true
  on_missing_or_invalid_evidence: deny
```

This is an illustrative structure, not a native manifest for a specific admission product. Never deploy verbatim unless your tooling supports these exact fields. Translate into enforceable engine policies and test with forged artifacts.

## 16. Protecting Admission Controllers and Policy Engines

Admission controllers are critical enforcement points; if disabled, webhook configurations altered, or policies modified, verification collapses. Protect:

- Permissions to edit webhooks, controller deployments, service accounts, and policy resources.
- Trust stores, public keys, issuer allowlists, and certificate identity conditions.
- Registry credentials used to fetch artifacts/signatures/attestations.
- Network paths from controllers to registries and transparency services.
- Webhook failure policy settings.
- Audit logs for allow/deny decisions and policy edits.
- Controller, verifier, and dependency versions.

If webhooks use `failurePolicy: Ignore`, network errors or timeouts let requests proceed unchecked. For production namespaces, evaluate fail-closed modes or tightly bounded degraded modes with alerts and separate approvals. Never let infrastructure hiccups silently make verification optional.

Policy engines should run with dedicated identities without excessive deploy or workload-edit rights. Separate policy administration permissions from release-creation permissions so build jobs cannot relax admission rules.

## 17. Checking at Deployment Hosts or Non-Kubernetes Systems

Not every workload runs in Kubernetes. For VMs, bare metal, serverless platforms, or edge devices, verification can live inside deployment agents, package installers, or release controllers.

General requirements:

- Deployment agents accept artifacts strictly by digest from approved stores.
- Verify signatures and provenance prior to installation/execution.
- Check signers and policies matching the target environment/device group.
- Log actual installed digests into inventories and audit records.
- Prevent deployment scripts from swapping artifacts post-verification.
- Restrict agent privileges and credentials; prevent running applications from modifying trust stores.
- For offline devices, use pre-stored evidence bundles and versioned trust policies with explicit expiration/revocation rules.

Package managers or installers may support native signatures. Determine whether they sign files, repository metadata, or package indexes; check corresponding trust roots and policies. Never assume repository metadata signatures automatically verify separately downloaded post-install scripts or configurations.

## 18. Preventing TOCTOU Between Verification and Deployment

TOCTOU (time-of-check to time-of-use) occurs when the verified object and the actually used object diverge. For example, a pipeline verifies tag `release`, and the tag updates before the cluster pulls the image. Or a file is verified inside a workspace and overwritten by another process before the installer runs.

Mitigations:

- Verify via immutable digests, never solely by tags or filenames.
- Store approved digests inside deployment records.
- Deploy exact verified digests; never re-resolve tags.
- Keep artifacts immutable or restrict write/delete permissions post-publication.
- On filesystems, check digests immediately prior to installation and block other processes from writing files.
- With OCI, have runtimes pull by digest; verify actual platform manifest digests if required by policy.
- Bind approvals to digests and environments, never plain version strings.

If artifacts are downloaded multiple times, verify digests on the final content used by deployment agents. Never verify one temporary file and install another sharing the same name.

## 19. Evidence Freshness and Policy Changes

Signatures and digests do not expire simply with time, yet trust policies and security data evolve. Signers can be revoked; dependencies can accumulate new advisories; approvals can expire; builders can be discovered compromised.

Deployment policies should specify:

- Maximum age from last scan to deployment.
- When advisories/feeds must be re-evaluated.
- Handling for revoked signers/keys/issuers.
- Approval lifetimes and environment scopes.
- Minimum accepted policy versions.
- How previously deployed artifacts are reassessed during new incidents.
- When rebuilds, rescans, or simple re-evaluations of existing evidence suffice.

Do not force re-signing solely because scans rerun if content is unchanged; issue new scan attestations bound to the same digest. Conversely, never reuse old scan reports for a different artifact digest solely because version strings match. Evaluate freshness per evidence type and policy rather than enforcing one blanket timeout across everything.

## 20. Handling Revoked Signers/Keys

When a key or workload identity is compromised, signatures can still verify mathematically. Verifiers need awareness of trust state and affected windows. When signers are revoked, policy must dictate which artifacts are rejected, held, or re-verified.

At publication:

- Block revoked signers from issuing new releases.
- Reassess artifacts in staging or published within the suspect window.
- Revoke release records or move artifacts to quarantine when required.

At deployment:

- Check updated trust stores/policies prior to deploying.
- Reject artifacts whose signers are no longer accepted under policy.
- Determine whether running workloads need rollback/redeployment.
- Log specific decisions and reasons rather than generic "signature failed" messages.

If offline systems have not received updated trust policies, distribute revocation/denylists and cap how long stale policies remain valid. Never treat outdated trust stores as valid indefinitely.

## 21. Handling Unavailable Registries or Verification Services

Publication/deployment processes may fail to reach registries, transparency logs, issuers, or policy services. These are control errors, not valid signature outcomes.

Policies should classify:

- **Verified:** all mandatory evidence retrieved and validated.
- **Rejected:** invalid signatures, unauthorized signers, digest/subject mismatches, or policy-violating claims.
- **Unknown/unavailable:** unable to reach evidence or policy services; inconclusive.
- **Expired/stale:** evidence present yet too old or using superseded policies.

For production, generally fail closed when mandatory evidence is missing. For offline workflows, use pre-verified bundles, signed/versioned trust policies, time limits, and revocation update workflows. Never cache a `pass` decision indefinitely.

For lower-risk development environments, organizations may permit time-bound degraded operation, provided `unknown` states are logged, audit events emitted, and compensating reviews enforced prior to promotion. Never display degraded states as verified.

## 22. Retaining Audit Records for Publication and Deployment

Every decision must be reconstructible: which artifact was checked, which evidence was used, which policy applied, and who/what authorized the action.

Audit records should include:

- Artifact repository, name, type, and full digest.
- Source repository, commit, workflow, run ID, and builder identity.
- Signature references, signer identity, issuer, and verification outcome.
- Provenance/SBOM/scan attestation references with subject digests.
- Scanner versions, feed timestamps, policy versions, and finding summaries.
- Approval identities, environments, timestamps, and expirations.
- Publication/promotion actors, source/target registries, and post-promotion digests.
- Deployment controller/cluster/namespace/targets and actual running digests.
- Decision (allow/deny/unknown), rationale, and timestamps.

Audit records must reside where untrusted jobs cannot alter them. Never log private keys, tokens, or secrets. Storing references to bundles/attestations rather than duplicating full payloads works, provided evidence stays accessible throughout retention periods.

## 23. Example: Release and Deploy Flow by Digest

The pseudocode below shows how release and deployment controllers coordinate around identical digests:

```text
# Publication gate
candidate = registry.fetch(staging_reference)
digest = registry.resolve_digest(candidate)

verify_artifact_signature(candidate, digest, publication_trust_policy)
verify_provenance(candidate, digest, approved_source_and_builder)
verify_sbom_and_scan(candidate, digest, publication_security_policy)
verify_release_approval(digest, release_environment)

registry.promote_by_digest(candidate, digest, release_repository)
assert registry.resolve_digest(release_repository, digest) == digest
record_publication_decision(digest, policy_version, evidence_refs)

# Deployment gate
requested = deployment_manifest.image
require_digest_reference(requested)
deploy_digest = parse_digest(requested)

verify_artifact_signature(requested, deploy_digest, environment_trust_policy)
verify_provenance(requested, deploy_digest, environment_source_policy)
recheck_security_evidence(deploy_digest, current_policy)
verify_approval(deploy_digest, target_environment)

admit_and_run_exact_digest(deploy_digest)
record_deployment(deploy_digest, cluster, namespace, decision)
```

This is illustrative logic, not a specific product API. `resolve_digest` runs solely within trusted steps to pin candidates; final deployment manifests must carry digests. Every verification function must inspect both signatures and policy claims, not merely signature existence.

## 24. Failure and Response Matrix

| Finding | Publication Gate | Deployment Gate |
|---|---|---|
| Digest mismatch | Hold artifact in quarantine, inspect registry/build outputs | Refuse execution; never pull fallback tags |
| Missing or invalid signature | Do not promote; require re-signing from trusted producer post-investigation | Admission deny or hold deployment |
| Signer outside allowlist | Reject release; inspect workflow/key identity | Reject despite mathematically valid signature |
| Missing/invalid provenance source or builder | Require regenerating evidence from authorized builder | Never deploy untraceable artifacts |
| Scan fail | Hold release, remediate findings or process valid exception | Block deploy under active policy |
| Stale scan/provenance | Rerun evaluation or issue new attestation | Re-evaluate before deploying |
| Expired approval / wrong environment | Do not publish to approval-gated channels | Reject deployment or require new approval |
| Unavailable registry/policy service | Hold as unknown; withhold publication per fail-closed policy | Fail closed or use policy-valid offline bundles |
| Digest changed post-promotion | Halt release, inspect transforms/copies | Reject digests mismatching release records |
| Revoked signer/key | Quarantine and reassess affected artifacts | Reject per updated trust policy; assess running workloads |

Never automatically re-sign an artifact merely to force verification to pass. If content or origin has issues, identify root causes, rebuild from approved source, and generate fresh digests/evidence.

## 25. Testing Publication and Deployment Enforcement

Tests must prove policies genuinely block invalid cases, not merely verify happy paths. Use dummy artifacts, canary signers, and staging environments; never use production keys or credentials for negative testing.

Minimum test cases:

- Artifacts with valid digests, authorized signers, and policy-compliant provenance pass publication/deployment.
- Artifacts modified post-signing are rejected.
- Valid signatures from different repositories/workflows are rejected.
- Provenance with subject digests differing from artifacts are rejected.
- Unallowlisted source commits or builders are rejected.
- Artifacts with threshold-exceeding scan findings are blocked from promotion despite valid signatures.
- Mutable tags swapped post-approval do not alter the deployed digest.
- Artifacts copied to other registries preserve digests and evidence or undergo re-evaluation.
- Staging approvals cannot authorize production when policy mandates separate approvals.
- Revoked signers or superseded policy versions are rejected.
- Registry/policy timeouts yield unknown status and execute defined fail policies.
- Disconnected admission controllers never silently allow production Pods to start.

Store test results, verifier/controller versions, trust policy versions, and test digests. Re-execute tests whenever upgrading registries, Cosign, admission controllers, issuers, or attestation schemas.

## 26. Checklist at Publication Points

Before promoting artifacts to release channels, confirm:

- [ ] Candidates are stored in staging/quarantine and identified by full digests.
- [ ] Digests are retrieved from registries or trusted metadata, never solely from tags.
- [ ] Artifact signatures verify cleanly against exact digests.
- [ ] Signer identity, issuer, and signing authority fit the repository/workflow/release channel.
- [ ] Provenance subject matches digest; source commit, workflow, and builder comply with policy.
- [ ] SBOM, scan, license, and test evidence reference the exact digest.
- [ ] Security findings and unknown statuses are handled per policy.
- [ ] Approvals and exceptions carry valid scope, approvers, and expirations.
- [ ] Release controllers evaluate policies independently; build jobs never self-declare pass.
- [ ] Promotion preserves digests or issues new evidence if content alters.
- [ ] Release registries restrict write/delete permissions and audit operations.
- [ ] Publication decisions, evidence references, and policy versions are stored.

## 27. Checklist at Deployment Points

Before permitting workloads to run, confirm:

- [ ] Deployments reference images/packages by immutable digest.
- [ ] Digests match published and approved release records.
- [ ] Signatures verify under the target environment's trust policy.
- [ ] Signer identities and issuers remain accepted, absent from denylists/revocation policies.
- [ ] Provenance source, builder, workflow, and subject digest satisfy policy.
- [ ] SBOM/scan evidence binds to exact digests and meets freshness criteria.
- [ ] Approvals bind to exact digests, namespaces/clusters/environments, and remain unexpired.
- [ ] Admission/deployment controllers enforce verification independently of app-supplied manifests.
- [ ] Verifier, registry, or policy service errors never default to pass.
- [ ] Runtimes pull exact digests without re-resolving tags post-verification.
- [ ] Audit records save decisions, actual digests, controllers, and policy versions.
- [ ] Procedures exist to revoke artifacts and assess running workloads on signer/builder compromise.

## 28. Guiding Principles

Place a publication gate before artifacts become official releases and a deployment gate immediately before artifacts run. Both gates verify immutable digests, signatures, signer identities, and provenance against independent trust policies. Publication gates additionally check scans, SBOMs, licenses, approvals, and promotion integrity; deployment gates re-verify active policies, freshness, environment approvals, and the exact running digest.

Never rely on mutable tags, never equate successful `cosign sign` calls with verification, and never assume Kubernetes checks signatures automatically. Use release controllers and admission/deployment enforcers with isolated permissions, protect trust stores and audit logs, and test invalid signatures, wrong identities, wrong subjects, stale evidence, and verification-service outages. Publish and deploy only exact verified and approved digests; when evidence is missing or mismatched, hold artifacts and follow incident processes rather than bypassing controls.
