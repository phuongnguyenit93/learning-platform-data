# Defining Immutable Artifacts and Deployable Versions

A production release needs to determine exactly which software will run, which source code it was built from, which checks it passed, and whether it is permitted to be deployed to the target environment. If the same version name can point to different content, or if the pipeline rebuilds the artifact in each environment, the operations team will find it difficult to prove that the tested version is the one actually running.

Within the scope of **DevOps Reliability Operations – Operational Readiness**, the team needs to establish immutable artifact identity and policies for determining which versions are allowed to be deployed. An artifact must have a stable identifier, content protected against silent replacement, verifiable origin, and a clear promotion history. Deployments must reference the exact approved artifact while controlling environment configuration, dependencies, release permissions, and rollback conditions.

## What Is an Artifact and Why Does Exact Identification Matter?

An artifact is the distributable output of a build or packaging process. Depending on the architecture, it can be:

- A container image or a multi-architecture image index/manifest.
- A JAR, WAR, ZIP, binary, package, or installer.
- Static assets, a frontend bundle, or a web resource bundle.
- A Helm chart, deployment package, or packaged configuration bundle.
- A function package, serverless deployment bundle, or machine learning model package.
- A versioned database migration package or schema bundle.

An artifact is what gets deployed or referenced during deployment. Source code, Git tags, branches, and build numbers are related metadata, but they do not necessarily identify the final artifact content.

For example, two container images sharing the tag `orders-api:2.4.1` can contain different content if the tag is overwritten. Conversely, the same image can carry multiple tags such as `2.4.1`, `release-candidate`, or `production`, even though their content is identical at the time of tagging. Therefore, tags are useful for humans and release workflows, while a digest is the appropriate content identifier for exact deployment.

## Distinguishing Version Names, Tags, and Digests

### Version

A version is a version label managed by the product or engineering team. It typically represents the level of change and compatibility. For example, `2.4.1` under Semantic Versioning can denote major, minor, and patch. Versions help users and operations teams communicate about a release.

A version does not by itself prove the artifact content. If a registry allows republishing the same version, `2.4.1` can point to different content over time. Release policies must prevent that situation or detect and reject it.

### Tag

A tag is a reference name that can be attached to an artifact in a registry. A tag can be immutable if the registry enforces an immutable tag policy, but in many systems tags can still be moved or overwritten.

For example:

~~~text
registry.example.com/platform/orders-api:2.4.1
registry.example.com/platform/orders-api:stable
registry.example.com/platform/orders-api:production
~~~

The `stable` or `production` tag can be changed to point to a different version. This is convenient for lookup or promotion, but it is not sufficient as proof of an exact deployment. For production, deployment manifests should store the specific digest and may keep the tag as additional metadata.

### Digest

A digest is a hash value calculated from the artifact or manifest content according to the format and registry rules. For an OCI container image, the reference typically has the form:

~~~text
registry.example.com/platform/orders-api@sha256:<digest>
~~~

A digest identifies the exact content being referenced. If the content changes, the corresponding digest changes as well. For multi-architecture images, distinguish the image index/manifest list digest from the platform-specific manifest digest; deploying by index allows the runtime to select the manifest matching the machine architecture.

A digest does not prove that an artifact is secure, from the right source, or approved. It only identifies the content. To decide whether an artifact can be deployed, the digest must be combined with provenance, signatures, test results, SBOM, and release policies.

| Attribute | Version | Tag | Digest |
|---|---|---|---|
| Purpose | Express product version | Human-friendly reference name | Content identifier |
| Mutability under registry policy | Should not be reused, but depends on convention | Can change if the registry allows it | Changes whenever the referenced content changes |
| Human readability | High | High | Lower |
| Suitable as an exact deployment identifier | Insufficient on its own | Insufficient if movable | Suitable |
| Requires additional origin/approval evidence | Yes | Yes | Yes |

## Building a Complete Artifact Identity

A production artifact should have enough information to trace back from runtime to its creation process. An identity record typically includes:

- Artifact name and package type.
- Release version and build identifier.
- Artifact digest or checksum.
- Source code repository and commit SHA.
- Source branch or Git tag at build time.
- Build pipeline, workflow, or build run ID.
- Builder identity and build tool version.
- Dependency lockfile, base image, and critical toolchain.
- Build timestamp and build environment.
- Associated SBOM, provenance, and signatures/attestations.
- Test results, security scans, and policy gates.
- Release ID, ticket/change record, and approver.

This information forms a traceability chain:

