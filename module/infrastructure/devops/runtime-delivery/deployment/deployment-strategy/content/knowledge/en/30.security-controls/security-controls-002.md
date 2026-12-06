# Verifying Artifact Provenance and Protecting Integrity Before Release

> **Chapter:** Security and Controls  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing Recreate, Rolling Update, Blue-Green, and Canary deployment strategies by downtime requirements, resources, and risk levels. Learners practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud platforms.

## Learning Objectives

After this lesson, learners can:

1. Distinguish between artifact identity, checksums/digests, digital signatures, SBOMs, and provenance attestations.
2. Explain the trust chain from source commit, dependencies, builder, build run, and artifact registry to the deployment environment.
3. Identify points where tampering or alteration can occur in CI/CD and the supply chain.
4. Create and verify artifact signatures using managed-key or keyless identity models.
5. Read provenance to inspect the source repository, commit, builder identity, build parameters, and artifact digest.
6. Use SBOMs and vulnerability scans as distinct forms of evidence in release gates.
7. Design a build-once pipeline that promotes the exact same digest across environments.
8. Apply policy verification prior to deployment and at the Kubernetes admission/runtime boundary.
9. Prevent tag mutation, dependency confusion, runner compromise, secret leakage, and TOCTOU.
10. Manage exceptions, audits, trust revocation, and incident response when an artifact or signing identity is compromised.

## 1. Why Verify Artifact Provenance?

A deployment does not merely push a file or container image to production. It introduces into the system an artifact created from source code, dependencies, build tools, runners, pipeline configurations, and build parameters.

If you check only the image name or tag, you cannot be certain:
- Which repository built the artifact.
- Which commit produced it.
- Which dependencies and tool versions were used.
- Which pipeline/builder constructed it.
- Whether it was modified after the build.
- Whether it was signed by a trusted identity.
- Whether it satisfies the policies of the target environment.

For example, two images carrying the same tag **catalog-api:v17** can hold two different manifests/digests if the tag was overwritten. If staging tested the first image while production pulls the second, test results no longer apply to the released artifact.

**Provenance verification answers how and where an artifact was created. Integrity verification answers whether the content still matches the approved identity.** Both are required before release.

## 2. Distinguishing Types of Evidence

These mechanisms are often mentioned together, but they answer different questions.

| Mechanism | Question Answered | Does Not Prove on Its Own |
|---|---|---|
| Hash/checksum/digest | Does the content match a known digest? | Who created the artifact or whether the source is trustworthy |
| Digital signature | Did an identity holding a key/credential sign this digest? | That the artifact is safe or the source is non-malicious |
| Provenance attestation | From which source, builder, and process was the artifact created? | That the builder/source is automatically trustworthy if policy does not inspect it |
| SBOM | Which components/dependencies does the artifact declare it contains? | That the SBOM is 100% complete or free of vulnerabilities |
| Vulnerability scan | Were vulnerabilities detected per the database/rules at scan time? | That no unknown vulnerabilities exist or that the artifact has valid provenance |
| Policy evaluation | Does the evidence satisfy release conditions? | That all runtime risks have been eliminated |

### 2.1. Digests Identify Content

For OCI images, a digest typically takes the form:

```text
registry.example.com/catalog-api@sha256:<64-hex-character-digest>
```

A digest is computed from the content of the identified object. If the content changes, the corresponding digest changes. When deploying by digest, the system requests the exact referenced content rather than resolving a mutable tag.

Key distinctions:
- **Tag:** a human-readable name that a registry may allow to be updated.
- **Digest:** an immutable content identifier based on a hash.
- **Signature:** evidence that an identity signed a specific digest.
- **Attestation:** a structured statement bound to a subject digest.

A digest detects content that differs from a known digest, but does not by itself state who built the image.

### 2.2. Digital Signatures Bind an Identity to a Digest

A digital signature confirms that a signer signed the corresponding content/digest with a private key or credential. Verifiers use a public key or trust identity to check it.

A signature is meaningful only when the verifier knows:
- Which trust root is accepted.
- Which identities are permitted to sign this type of artifact.
- Whether the credential has the expected issuer/audience/subject.
- Which digest the signature is bound to.
- Whether the certificate or key is still valid and trusted.
- Whether there is any evidence of revocation or compromise.

A valid signature does not mean an artifact is safe. It proves the link between the signer and the artifact under the chosen trust policy.

### 2.3. Provenance Describes the Build Process

Provenance is structured evidence about the build source and process. A statement can describe:
- The subject artifact digest.
- Source repository and commit.
- Build definition and parameters.
- Builder identity.
- Resolved dependencies.
- Build invocation/run ID.
- Build timestamp and related metadata.

Verifiers must evaluate these fields against policy. For instance, accept only artifacts built by the production builder, from the official repository, on a protected branch, and from a reviewed commit.

### 2.4. SBOMs Describe Components

