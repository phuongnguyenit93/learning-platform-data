# Linking Artifacts to the Source Commit, Pipeline Run, and Build Environment

An artifact stored in a registry only tells you that a package, image, or binary exists at a specific location. To trust and audit that artifact, an organization must be able to answer: which commit produced it, which pull request introduced the change, which workflow and run executed the build, which builder ran it, what inputs were present in the build environment, and which deployment environments received it. If these links are scattered across logs or recorded using mutable tags, teams struggle to prove that a production artifact is the exact build that passed verification.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, every artifact must have an immutable content identifier and a set of metadata/provenance linking it to its source, pipeline run, builder, and build environment. Upon deployment, continue recording that digest alongside the target environment, approvals, and outcome. The goal is bidirectional traceability: from a commit, locate all related artifacts and deployments; from a running artifact, trace back to the source code and process that created it.

## 1. Traceability Chain from Source to Runtime Environment

A complete traceability chain typically consists of the following links:

1. **Source code:** repository, commit SHA, branch/tag, pull request, and review status.
2. **Build inputs:** lockfiles, resolved dependencies, base images, toolchains, modules, and data used to produce the artifact.
3. **Pipeline run:** workflow, job, run ID, attempt, trigger, parameters, and security gate results.
4. **Builder:** workload identity, runner image, operating system, architecture, and build configuration.
5. **Artifact:** type, name, version, digest, SBOM, and associated output files.
6. **Evidence:** provenance, attestation, signatures, verification results, and creation timestamp.
7. **Registry and promotion:** registry repository/package, publish timestamp, promotions, and metadata change history.
8. **Deployment:** deployed digest, target environment, approvers/approvals, deploy workflow, and actual outcome.

Each link requires a stable identifier and a verifiable relationship. For example, a tag like `release-2026.12` helps operators find a release, but trust relationships must rest on artifact digests and signed provenance. A run ID should be paired with the CI platform and repository because the same numeric ID can exist across multiple projects or organizations.

```mermaid
flowchart LR
    A[Repository + commit] --> B[Reviewed pull request]
    B --> C[Workflow run + attempt]
    C --> D[Builder identity + build environment]
    D --> E[Artifact + immutable digest]
    E --> F[Signed provenance / attestation]
    F --> G[Artifact registry]
    G --> H[Promotion decision]
    H --> I[Deployment environment + event]
```

The diagram illustrates the relationships that must be stored. One system may generate provenance during build, store artifacts in a registry, and record deployment events in a separate CD system; these components must share identifiers to connect the chain.

## 2. Using Digests as the Primary Artifact Identifier

Tags, filenames, and version labels are convenient for humans but can be overwritten or repointed to different content. A cryptographic digest computed over the artifact content uniquely identifies the generated data.

- Record the artifact digest after packaging—for example, the SHA-256 of the image manifest, package, or archive in the appropriate format.
- Use the digest in provenance, registry metadata, promotion decisions, and deployment manifests.
- Never rely solely on tag names like `latest`, `stable`, or `production`; tags are lookup labels, not proof of content.
- If an artifact comprises multiple components, record each component's digest as well as the composite manifest/index digest.
- For multi-architecture images, record both the manifest list digest and the actual child image digest executed per platform.
- When pulling an artifact from a registry, compute or verify the received digest against the approved digest.

Reference example:

```text
Registry: registry.example.invalid/platform/service-api
Lookup tag: 2.8.0
Immutable digest: sha256:<digest-of-image-manifest>
```

Tags help humans recognize a release; digests identify the specific content. Even if a tag is updated, the old digest still shows which artifact was built and deployed. Never use placeholder digests in real configurations; obtain digests from verified publish outputs.

## 3. Linking Artifacts to the Source Commit

A commit SHA identifies the state of a repository at a specific point in time. Provenance must record the exact revision checked out and used in the build, not merely the current branch name or release name.

Source information should include:

- Repository URL or identifier and source hosting system.
- Full commit SHA of the primary source.
- Branch or tag that triggered the workflow, if applicable.
- Pull request ID, reviewed commit, and final merged commit.
- Working tree state during build; release builds should come from a clean, deterministic revision.
- Submodules, Git LFS objects, generated sources, or secondary repositories affecting the output.
- Commit/tag signature verification details when required by policy.

Do not use branch names like `main` as proof of source because branches continue to move. For pull requests, distinguish among the reviewed head commit, merge commit, or post-merge commit actually built. If a workflow builds from a merge queue or constructs a synthetic merge commit, record the final revision of the built source tree.

If source files are modified during the build, generated, or patched after checkout, record those modifications as additional inputs. Avoid building releases from a dirty workspace or content that cannot be traced back to a reviewed commit.

## 4. Recording Pull Requests and Review Decisions

Commits identify source content, while pull requests and review history demonstrate which controls the change passed through. When auditing an artifact, you may need to prove that the change was reviewed and security gates passed before merge.

Link the following:

- Internal pull request ID/URL, repository, and head commit.
- Merge commit or final built revision.
- Approvers/approving teams and code owner review status.
- Required status checks and their results at merge time.
- Exceptions or bypasses, justification, approver, and related ticket.
- Merge timestamp and the workflow run that built that revision.

Do not embed tokens, unnecessary personal data, or confidential pull request content in public provenance. Record only the metadata needed to prove origin and control status; detailed links can reside in internal systems with appropriate access controls.

## 5. Linking to Specific Workflow Runs and Attempts

A workflow can execute multiple times for the same commit: automatic runs, reruns due to infrastructure failures, manual runs, or runs after parameter changes. Therefore, recording only a workflow name or run ID may be insufficient.

Record at minimum:

- CI platform and organization/project/repository identifiers.
- Workflow file or pipeline definition along with its revision.
- Specific workflow run ID and attempt/job ID.
- Trigger: push, pull request, tag, schedule, dispatch, or other event source.
- Start/end timestamps and final status.
- Non-secret build parameters, matrix/target platform, and selected environment.
- Relevant test, scan, policy gate, and approval results.
- Which specific run produced the artifact digest in question; do not infer from the most recent run.

If a run is retried, the new attempt may use a different runner, dependencies, or cache state. Explicitly record the attempt that produced the final artifact, and do not merge logs from different runs into a single piece of evidence.

## 6. Recording Builder Identity and Build Environment

The builder is the system or workload executing the build. Builder identity establishes who or which component is responsible for producing the artifact. The build environment describes execution conditions that can affect the output.

Builder metadata should include:

- Verified workload identity or service account, e.g., OIDC subject/issuer per policy.
- CI platform, runner pool, and runner type (hosted, self-hosted, ephemeral).
- Runner/container image digest, OS version, architecture, and toolchain.
- Compiler, SDK, runtime, package manager, and build tool versions.
- Non-secret build parameters, locale, timezone, and variables influencing output.
- Cache state, cache source, and sharing policy.
- Identity of the job/step authorized to sign or publish artifacts.

Do not record only runner labels like `linux-latest`; labels can point to different images over time. If the provider does not allow pinning runner images, record the actual version used by the job and document the limitation. For sensitive builds, prefer ephemeral runners provisioned from controlled images.

## 7. Distinguishing the Build Environment from the Deployment Environment

The build environment is where code is compiled, packaged, and turned into artifacts. The deployment environment is where artifacts are installed or executed, such as staging or production. These two environments have distinct purposes and permissions and must be recorded separately.

The **build environment** should describe:

- Runner image, OS, architecture, and toolchain.
- Resolved dependencies, registries/mirrors, and input digests.
- Network egress, cache, filesystem, and execution configuration.
- Builder identity and permissions granted within the job.
- Build parameters, normalized timestamps, or seeds if applicable.

The **deployment environment** should describe:

- Environment name/ID, cluster/project/account/namespace, or deployment region.
- Deployed artifact digest.
- Non-secret runtime configuration and secret references per policy.
- Deploy workflow, deployer identity, approver, and timestamp.
- Deployment outcome, health checks, rollout/rollback, and actual state.

Do not record runtime secrets in metadata. Use secret manager reference names or IDs and store access logs separately. Do not rebuild an artifact solely to bake in production-specific configuration or credentials; prefer promoting the same digest across environments and injecting runtime configuration at deployment time.

## 8. Provenance and Attestation

**Provenance** is a structured description of an artifact's origin and creation process: the subject artifact, which builder executed, which invocation ran, and which materials/inputs were used. An **attestation** is evidence packaged in a verifiable format, typically signed by a trusted identity.

Useful provenance typically contains:

- **Subject:** name and digest of the described artifact.
- **Builder:** identity of the system or workload that produced the artifact.
- **Build definition:** workflow, script, or build definition used.
- **Invocation:** non-secret parameters and execution context.
- **Materials:** source commit, dependencies, base images, toolchain, and other inputs.
- **Metadata:** timestamps, run ID, workflow revision, and fields needed for traceability.

Formats such as in-toto Statements and SLSA provenance provide schemas for describing these relationships. Using a standard format allows downstream tools to evaluate policies consistently. However, provenance is trustworthy only when generated by a verified builder, bound to the exact digest, and protected against tampering by unauthorized jobs.

## 9. Signing and Verifying Attestations

Attestations must be signed or protected using mechanisms that enable verification of the issuing identity. Depending on the platform, this can use signing keys managed in a KMS/HSM or keyless mechanisms based on workload identity/OIDC.

Principles:

- Only authorized release jobs or attestation services may generate signatures.
- The signing identity must be bound to a specific repository, workflow, and builder.
- Do not store private signing keys in repositories or expose them to jobs running untrusted code.
- Attestations must reference the exact artifact digest; never sign a mutable tag.
- Recipients must verify signature, trust root, issuer, subject, validity window, and policy before use.
- Policies should validate source repository, commit, workflow, builder, security gates, and materials according to risk level.
- Store verification evidence and logs for future investigations.

A valid signature only proves that the evidence was created by the corresponding identity and was not altered after signing. It does not by itself prove the source is safe or the builder was uncompromised. Both the signing identity and the claims inside the provenance must be verified.

## 10. Storing Metadata in Registries and Evidence Systems

Registries typically support metadata such as tags, labels, annotations, manifests, release notes, or links to attestations. These fields are useful for discovery, but they may carry separate write permissions and are not always immutable.

Storage design should separate:

- **Artifact content:** images/packages/binaries identified by digest and stored in repositories with restricted write access.
- **Human-readable tags:** versions, channels, or release labels for lookup; never used as the sole identifier.
- **Provenance/attestation:** signed evidence linked by digest and stored in the registry or a protected attestation store.
- **Build metadata:** run ID, commit, builder, environment, and gate results; stored in an audited system.
- **Deployment records:** deployed digest, environment, approvals, and rollout outcomes.

Separate write/delete permissions across the registry and metadata stores. A build job should not have permission to modify or delete evidence after publishing. Enable immutability/retention locks where supported by the platform, and protect audit logs from ordinary workload accounts.

## 11. Example Artifact-Linking Metadata

The JSON snippet below illustrates an internal record connecting an artifact to its source, run, and build environment. This is a reference structure, not a mandatory schema for a specific registry:

```json
{
  "artifact": {
    "name": "service-api",
    "version": "2.8.0",
    "digest": "sha256:<artifact-digest>",
    "registry": "registry.example.invalid/platform/service-api"
  },
  "source": {
    "repository": "https://code.example.invalid/platform/service-api",
    "commit": "<full-commit-sha>",
    "pull_request": "<reviewed-pr-reference>",
    "workflow_revision": "<workflow-commit-sha>"
  },
  "build": {
    "platform": "ci-platform/project",
    "workflow": "release.yml",
    "run_id": "<run-id>",
    "attempt": 2,
    "builder_identity": "<verified-workload-subject>",
    "runner_image_digest": "sha256:<runner-image-digest>",
    "toolchain": "<toolchain-manifest-reference>",
    "started_at": "<UTC-timestamp>"
  },
  "evidence": {
    "sbom_digest": "sha256:<sbom-digest>",
    "provenance_reference": "<signed-attestation-reference>",
    "security_gate": "passed"
  }
}
```

Do not store access tokens, secrets, private keys, or unnecessary personal data in the record. Angle-bracketed values are placeholders. Use real IDs from source systems, consistent timestamp formats, and digests computed from actual artifact contents.

## 12. Verifying Relationships Before Promotion or Deployment

Before moving an artifact from a registry to another environment, verify:

1. Does the downloaded digest match the built and approved digest?
2. Does the provenance/attestation have a valid signature and point to the exact digest as its subject?
3. Do the repository, commit, and workflow belong to allowed sources?
4. Is the builder identity in the allowlist and compliant with policy?
5. Are dependencies/materials verified and have security gates passed?
6. Do the run ID/attempt match the run that produced the final artifact?
7. Was the artifact built from a reviewed revision rather than a dirty workspace or untrusted branch?
8. Are environment approvals and deployment permissions valid?

If a required field is missing or cannot be verified, halt promotion and route to an exception process with an owner, justification, and expiration. Do not automatically accept an artifact simply because it resides in an internal registry; registries may contain experimental artifacts or artifacts written by overly permissive jobs.

## 13. Linking Artifacts Across Environments

A release process can promote the same artifact through development, staging, and production. Each promotion must record a separate event while preserving the exact content digest.

| Event | Metadata to Store |
|---|---|
| Publish | Digest, registry repository, version/tag, source commit, run ID, and provenance reference. |
| Deploy development | Digest, environment, deploy workflow, timestamp, and outcome. |
| Promote staging | Preserved digest, security gates, approvals, and rollout status. |
| Promote production | Preserved digest, approver, ticket/release reference, deployment identity, and outcome. |
| Rollback | Previous/new digest, reason, approver, related incident, and recovery status. |

If configuration must differ between environments, manage configuration as a separate deployment input and record its revision or digest. Never swap in a different build under the same version label. If a rebuild is necessary, generate a new digest and provenance, then rerun required security gates.

## 14. Tracing During Incidents or Vulnerabilities

When a vulnerability is discovered in a commit, dependency, or toolchain, teams need to quickly locate affected artifacts and environments. Conversely, when a suspicious artifact is detected in production, teams must trace back to the commit, workflow, and builder that produced it.

### From Commit to Artifact

- Search provenance/materials containing the commit SHA.
- Retrieve the list of artifact digests built from that revision.
- Look up registries, tags, SBOMs, and promotions.
- Identify which environments ran each digest.
- Assess which artifacts need blocking, rebuilding, or rolling back.

### From Artifact to Commit

- Obtain the digest from the registry or runtime deployment record.
- Locate attestations whose subject matches that digest.
- Verify signatures and builder identities.
- Inspect the source revision, workflow run/attempt, and dependency materials.
- Check approvals, security gates, and change history.
- If provenance is absent or digests mismatch, treat the artifact as lacking evidence and investigate under incident response procedures.

Never infer origin from tags, image names, or file creation timestamps. Those fields can be altered or duplicated.

## 15. Access Control, Retention, and Metadata Integrity

Metadata carries security value because it supports release decisions and investigations. If someone with artifact publish rights can also alter provenance or delete audit logs, the chain of evidence can be compromised.