~~~text
Source repository + commit
          |
          v
Trusted build pipeline
          |
          v
Artifact + digest
          |
          +----> SBOM
          +----> Build provenance
          +----> Signature / attestation
          +----> Test and scan results
          |
          v
Release record and approval
          |
          v
Deployment references the exact digest
          |
          v
Runtime reports the deployed identity
~~~

During an incident, the operations team can retrieve the digest from the running workload, look up the corresponding release record, and inspect the source commit, dependencies, test results, and approver. Without this chain, determining the exact software running can take significant time and easily lead to wrong rollback decisions.

## Applying the Build Once, Promote Many Principle

A reliable release process typically builds an artifact once from a defined commit, then promotes that exact same artifact through testing and production environments. Different environments are configured via external parameters or secrets outside the artifact by design.

~~~text
Commit A
   |
   v
Build once
   |
   v
Artifact digest D
   |
   +----> Test environment
   |          |
   |          v
   |       Verify D
   |
   +----> Staging
   |          |
   |          v
   |       Approve D
   |
   +----> Production
              |
              v
           Verify D
~~~

If the pipeline rebuilds for staging and production, even from the same commit, the artifact may differ due to:

- Dependencies downloaded from sources that change over time.
- Unpinned base images or package versions.
- Changing build timestamps, generated files, or archive ordering.
- Different compilers, plugins, or toolchains.
- Build scripts reading environment variables or external data.
- Secrets or environment configurations embedded in the package.

Rebuilding does not guarantee producing identical content. Build once, promote many helps ensure the tested artifact is the deployed artifact, reduces drift, and supports auditing.

### Separating Environment Configuration from the Artifact

Values such as database endpoints, feature flags, replica counts, dependency URLs, resource limits, and secrets typically differ across dev, staging, and production. If these values do not need to be packaged with the software, supply them via configuration management, a secret manager, deployment manifests, or the runtime platform.

Do not embed production secrets in a container image or package. If secrets are packaged in, the same artifact can expose credentials in test environments or require separate builds for production, breaking consistent promotion.

Some components, such as frontend static bundles, may require runtime configuration or bootstrap config. Choose an appropriate mechanism so that artifact immutability can still be proven and the configuration applied at deployment time is known.

## Protecting Immutability in the Artifact Registry

The artifact registry is where packages are stored and distributed. The registry must be configured to prevent overwriting released versions, control deletion, and retain artifacts for the full duration needed for operations or rollback.

Common controls include:

- Enable immutable tags or rules forbidding overwriting released versions.
- Separate publish, promote, deploy, and delete permissions.
- Allow only trusted build pipelines to publish to release repositories.
- Prevent users or regular pipelines from deleting artifacts referenced by production.
- Apply retention policies aligned with support, rollback, and audit timeframes.
- Protect release repositories with versioning, object lock, or retention policies when supported by the platform.
- Record audit logs for push, pull, tag, delete, retention changes, and policy changes.
- Separate experimental repositories from release repositories when restricting allowed artifact sources.

An immutable tag policy helps prevent version tags from being overwritten, but its scope must be understood. A policy might not protect mutable tags like `latest`, might not prevent deleting an entire manifest, or might not apply to every repository. Verify registry behavior and test it by attempting to push the same tag again in an experimental repository.

Do not treat retention as immutability. Lifecycle policies can delete old artifacts when their retention period expires. Before enabling cleanup, identify which artifacts are currently used by production or DR environments, which artifacts are valid rollback targets, and who is responsible for ensuring retrievability.

## Verifying Artifact Origin with Provenance and Signatures

### Provenance

Provenance describes how and from where an artifact was created. A trustworthy provenance record typically states:

- Source repository and commit.
- Builder or pipeline identity.
- Build parameters and build process.
- Input dependencies or materials.
- Output artifact digest.
- Build timestamp and environment details.

Provenance helps check whether an artifact was created from an authorized repository, commit, and builder. Standard attestation formats such as in-toto Statement and SLSA provenance can be used depending on the ecosystem.

Provenance is only valuable when its source is trusted and the record is bound to the exact digest. A self-created JSON file uploaded alongside an image by anyone is not automatically trustworthy evidence.

### Artifact Signatures

A digital signature binds the signer's identity to the digest. Upon verification, the system can verify that the artifact has not been altered after signing and that the signature comes from a trusted identity per policy.

For OCI images, some systems use Sigstore Cosign. Illustrative example:

~~~bash
# Sign the pushed image with an appropriately managed key
cosign sign --key cosign.key \
  registry.example.com/platform/orders-api@sha256:<digest>

# Verify the signature using the trusted public key
cosign verify --key cosign.pub \
  registry.example.com/platform/orders-api@sha256:<digest>
~~~

In environments using keyless signing, identity can be verified via certificates and trust roots according to system configuration. Do not store private signing keys in repositories or images. Key rotation, signing permissions, revocation, and auditing must be managed.

A signature does not mean the artifact is secure or approved for production. It proves association with a signer under a trust policy. Deployment policies must check signer, provenance, digest, scans, and approvals together.

### SBOM

A Software Bill of Materials (SBOM) lists the software components inside an artifact, such as packages, libraries, versions, and dependency relationships. An SBOM supports:

- Determining whether an artifact contains a library affected by a newly disclosed vulnerability.
- Tracking direct and transitive dependencies.
- Supporting license reviews and component inventories.
- Comparing components between releases.
- Assessing impact when an artifact needs to be recalled or replaced.

An SBOM must be linked to the exact artifact digest and generated from a trusted build or analysis process. An old SBOM for a version cannot automatically represent an image that has been rebuilt or had dependencies changed.

## Defining Versions Permitted for Deployment

Not every artifact existing in a registry is allowed to be deployed to production. The organization must define policies specifying eligible artifacts and the environment scope permitted to receive them.

A release may need to satisfy the following conditions:

- The artifact resides in an authorized release repository.
- The version and digest appear in an approved release manifest or deployment catalog.
- The digest matches the artifact that passed tests and security gates.
- The signature is valid and the signer belongs to the trusted list.
- Provenance indicates an authorized source commit and builder.
- An SBOM has been generated and evaluated against policy.
- There are no release-blocking vulnerabilities or policy violations.
- Integration, performance, compatibility, and migration checks pass.
- The release has been approved by the appropriate owner or approver.
- The artifact has not been revoked or marked forbidden for deployment.

### Digest-Based Allowlists

An allowlist is a list of artifacts or digests permitted for deployment to a specific environment or scope. Compared to a tag-based allowlist, a digest-based allowlist identifies the exact content.

Conceptual policy example:

~~~yaml
service: orders-api
environment: production
approved_artifacts:
  - version: "2.4.1"
    image: "registry.example.com/platform/orders-api"
    digest: "sha256:abc123...redacted-example"
    source_commit: "8f31c2d..."
    release_id: "REL-2026-041"
    approved_by: "service-owner"
    approved_at: "2026-12-01T09:30:00Z"
    status: approved
~~~

The values in the example are illustrative only. In real systems, the digest must be the full value returned by the registry; do not use truncated strings or assumed digests. Allowlists can be stored in a release catalog, GitOps repository, or policy service. Permissions to update the list must be controlled and audited.

### Promotion Across Environments

Promotion is the process of allowing a tested artifact to advance to a higher-risk environment. A workflow may require:

1. The build pipeline publishes the artifact and digest to the release registry.
2. CI verifies tests, scans, SBOM, and provenance.
3. The artifact is deployed to integration or staging by digest.
4. Test results and deployment identity are recorded.
5. The service owner and approvers review the evidence.
6. The release catalog records the digest approved for promotion.
7. Production deployment references the exact approved digest.
8. Runtime confirms that the actual running digest matches the release record.

Promotion must not create a new artifact. If the software needs to be fixed, a new artifact with a new digest must be created, required checks must be re-run, and a new release or revision must be recorded per policy.

## Managing Versions and Compatibility

Versioning helps users understand the scope of changes, but conventions must suit the artifact type.

### Semantic Versioning

For libraries or APIs with compatibility rules, Semantic Versioning typically uses the format:

~~~text
MAJOR.MINOR.PATCH
~~~

- MAJOR increments when incompatible changes are made to the version contract.
- MINOR increments when backward-compatible functionality is added.
- PATCH increments when backward-compatible bug fixes are made.

Pre-release identifiers like `2.5.0-rc.1` can be used for release candidates; build metadata like `2.5.0+build.1042` can add build details. Follow the version comparison rules of the tools and ecosystem in use.

Not every artifact fits SemVer. Containers for an independently deployed application can use calendar-based release versions or build IDs, provided the identifier is unambiguous and policies determine ordering, origin, and compatibility.

### Cross-Component Compatibility

An artifact with a valid signature can still be incompatible with the environment:

- A binary requires a different OS version or CPU architecture.
- A container image requires a runtime or kernel feature not yet available.
- An API changes its contract, breaking old consumers.
- A database migration is incompatible with the currently running application version.
- A Helm chart requires a Kubernetes API or CRD not yet installed.
- A frontend bundle calls an endpoint not yet provided by the backend.
- A plugin or extension is incompatible with the host version.

Release policies must include a compatibility matrix or corresponding verification conditions. In particular, database migrations need to consider the expand-and-contract strategy, the ability to run multiple application versions concurrently, and rollback capability once the schema has changed.

### Distinguishing Application Version from Configuration Version

An artifact can keep the same digest while environment configuration changes. To reproduce a deployment, both must be recorded:

- Artifact digest and release version.
- Config revision or configuration repository commit.
- Secret reference/version, without recording secret values.
- Feature flag snapshot or version, if applicable.
- Deployment manifest, chart version, and parameter set.
- Runtime/platform versions affecting behavior.

This way, during a rollback, operations knows which artifact and which configuration to revert to. Rolling back an artifact while keeping an incompatible configuration can still leave the service failing.

## Rejecting Ineligible Artifacts

Deployment policies need explicit rejection behavior, not just warning logs. Common cases that must be blocked include:

- Digest not present in the approved release catalog.
- Tag pointing to a digest different from the tested digest.
- Missing signature, wrong signer, or failed verification.
- Provenance missing the source commit or showing an untrusted builder.
- Missing SBOM or mandatory policy violation.
- Artifact revoked due to a critical vulnerability or supply-chain finding.
- Release lacking required approvals.
- Version incompatible with the current runtime or schema.
- Artifact past its allowed deployment window or marked deprecated.

Rejection messages must specify which policy failed, the relevant digest, the decision source, and remediation steps. Do not automatically substitute a rejected artifact with the `latest` tag or nearest version; any replacement must be approved as a separate release.

## Example: Releasing a Container Image Through Staging to Production

Suppose the team is releasing `orders-api` version `2.4.1`. The pipeline checks out commit `8f31c2d...`, builds the image, runs unit/integration tests, and produces image digest `sha256:...`.

Workflow:

1. The pipeline builds the image once and pushes it to the release registry.
2. The registry enforces an immutable policy on version tag `2.4.1`.
3. The pipeline generates an SBOM and provenance bound to the digest.
4. The image is signed using the trusted builder identity.
5. CI verifies the signature, source commit, test report, and vulnerability policy.
6. Staging deploys referencing `image@sha256:digest`, not just the tag.
7. Smoke tests, performance checks, and migration compatibility pass.
8. The release record captures the digest, config revision, test evidence, and approval.
9. Production promotion uses the exact same digest.
10. Runtime inventory verifies that actual pod digests match the release record.

If production needs a configuration fix, the team updates the config revision through a separate process and records the change. If code needs to be fixed, the pipeline creates a new artifact, for example version `2.4.2`, with a new digest; the new artifact must pass the gates before deployment.

## Release Manifest Template

A release manifest can consolidate the information required to reproduce and verify a deployment:

~~~yaml
release:
  id: REL-2026-041
  service: orders-api
  version: 2.4.1
  source:
    repository: platform/orders-api
    commit: 8f31c2d...
  artifact:
    type: oci-image
    reference: registry.example.com/platform/orders-api
    digest: sha256:<full-digest>
    immutable: true
  supply_chain:
    provenance: evidence/provenance.json
    sbom: evidence/sbom.spdx.json
    signature: verified
    signer_identity: trusted-build-workflow
  verification:
    unit_tests: passed
    integration_tests: passed
    vulnerability_policy: passed
    compatibility: passed
  deployment:
    config_revision: 21ab4e...
    chart_version: 1.8.0
    environments:
      - staging
      - production
  approval:
    status: approved
    approver_role: service-owner
    approved_at: 2026-12-01T09:30:00Z
~~~

An actual manifest should use a validated schema, store artifact evidence in an access-controlled location, and avoid recording secrets. The `immutable: true` field is only metadata; immutability must be enforced by registry policies, access permissions, and digest verification, not by a YAML field.

## Verifying Running Artifacts

After deployment, compare the identity in the release record against runtime. With Kubernetes, pod image references can be inspected as follows:

~~~bash
# Inspect images declared in pods
kubectl get pods -n production \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .spec.containers[*]}{.image}{" "}{end}{"\n"}{end}'

# Inspect image ID reported by runtime
kubectl describe pod <pod-name> -n production
~~~