An SBOM (Software Bill of Materials) lists components, packages, versions, dependency relationships, and related metadata. Common formats include SPDX and CycloneDX.

SBOMs help:
- Locate affected artifacts when a new vulnerability is discovered in a dependency.
- Analyze licenses.
- Understand direct and transitive dependencies.
- Support incident response and patch prioritization.

An SBOM must be bound to a specific artifact digest. An SBOM generated from a source tree that fails to reflect the final binary may miss components added during build stages or runtime packaging.

### 2.5. Scans Are Point-in-Time Assessments

Vulnerability scans depend on:
- The vulnerability database.
- The scanner version.
- Rules/configuration.
- OS/package metadata.
- Reachability/context if supported by the scanner.
- The time of the scan.

A "no findings" result does not mean an artifact has no security flaws. Store the scanner version, database timestamp, policy thresholds, and report so it can be re-evaluated when threat intelligence changes.

## 3. The Trust Chain from Source to Production

A basic trust chain:

```mermaid
flowchart LR
    A[Reviewed source commit] --> B[Trusted CI builder]
    B --> C[Build artifact]
    C --> D[Digest and signature]
    C --> E[Provenance and SBOM]
    D --> F[Artifact registry]
    E --> F
    F --> G[Release verification]
    G --> H[Deployment admission]
    H --> I[Running workload]
```

Every arrow is a control point. If the runner is compromised, a signature may be valid yet produced for a malicious artifact. If the registry is tampered with, digest pinning and signature verification detect mismatched content. If admission policy is bypassed, unverified artifacts can still run.

### 3.1. Components to Identify

| Component | Trust Question |
|---|---|
| Source repository | Who has permission to modify code and pipelines? |
| Commit/revision | Are there reviews, branch protection, and provenance? |
| Dependencies | Are versions, checksums, sources, and lockfiles pinned? |
| Build definition | Who can modify workflows/build scripts? |
| Builder/runner | Is it ephemeral, isolated, and running with a distinct identity? |
| Artifact | Does it have a digest, signature, SBOM, and provenance? |
| Registry | Are access control, retention, auditing, and immutability in place? |
| Release controller | Does it verify the artifact before promotion? |
| Admission policy | Does it block artifacts missing or failing evidence? |
| Runtime | Are drift and running image identities monitored? |

### 3.2. Trust Boundaries

Not all CI jobs carry the same trust level:
- Pull requests from forks may contain untrusted code.
- Build jobs with permission to publish artifacts have higher impact than test jobs.
- Jobs with permission to sign artifacts must be strictly protected.
- Deployment jobs with production permissions need separate identities.
- Shared runners can create cross-job risks if not isolated.

Separate jobs by permission and trust level. Do not grant signing credentials or production deploy permissions to workflows running arbitrary code from forks.

## 4. Protecting Source and Build Definitions

### 4.1. Source Repositories

Minimum controls:
- Protected branches.
- Required reviews and status checks.
- CODEOWNERS or review mechanisms for pipelines/security policies.
- Commit history and auditing.
- MFA/SSO for privileged contributors.
- Incident procedures for leaked secrets in Git.
- Controls against force pushes and branch deletion.
- Clear authorization on who can create release tags.

Signed commits/tags add evidence of the signer's identity, but review policies and signer permissions must still be checked. A commit signature does not prove the code is safe.

### 4.2. Build Scripts and Workflows Are Privileged Code

A change in a pipeline can:
- Exfiltrate secrets.
- Alter dependency sources.
- Skip tests or scanners.
- Sign an artifact different from the one tested.
- Overwrite a published tag.
- Forge provenance.

Protecting workflows:
- Require separate review for pipeline changes.
- Pin actions/plugins to immutable commits or controlled versions.
- Scope token permissions per job.
- Separate build, sign, attest, and deploy.
- Prevent untrusted PRs from invoking signing jobs.
- Use protected environments for production approvals.
- Audit policy changes.

### 4.3. Building from Immutable Commits

Release manifests should reference the full commit SHA and artifact digest. Never build production from a branch head that could advance after approval.

If a pipeline accepts a tag, verify that the tag points to an approved commit. Do not trust only a tag name like **v17.0.0**.

## 5. Protecting Dependencies and Build Inputs

### 5.1. Pinning Dependencies

Use lockfiles and explicit version constraints for:
- Package managers.
- Base images.
- OS packages.
- Compilers/build tools.
- Helm charts.
- Terraform providers/modules.
- Git submodules.
- Build actions/plugins.
- Code generators.

Using wide version ranges or floating tags means the same source commit can produce a different artifact at another time.

### 5.2. Verifying Checksums and Package Signatures

When a package repository supports checksums or signatures:
- Verify against the package source's trust root.
- Record package versions and digests.
- Use only approved repositories.
- Block unwanted package sources.
- Record dependency resolution in provenance/SBOM.

A checksum from the same source is not independent of that source. If an attacker controls both the package and the checksum downloaded from the same place, the checksum does not protect against source compromise.