- Separate permissions for building, publishing artifacts, signing attestations, promoting, and deploying.
- Restrict edit/delete access to tags, manifests, release metadata, and attestations.
- Store registry and CI audit logs in a system with restricted write permissions.
- Protect provenance/attestations with signatures and retain copies per retention policy.
- Set retention periods for artifacts, SBOMs, provenance, and deployment records aligned with product lifecycle and audit requirements.
- Synchronize clocks across CI, registries, signing services, and deployment systems.
- Never place secrets into labels, annotations, build arguments, provenance, or logs.
- Restrict read access to sensitive metadata and internal data linked to pull requests.

When deleting artifacts, record who requested the deletion, the reason, digest, and scope. Never delete evidence needed for investigations or retention obligations without going through an approved process.

## 16. Common Pitfalls That Break the Traceability Chain

- Recording only release tags without storing digests.
- Recording branch names instead of full commit SHAs.
- Failing to distinguish between a workflow run and the specific attempt that produced the artifact.
- Rebuilding from the same commit using different dependencies, runners, or toolchains without recording it.
- Generating provenance without signing it or verifying the builder identity.
- Attestations referencing tags instead of artifact digests.
- Copying artifacts to another registry without carrying over metadata/provenance, or silently changing the digest.
- Deploying via mutable tags so the runtime does not run the exact approved content.
- Leaking secrets or sensitive data in build metadata.
- Failing to save deployment records, making it impossible to determine which digest runs in each environment.
- Allowing the registry to overwrite or delete metadata without auditing.

Mitigate these by defining mandatory fields in policy, validating automatically prior to publish/promote, and rejecting artifacts missing evidence. Exceptions require an owner, expiration, and compensating controls.

## 17. Artifact-to-Source and Environment Linking Checklist

- [ ] Every artifact has an immutable digest computed from actual content.
- [ ] Provenance links the digest to the repository and full commit SHA.
- [ ] Pull requests, reviews, code owners, and required checks are recorded where applicable.
- [ ] Workflow run ID, attempt, job, trigger, and workflow revision are stored.
- [ ] Builder identity is verified; runner image, OS, architecture, and toolchain are recorded.
- [ ] Dependencies/materials and key build inputs have recorded versions/digests.
- [ ] SBOM, provenance, and attestations reference the exact same artifact digest.
- [ ] Attestation signatures are verified against trust policy.
- [ ] Registries store artifacts by digest; tags serve only as lookup labels.
- [ ] Permissions for publishing, signing, editing metadata, promoting, and deploying are separated.
- [ ] Each deployment environment records digest, workflow, identity, approvals, and outcome.
- [ ] The exact same digest is promoted across environments; rebuilds create new digests/provenance.
- [ ] Bidirectional tracing works from commit to artifact/deployment and back.
- [ ] Retention, audit logging, and artifact deletion workflows are governed.
- [ ] No secrets or unnecessary sensitive data appear in metadata/provenance.

## 18. Records to Retain for Every Release

An auditable release package should contain:

1. **Source:** repository, commit SHA, pull request, reviews, tag/release, and working tree state.
2. **Execution:** CI platform, workflow revision, run ID, attempt, trigger, job, and timestamps.
3. **Builder/environment:** workload identity, runner image digest, OS, architecture, toolchain, and non-secret build configuration.
4. **Materials:** lockfiles, resolved dependencies, base images, modules, and input digests.
5. **Artifact:** name, version, registry, digest, and list of released files/packages.
6. **Evidence:** SBOM, provenance, attestation, signatures, test/scan results, and security gates.
7. **Promotion/deployment:** digest, environment, deployment configuration, approver, deployer identity, timestamps, and outcome.
8. **Exceptions/rollbacks:** justification, approver, replacement artifact, before/after digests, and related tickets.

Re-review whenever changing the CI platform, publishing mechanism, registry, builder image, provenance format, or deployment process. Traceability has value only when identifiers are linked via digests and verifiable evidence—from the reviewed commit to the run that built the artifact and the environment currently running it.