`spec.containers[].image` indicates the image reference in the workload spec; `imageID` in status typically provides the image identifier pulled by the runtime. Exact display depends on the container runtime and image index. Standardize how digests are matched at the index level versus platform-specific manifests so two different digest types are not compared against each other.

For VMs or package deployments, runtime inventory can collect package versions, file checksums, build IDs, or release metadata from configuration management agents. Collect from verifiable runtime sources and reconcile against deployment records rather than relying solely on pipeline success notifications.

## Managing Artifacts Permitted for Rollback

Rollback capability depends on the old artifact remaining retrievable, being compatible with current data and configuration, and being deployable safely.

A release catalog should specify:

- The current production version and digest.
- Previous versions verified as rollback-eligible.
- Corresponding artifacts and config revisions.
- Artifact retention periods and expiration conditions.
- Migrations or data changes affecting rollback.
- Revocation status or known vulnerabilities for each release.
- Who is authorized to approve rollbacks and the trigger conditions.

Do not assume an old version is always safe. An artifact might contain newly discovered vulnerabilities, expired certificates or APIs, or be incompatible with migrated schemas. Rollback must evaluate data and dependencies, not merely change a container tag.

For databases, prefer backward-compatible migrations during rollout. If a schema has dropped columns or altered semantics needed by the old version, rolling back the application may fail. In that case, a roll-forward fix, data restore, or a separate recovery procedure may be required.

## Common Mistakes

- **Using mutable tags in production:** tags can point to different content after approval.
- **Rebuilding in every environment:** staging and production no longer run the exact same artifact.
- **Treating version as proof of content:** the same version can be republished if the registry does not block it.
- **Checking digest alone:** a digest does not prove origin, signature, or artifact quality.
- **Signing without verifying:** signatures exist, but deployment policy fails to check signer or trust root.
- **SBOM not bound to digest:** impossible to know which exact artifact the SBOM describes.
- **Provenance generated by an untrusted source:** origin metadata can be forged.
- **Uncontrolled delete permissions:** deployed artifacts get deleted, making rollback impossible.
- **Embedding secrets in images:** increases credential exposure risk and forces per-environment builds.
- **Storing only the artifact without config revision:** impossible to reproduce the complete deployment.
- **Rolling back to a revoked version:** restoring an artifact that no longer meets security policy.
- **Not verifying the runtime digest:** the pipeline reports success while the workload may be running a different image.

## Evidence Required in an Operational Readiness Review

Reviewers should verify that:

- Conventions for version, build ID, tag, and digest are defined.
- Production artifacts are referenced by immutable digest.
- Build once, promote many is practiced; no rebuilding occurs during promotion.
- The registry has appropriate immutable policies, retention, auditing, and publish/delete permissions.
- Provenance indicates trusted source commits and builders.
- Signatures are verified against trust policies; keys or keyless identities are managed.
- SBOMs are bound to the exact digest and have dependency evaluation results.
- A release catalog or allowlist records artifacts permitted for deployment per environment.
- Test, security, compatibility, and approval evidence link to the same digest.
- Config revisions, chart/manifest versions, and secret references are recorded separately.
- Runtime inventory can verify the actual running digest.
- Rollback artifacts remain retrievable and have been evaluated for data/schema compatibility.
- A process exists to revoke artifacts and block deployments when new risks are discovered.

If it cannot be proven that the production artifact is the tested artifact, or if a tag can be replaced undetected, the release chain is insufficiently controlled. The ORR must document gaps, impacts, and conditions that must be met before allowing deployment.

## Maintaining Controls After Deployment

The service owner is responsible for which versions are permitted to run and for rollback capability. Build/release engineering maintains pipelines, provenance, signing, and the registry. Security manages trust policies, SBOMs, vulnerability response, and artifact revocation. The platform team enforces policies at the admission/deployment layer and maintains runtime inventory. SRE/operations verifies release identity, monitors changes, and executes runbooks when rollback is needed.

Review policies when changing registries, build systems, base images, signing identities, package formats, runtimes, or approval processes. When a new vulnerability is discovered, query SBOMs and provenance to identify affected artifacts, then mark those releases as no longer deployable and select a verified replacement. When changing versions or schemas, re-evaluate compatibility and the list of rollback-eligible artifacts.

Defining immutable artifacts and deployable versions ensures the team knows exactly what software is running, who built it, which evidence was verified, and who approved it. When digests, provenance, signatures, SBOMs, release catalogs, and runtime inventory are linked, releases and rollbacks can be controlled, audited, and operated more safely.