### 5.3. Dependency Confusion and Typosquatting

Risk arises when a package manager mistakenly selects a public package sharing an internal package's name or when a developer misspells a package name.

Countermeasures:
- Namespace/scope internal packages.
- Prefer managed private registries/proxies.
- Lock package sources and registry order.
- Pin exact versions and checksums.
- Review dependency additions.
- Monitor new packages and maintainer changes.
- Restrict network egress from build runners.

### 5.4. Base Images

A base image is also a dependency. Record:
- Image name and digest.
- OS release.
- Package inventory.
- Builder/base image provenance if available.
- Patch policy.
- Scan results and timestamps.

Do not use mutable tags such as **latest** as a reproducible baseline. Updating a base image must be a tested change that produces a new artifact.

## 6. Building in a Trusted Environment

### 6.1. Runner Isolation

Build runners should be:
- Ephemeral or cleanly recreated after each job.
- Filesystem- and process-isolated.
- Free of shared untrusted writable caches.
- Restricted in network egress.
- Non-privileged unless required.
- Bound by resource/time limits.
- Assigned job-specific identities.
- Cleared of workspace files and credentials upon completion.

Persistent runners can retain malware, credentials, or modified files from previous jobs. If long-lived runners are unavoidable, enforce strict hygiene, isolation, and auditing.

### 6.2. Secrets in Builds

Do not pass secrets if the build does not need them. If needed:
- Issue short-lived credentials.
- Use secret mounts/credential brokers instead of passing secrets on the command line.
- Never expose secrets to untrusted pull requests.
- Do not print environments or build contexts containing secrets.
- Never bake credentials into image layers.
- Revoke credentials after the job.
- Inspect artifacts and build logs for secret leakage.

Build outputs can accidentally include secrets if files are copied into an image or cache. Secret scanning must check source, build outputs, and relevant artifacts.

### 6.3. Cache Is an Input

Package/build caches speed up builds, but they are also a data source vulnerable to poisoning.

- Separate caches across trust boundaries.
- Do not allow untrusted jobs to write to caches used by trusted release jobs.
- Key caches by dependency lockfile and tool version.
- Verify checksums of downloaded artifacts.
- Purge or rotate caches when compromise is suspected.
- Document cache policies explicitly in the build definition.

### 6.4. Reproducible Builds

Reproducible builds aim to ensure that identical source and build inputs yield identical artifact bytes/digests. This helps detect altered build environments and enables independent verification.

Not all builds are immediately reproducible:
- Timestamps may vary.
- File ordering or archive metadata may be nondeterministic.
- Compilers/build tools may produce differing outputs.
- Dependencies may float.
- Builds may depend on network calls or environment variables.

Pin inputs and eliminate nondeterminism where possible. Where reproducibility is not yet achieved, provenance must still accurately record the builder and resolved dependencies; never claim reproducibility without verification.

## 7. Creating Immutable Artifacts and Managing Digests

### 7.1. Build Once, Promote the Same Artifact

Recommended workflow:
1. Build the artifact from an approved commit.
2. Obtain the digest.
3. Sign the digest and generate attestations.
4. Scan the artifact and evaluate policies.
5. Store the artifact in a managed registry.
6. Promote the exact same digest across integration, staging, pre-production, and production.
7. Do not rebuild merely because the environment changes.

Environment-specific configuration should be supplied externally to the artifact or built as a separately versioned artifact/config revision.

### 7.2. A Tag Is Not an Identity

Examples of tags that must not be relied upon as sole evidence:

```text
registry.example.com/catalog-api:stable
registry.example.com/catalog-api:production
registry.example.com/catalog-api:latest
```

These tags can be updated to point to new digests. Deployment manifests should reference verified digests:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

The digest in the example illustrates format only. Pipelines must substitute the actual digest from the build result. If the artifact is a multi-platform OCI index, the digest can identify the index; the runtime selects the architecture-appropriate child manifest using index metadata.

### 7.3. Post-Publish Artifact Checks

After pushing:
- Resolve the digest from the registry.
- Compare it with the build output digest.
- Pull the artifact by digest and re-verify.
- Verify signatures/attestations are bound to that exact digest.
- Inspect the manifest, platform, and layers.
- Verify the registry did not alter the content.
- Record the registry URI and digest in the release manifest.

Do not trust a "push succeeded" log line without recording the final resolved digest.

## 8. Artifact Signing: Key-Based and Keyless

### 8.1. Key-Based Model

In the traditional model:
- Private signing keys are held in a KMS/HSM or signing service.
- Pipelines receive controlled signing permissions.
- Public keys/trust bundles are distributed to verifiers.
- Key rotation and revocation follow formal procedures.
- Access logs capture every signing operation.

Never store long-lived private keys in repositories or build images. If file-based keys are used in a lab, use test keys only, restrict permissions, and never bring them into production.

### 8.2. Keyless Model

Keyless signing uses short-lived identities from an identity provider, typically via OIDC, to sign artifacts. Signatures can be recorded in a transparency log and tied to a certificate identity/issuer.

Verifiers must inspect accurately:
- OIDC issuer.
- Certificate identity/subject.
- Workflow/repository identity.
- Certificate validity and trust root.
- Transparency log inclusion/proof per policy/tool.
- Artifact digest.

Keyless does not mean no trust policy is needed. If a verifier accepts overly broad identities from an issuer, untrusted workflows may still be accepted.

### 8.3. Signing and Verifying Examples with Cosign

Key-based lab example:

```text
IMAGE="registry.example.com/catalog-api@sha256:<actual-digest>"

cosign sign --key cosign.key "$IMAGE"
cosign verify --key cosign.pub "$IMAGE"
```

Keyless example:

```text
IMAGE="registry.example.com/catalog-api@sha256:<actual-digest>"

cosign sign "$IMAGE"

cosign verify \
  --certificate-identity "https://github.com/example-org/catalog/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "$IMAGE"
```

The identities and issuers are illustrative examples. Substitute the actual approved builder/workflow identity. Check Cosign syntax and defaults against the pinned tool version.

Do not verify using only a broad repository name if multiple workflows or branches can publish artifacts. Policy should constrain the exact workflow path, ref, issuer, and builder identity.

### 8.4. Signature Verification Is Not a Vulnerability Scan

A signature answers "which identity signed this digest?" A scanner answers "what known issues were detected in the artifact at scan time?" Both policies are needed when both provenance and security posture are required.

## 9. Provenance Attestation and SLSA

### 9.1. What Should Provenance Contain?

A provenance statement should link:
- Subject artifact and digest.
- Predicate type/schema.
- Build definition.
- Source URI and resolved commit.
- Builder identity.
- Invocation ID.
- Resolved dependencies.
- Security-relevant build parameters.
- Build time and environment metadata.

Do not include secrets, tokens, or sensitive data in the predicate.

### 9.2. Example SLSA Provenance Structure

The snippet below is a condensed illustration of SLSA provenance concepts; production must conform to the selected schema/version and be emitted by a trusted builder:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/catalog-api",
      "digest": {
        "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.com/build-type/v1",
      "externalParameters": {
        "source": "https://github.com/example-org/catalog",
        "ref": "refs/heads/main"
      },
      "resolvedDependencies": [
        {
          "uri": "git+https://github.com/example-org/catalog",
          "digest": {
            "gitCommit": "7c1d8a4..."
          }
        }
      ]
    },
    "runDetails": {
      "builder": {
        "id": "https://ci.example.com/builders/release-v3"
      },
      "metadata": {
        "invocationId": "build-8421"
      }
    }
  }
}
```

Verifiers must not merely check that JSON is present. They must verify the attestation is signed by an accepted builder identity, the subject digest matches the deployed image, and source/build fields satisfy policy.

### 9.3. SLSA Is a Framework, Not a Marketing Label

SLSA provides a framework to raise assurance in the software supply chain, especially build provenance and build platforms. A level or claim is meaningful only when evaluated against the exact requirements of that framework version.

Do not conclude "SLSA compliant" merely because a pipeline outputs a provenance file. Verify:
- The builder meets the corresponding requirements.
- Provenance is generated by a trusted platform.
- Source and build parameters are validated.
- Appropriate build isolation and controls are in place.
- Attestations cannot be self-generated and self-signed by untrusted jobs.

### 9.4. Verifying Attestations with Cosign

Example:

```text
IMAGE="registry.example.com/catalog-api@sha256:<actual-digest>"

cosign attest --yes \
  --type slsaprovenance \
  --predicate provenance.json \
  "$IMAGE"

cosign verify-attestation \
  --type slsaprovenance \
  --certificate-identity "https://github.com/example-org/catalog/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "$IMAGE"
```

This illustrates the workflow. Verify the Cosign version, predicate type, schema, signer identity, and payload parsing method. An attestation can have a valid signature while containing a source or builder disallowed by policy.

## 10. SBOM and Vulnerability Evidence

### 10.1. Binding the SBOM to the Artifact

An SBOM must identify:
- Subject artifact/digest.
- Format and spec version.
- Generator/tool version.
- Creation timestamp.
- Package/component inventory.
- Dependency relationships.
- License metadata if required.

The SBOM should be generated from the final artifact or corresponding build output, not solely from source manifests when the image also installs packages during build stages.

### 10.2. SPDX and CycloneDX

Both SPDX and CycloneDX can describe software components and metadata. Organizations should choose the format matching their toolchain and policy, and pin versions/schemas so parsers yield consistent results.

### 10.3. Vulnerability Gates

A policy can evaluate:
- Severity.
- Exploitability/known exploited status.
- Reachability if supported by the scanner.
- Runtime exposure.
- Fix availability.
- Exceptions/mitigations.
- Age of the scan and vulnerability database.

Severity alone should not dictate absolute decisions. An unreachable critical vulnerability still needs evaluation; a medium vulnerability with an active exploit in an exposed component may require high priority.

### 10.4. Rescanning When Threat Intelligence Changes

An artifact's digest does not change, but vulnerability databases update continuously. Therefore:
- Store SBOMs indexed by digest.
- Store scan reports, scanner versions, and DB timestamps.
- Enable rescanning of already-released artifacts.
- Maintain a policy for handling deployed artifacts when new CVEs emerge.
- Link CVEs to running services/versions.

## 11. Registry and Artifact Storage Controls

### 11.1. Registry Permissions

Separate permissions:
- Build job: push artifacts to designated repositories.
- Signing job: sign digests after build/policy checks pass.
- Release job: read artifacts and evidence.
- Deployment identity: deploy only approved artifacts.
- Developer: no default permission to overwrite release artifacts.

Use least privilege and repository/project scoping. Do not share a single registry credential with admin rights across all pipelines.

### 11.2. Immutable Tags and Retention

If the registry supports immutable tags, enable them for release namespaces. Even so, deploying by digest remains the clearer identity choice.

Retention policies should preserve:
- Currently running artifacts.
- Versions within the rollback window.
- Signatures and attestations.
- SBOM/scan evidence.
- Build logs and release manifests per policy.

Deleting old artifacts too early can make rollback impossible. Keeping them indefinitely increases cost and data footprint; set retention according to release/incident requirements.

### 11.3. Replication and Mirrors

When replicating artifacts across regions/registries:
- Verify digests at both source and destination.
- Preserve signatures/attestations or associated referrers.
- Verify metadata after replication.
- Do not assume copying a tag preserves trust evidence.
- Record mirror URIs and digests.
- Test pulling from the exact registry production will use.

### 11.4. Do Not Trust a Cache or Mirror Merely Because It Is Internal

Internal registries can still be compromised or misconfigured. Keep signature verification at release/admission boundaries, audit write access, and check digests after mirroring.

## 12. Release Manifests and Promoting the Same Digest

### 12.1. Release Manifest

A release record should contain:

```yaml
release:
  id: catalog-api-2026-11-30-17
  source:
    repository: https://github.com/example-org/catalog
    commit: 7c1d8a4
  artifact:
    uri: registry.example.com/catalog-api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  evidence:
    signature: verified
    provenance: verified
    sbom: sbom-catalog-v17
    vulnerability_scan: scan-catalog-v17
  approvals:
    staging: approved
    production: pending
```

This is an example record; production must use a governed schema and store retrievable evidence references rather than plain text status flags.

### 12.2. Promoting Without Rebuilding

Standard flow:

1. Build artifact from an approved source commit.
2. Retrieve the digest from the build/push result.
3. Generate signature, provenance, and SBOM.
4. Verify signature and provenance.
5. Scan artifact and evaluate policies.
6. Deploy digest to integration.
7. Rehearse the exact same digest in staging/pre-production.
8. Promote that digest to production.
9. Record release ID, digest, config revision, and approval.

If a rebuild is needed due to a security patch or a change in baked-in configuration, that produces a new artifact with a new digest requiring fresh evidence.

### 12.3. Image Tags After Promotion

Tags such as **staging**, **candidate**, or **production** can be helpful for humans, but deployment automation must resolve and pin the digest. If a tag moves after approval, the release manifest must still point to the approved digest.

## 13. Pre-Release Verification Policies

### 13.1. What Should Policies Check?

A release gate can require:

- Artifact references use a digest, not solely a tag.
- Valid signature.
- Signer identity matches repository/workflow/issuer.
- Provenance subject digest matches the artifact.
- Source repository and commit are permitted.
- Builder identity is on the allowlist.
- Build type/workflow version is approved.
- SBOM exists and binds to the exact digest.
- Vulnerability scan is recent and meets thresholds.
- License policy passes or has an exception.
- Artifact has passed mandatory stages.
- Valid approval exists for the target environment.
- Release manifest has not changed after approval.

### 13.2. Policy-as-Code

Policies must be versioned and reviewed like source code. Implementations may use OPA/Gatekeeper, Kyverno, admission controllers, CI policy engines, or release orchestration services.

Policy must specify:
- Subject to verify.
- Trust roots.
- Allowed signer identities.
- Predicate types and schema versions.
- Required source/build fields.
- Vulnerability thresholds.
- Exception scope/expiry.
- Failure behavior when registries/verification services are unavailable.

Do not hard-code policies based solely on tags or repository names. Use digests and verified identity claims.

### 13.3. Fail Closed and Availability

If a verifier or registry is unreachable:
- Production deployments should generally fail closed when trust evidence cannot be verified.
- Verified trust metadata may be cached according to policy and TTLs.
- Behavior during temporary transparency log outages must be defined.
- Emergency overrides require an authorized approver, expiry, and audit logging.

Do not turn a verification service outage into a reason to bypass checks automatically.

## 14. Verification at Kubernetes Admission and Runtime

### 14.1. CI Verification Is Not Enough

A pipeline may verify an artifact, only for the manifest to be modified afterward, or another actor may create Pods outside the pipeline. Admission boundaries enforce policies across all workloads created in the cluster.

Admission policies can verify:
- Image references use digests.
- Signatures are valid per trust policy.
- Provenance/attestations meet conditions.
- Namespace/environment has the corresponding policy.
- Image registry is on the allowlist.
- Workloads cannot run unapproved images.

### 14.2. Admission Controllers

Verifier/attestation policies can be deployed via a policy engine or image verification controller. Verify:
- Does the controller support the right OCI format and signature backend?
- Which registry is queried for referrers/attestations?
- Does it verify certificate identity and issuer?
- What are its cache and timeout behaviors?
- Is the failure policy set to `Fail` or `Ignore`?
- Do namespace selectors cover the intended workloads?
- Does it support multi-arch digests and mirrors?
- Are policy updates reviewed and tested?

Do not assume merely installing an admission controller suffices. Test valid artifacts, missing signatures, wrong signers, mismatched provenance subjects, and unavailable verifiers.

### 14.3. Example Policy Logic

Pseudocode:

```text
for each container image in admitted workload:
    require image reference contains immutable digest
    verify signature for that exact digest
    require signer identity in approved release identities
    verify provenance subject equals image digest
    require source repository and commit are approved
    require builder identity is trusted
    require required SBOM and scan evidence exist
    reject if evidence is expired or policy fails
```

This describes logical intent rather than the exact syntax of a specific admission product. Implementations must map accurately to the chosen tool's API and semantics.

### 14.4. Runtime Drift

Admission checks occur at workload creation time. Afterward, you must:
- Monitor running image digests.
- Reconcile against release manifests.
- Detect workloads created outside pipelines.
- Monitor image pull errors or mirror mismatches.
- Audit Pod template changes.
- Alert when workloads run digests no longer permitted by policy.

Kubernetes status exposes the image ID/digest used by the runtime; compare it against the desired image digest and registry evidence rather than comparing tags alone.

## 15. TOCTOU and Binding Checkpoints to the Same Digest

TOCTOU (time-of-check to time-of-use) occurs when the verified artifact and the deployed artifact are no longer the same object.

Example:
1. Pipeline scans tag **catalog-api:candidate**.
2. The tag is overwritten after scanning.
3. Deployment pulls the updated tag.
4. Production runs an unscanned artifact.

Risk mitigation:
- Resolve tags to digests immediately after build.
- Scan, sign, attest, and verify by digest.
- Store the digest in the release manifest.
- Deploy by digest.
- Verify the exact digest inside the Pod spec at admission.
- Never re-resolve tags after approval.
- Verify digests after mirroring/replication.
- Protect release manifests and approval records from tampering.

The same principle applies to Helm charts, packages, function bundles, and binaries: use content digests/checksums, signatures, and immutable release records.

## 16. Protecting Artifact Types Beyond Container Images

| Artifact | Content Identifier | Evidence to Store |
|---|---|---|
| Container image | OCI digest | Signature, provenance, SBOM, scan |
| Helm chart | Package digest | Signature/provenance, chart version, values review |
| Terraform module/provider | Version + package checksum | Source provenance, provider lockfile, signature if supported |
| Function ZIP/bundle | SHA-256 checksum | Signature, source/build provenance, SBOM |
| VM image | Image ID/content digest | Build provenance, package inventory, scan |
| Static asset bundle | Archive/content digest | Signature, source commit, build attestation |
| Binary/library | SHA-256/package digest | Signature, provenance, SBOM, license scan |
| ML model artifact | Model file digest | Dataset/model lineage, builder identity, evaluation evidence |

Not every registry or ecosystem supports the same signature/attestation standard. Where native referrers are absent, store sidecar metadata in an access-controlled evidence store with explicit digest bindings.

## 17. Responding When an Artifact or Signer Is Compromised

### 17.1. Suspected Artifact Digest

1. Mark the digest as disallowed for promotion.
2. Block new deployments via release/admission policies.
3. Locate all environments currently running that digest.
4. Identify the source commit, builder run, signer, and dependencies.
5. Preserve artifacts, provenance, SBOMs, scan reports, and logs for investigation.
6. Stop or isolate workloads according to impact severity.
7. Build a new artifact from verified source.
8. Re-sign/re-attest with a clean trusted identity.
9. Re-deploy per the incident plan.
10. Evaluate potentially exposed credentials, caches, registries, and pipelines.

Do not delete evidence before completing the investigation.

### 17.2. Compromised Signing Key or OIDC Identity

- Revoke or disable the credential/key per procedure.
- Update trust policies to exclude the affected signer.
- Determine the time window and digests issued by that signer.
- Inspect transparency logs and audits.
- Re-verify retained artifacts against the new trust root.
- Rotate credentials and reduce privileges.
- Inspect pipelines/workflows for unauthorized changes.
- Re-generate signatures/attestations after verifying sources.

If the signer identity was a broad workflow, narrow trust policies to specific repositories, workflow paths, branches/refs, and environments.

### 17.3. Newly Disclosed Vulnerabilities

An artifact can have completely valid signatures and provenance yet later be affected by a new CVE. Process:
- Locate affected artifacts via SBOM/components.
- Identify running versions.
- Assess exploitability and exposure.
- Determine a fix/mitigation.
- Build a new artifact.
- Re-scan.
- Promote/rollback according to incident priority.
- Update exceptions and expiries if immediate patching is not possible.

Provenance does not replace vulnerability management.

## 18. Managing Exceptions and Audits

### 18.1. Exceptions Must Have Scope and Expiration

If an artifact does not pass policy yet requires emergency release, the exception must record:
- Exact artifact digest.
- Service/environment.
- Which policy is waived.
- Justification and incident/change ID.
- Risk owner and approver.
- Mitigations/compensating controls.
- Expiration timestamp.
- Closure conditions.

Never create wildcard exceptions for an entire repository or mutable tag.

### 18.2. Audit Trail

Store:
- Source commit and review.
- Build run ID/builder identity.
- Artifact digest.
- Signature verification result.
- Provenance verification result.
- SBOM/scan references and timestamps.
- Policy version/result.
- Approval identity/time.
- Environment and deployment revision.
- Rollback/promotion events.
- Exception and revocation events.

Audit records must answer: "which artifact is running, where was it built, who signed it, who approved it, and which policy version permitted it?"

## 19. Hands-On Example: Releasing Catalog API with Provenance

### 19.1. Scenario

Catalog API is built from the official repository. Production accepts only images that:
- Are built by the protected release workflow.
- Come from a protected branch.
- Have an immutable digest.
- Carry a signature from an approved identity.
- Have SLSA provenance whose subject matches the digest.
- Have an SBOM.
- Do not violate vulnerability/license policies.
- Are deployed using the same digest validated in staging.

### 19.2. Pipeline

1. Review and merge source commit.
2. Build in an ephemeral trusted runner.
3. Resolve dependencies from lockfiles and approved registries.
4. Build OCI image.
5. Push image and capture digest.
6. Generate SBOM from the artifact.
7. Generate provenance from the trusted builder.
8. Sign the image digest and attest evidence.
9. Verify signature identity and provenance subject.
10. Scan image and evaluate policy.
11. Deploy digest to integration/staging.
12. Rehearse rollout/rollback.
13. Production gate re-verifies evidence.
14. Deploy the exact digest.
15. Admission controller validates the image upon workload creation.
16. Store release manifest and audit trail.

### 19.3. Rejection Conditions

Reject the release if:
- The image is referenced only by tag.
- Build output digest differs from registry digest.
- Signature has the wrong identity or issuer.
- Provenance subject does not match the digest.
- Source commit is not from an authorized repository/branch.
- Builder is not on the allowlist.
- SBOM is missing or bound to the wrong artifact.
- Scan is stale or exceeds thresholds.
- Release manifest changed after approval.
- Admission verifier cannot verify per policy.

### 19.4. Rollback

Rollback requires:
- Selecting a previously verified digest.
- Checking that provenance/signature are still trusted.
- Checking schema/config compatibility.
- Deploying the older digest via the appropriate rollout strategy.
- Verifying runtime image ID.
- Recording the rollback release ID.
- Avoiding reusing an old tag without resolving its digest.

If an older digest was revoked due to compromise or vulnerability, never roll back to it merely because it used to run stably. Choose another verified artifact or apply a forward fix.

## 20. Pre-Release Checklist

| Item | Verification Question | Evidence |
|---|---|---|
| Source | Are the repository/commit approved? | Commit SHA and review |
| Pipeline | Is the build definition protected? | Workflow revision |
| Builder | Is the runner/builder identity trustworthy? | Builder attestation |
| Dependencies | Are lockfiles/sources/checksums verified? | Dependency resolution |
| Artifact | Does it have an immutable digest? | Registry digest |
| Signature | Is the signature valid and signer expected? | Verification report |
| Provenance | Do subject/source/builder/build params match? | Provenance attestation |
| SBOM | Is the SBOM bound to the final digest? | SPDX/CycloneDX report |
| Vulnerability | Is the scan fresh and within policy? | Scanner report/timestamp |
| License | Does license policy pass? | License report/exception |
| Registry | Are push/pull/retention permissions right? | Registry audit/config |
| Promotion | Do staging and production use the same digest? | Release manifest |
| Admission | Does the cluster enforce the same policy? | Admission test |
| Runtime | Do running images match the digest? | Runtime inventory |
| Exception | Are owner, scope, and expiry defined? | Exception record |
| Rollback | Is the older digest still trusted and compatible? | Rollback rehearsal |
| Audit | Is the entire chain traceable? | Release audit record |

## 21. Common Mistakes

1. **Using only tags to identify artifacts.** Tags can mutate; deploy by digest.
2. **Trusting checksums as proof of origin.** Hashes only identify content; signatures and provenance are required.
3. **Equating a valid signature with safe code.** A signer could build malicious code; check source, builder, and policies.
4. **Accepting any signer from the same OIDC issuer.** Trust is too broad; bind identity to specific repositories/workflows/refs.
5. **Generating provenance manually in untrusted jobs.** Attestations can be forged; rely on trusted builders to emit evidence.
6. **Failing to bind attestations to the subject digest.** Evidence might belong to another artifact; verify exact digests.
7. **Generating SBOMs from source without inspecting the final artifact.** Build-time packages can be missed; generate/reconcile SBOMs for the final artifact.
8. **Treating an SBOM as an infallible inventory.** Tools and ecosystems can omit data; record generator/version and coverage.
9. **Treating a passing scan as a guarantee of zero CVEs.** Databases evolve and zero-days exist; record timestamps and rescan.
10. **Sharing caches between untrusted PRs and trusted releases.** Cache poisoning can taint builds; isolate trust boundaries.
11. **Storing signing keys in repositories or images.** Keys can leak; use KMS/HSM or keyless identities.
12. **Exposing production secrets to forked pull requests.** Untrusted code can exfiltrate them; isolate workflows and permissions.
13. **Rebuilding images for production.** Produces an artifact different from what was tested; promote the same digest.
14. **Copying images to mirrors without checking digests.** Content or referrers may not be preserved; verify at the destination registry.
15. **Verifying in CI without admission controls.** Other actors can create workloads outside pipelines; enforce at the cluster boundary.
16. **Ignoring TOCTOU between scan and deploy.** Tags can be overwritten post-scan; scan/sign/attest/deploy by digest.
17. **Failing to protect pipeline configurations.** Attackers can edit workflows to sign arbitrary artifacts; review and pin actions.
18. **Lacking a key/identity rotation plan.** Prolongs credential compromise; define revocation, rotation, and re-verification.
19. **Deleting old artifacts before the rollback window ends.** Breaks recovery; retain per release policy.
20. **Rolling back to revoked digests.** Older artifacts may no longer be trusted; verify trust and vulnerabilities before rolling back.
21. **Lacking audit records linking commit-build-digest-deploy.** Impairs investigations; preserve release manifests and evidence.
22. **Creating exceptions without expiration.** Permanently disables policy; restrict by digest, scope, owner, and duration.

## 22. Self-Check Questions

**Question 1.** How does a digest differ from a tag?

*Answer guide:* A tag is a name that can be updated to point to different content. A digest identifies content via hash and is suited to pinning tested artifacts.

**Question 2.** What does a digital signature prove and what does it not prove?

*Answer guide:* It links a signer identity/key to a digest under a trust policy. It does not prove code is safe or that the builder/source is trustworthy without further checks.

**Question 3.** Why does provenance require a subject digest?

*Answer guide:* To prove that claims about source/builder/build run apply to the exact artifact being verified, preventing misuse of evidence from another image.

**Question 4.** How do SBOMs and vulnerability scans differ?

*Answer guide:* An SBOM lists components/dependencies; a scanner checks an artifact against vulnerability databases/rules at a specific point in time. The two forms of evidence complement each other.

**Question 5.** Why pin digests across staging and production?

*Answer guide:* So production runs the exact content that was tested and signed/attested, independent of mutable tags.

**Question 6.** Does keyless signing eliminate the need for a trust policy?

*Answer guide:* No. Verifiers must still check specific issuers, certificate identities, workflows/repositories/refs, and trust roots.

**Question 7.** Why is CI verification alone insufficient to protect a cluster?

*Answer guide:* Workloads may be created via other paths or manifests modified after CI. Admission policies verify images at the workload creation boundary.

**Question 8.** What should be done if a new vulnerability is disclosed for a signed, running artifact?

*Answer guide:* Use SBOMs to locate affected artifacts, assess exposure, build a fix, rescan, and deploy per incident policy. Valid signatures/provenance do not immunize artifacts against newly disclosed vulnerabilities.

## Conclusion

Protecting artifacts before release requires a chain of evidence connecting the source commit, dependencies, trusted builder, artifact digest, signature, provenance, SBOM, scan results, and deployment records. A digest identifies content; a signature binds content to a signer; provenance describes creation; SBOMs and scans support component and known-risk evaluation. No single piece of evidence replaces the whole chain.

Build once and promote the same digest, verify evidence at release gates and admission boundaries, restrict permissions for runners/signers/registries, and manage TOCTOU, exceptions, retention, and key rotation. During rollbacks, verify that the previous digest remains trusted and compatible with current state. In this way, every release can clearly answer which artifact is running, where it was built, who signed it, which policies accepted it, and how to respond when trust changes.
