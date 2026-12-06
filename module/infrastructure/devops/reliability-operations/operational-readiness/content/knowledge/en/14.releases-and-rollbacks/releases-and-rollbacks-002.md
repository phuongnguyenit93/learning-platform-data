# Linking Source Code, Check Results, and Release Artifacts

When a version fails in production, the team needs to answer quickly: which source code produced that version, which changes were included, which checks ran, which build run the results belong to, which artifact was deployed, and which known-good version can be rolled back to. If this information is scattered across pull requests, CI logs, registries, tickets, and deployment histories without linked identifiers, investigation and rollback can easily target the wrong version or rely on an artifact that can no longer be verified.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, release traceability is a critical operational condition. The team must link source code, reviews, check results, builds, artifacts, environment configurations, and deployment events using stable identifiers. An Operational Readiness Review (ORR) needs to verify this chain of links through release records and auditable evidence. The goal is to ensure every running version can be explained, verified, redeployed, and rolled back in a controlled manner.

## 1. What Is Release Traceability?

Release traceability is the ability to trace the relationship between source changes and the actual running version. A complete traceability chain typically consists of:

1. A requirement, issue, or business change.
2. Approved source code commit and branch.
3. Pull request/merge request and review.
4. Pipeline run that built and ran checks.
5. Test results, scans, and quality reports.
6. Produced artifact with its digest or immutable identifier.
7. SBOM, provenance, and signatures if required by the workflow.
8. Release manifest linking the artifact with configuration.
9. Promotion and deployment to each environment.
10. Runtime observation, release decisions, and rollback capability.

Traceability is not merely a list of links. Each link must point to the exact object, version, and execution run. A test report from commit A does not prove an artifact built from commit B passed the same test suite. Similarly, an image tag named release is insufficient to prove image content has not changed if the tag can be overwritten.

Questions that must be answerable:

- Which commit produced the currently running artifact?
- Under which workflow was that commit reviewed and approved?
- Which pipeline run built the artifact, and with which toolchain and dependency versions?
- Which tests ran against the source or artifact, which were skipped, and why?
- Which security, license, policy, and vulnerability scans are attached to the artifact?
- Does the artifact digest in the registry match the digest in the deployment record?
- Does the artifact have an SBOM, provenance, or signature as required by policy?
- Which release manifest and configuration is the running environment using?
- Can the previous known-good artifact be located?
- Which data or configuration changes affect rollback capability?

If an important question cannot be answered with verifiable records, that is a readiness gap that must be documented.

## 2. Distinguishing Source, Build, Artifact, Release, and Deployment

These concepts are related but not synonymous. Distinguishing them clearly helps prevent using the wrong evidence.

| Concept | Meaning | Identifiers to Record |
|---|---|---|
| Source revision | State of source code at a commit | Repository, commit SHA, tag, and submodule revision |
| Review/change | Decision to merge changes into a release branch | PR/MR ID, reviewer, approval, and merge commit |
| Build run | A single execution of the build process | CI system, pipeline ID, run ID, attempt, and timestamp |
| Test result | Check outcome within a specific scope | Test suite, run ID, source/artifact digest, and report reference |
| Artifact | Produced executable package | Registry/repository, version/tag, and content digest |
| Release | Approved set of artifacts, config, and metadata | Release ID, manifest revision, and component list |
| Deployment | A single delivery of a release into an environment | Environment, deployment ID, release ID, actor, and timestamp |
| Runtime instance | Actual serving instance | Image digest/package version, config revision, and instance/cluster |

A release may consist of multiple artifacts: frontend, API, worker, sidecar, or migration job. A deployment may deliver the same release across multiple regions or tenants with different configurations. Therefore, traceability is needed at both the release level and the individual artifact and deployment levels.

~~~mermaid
flowchart LR
    A[Issue / Change] --> B[Commit SHA]
    B --> C[PR review and approval]
    C --> D[CI build run]
    D --> E[Test and scan results]
    D --> F[Artifact digest]
    E --> G[Release evidence]
    F --> G
    G --> H[Release manifest]
    H --> I[Staging deployment]
    I --> J[Production deployment]
    J --> K[Runtime version and rollback target]
~~~

In real systems, tests may run before or after artifact creation, but evidence must indicate the exact revision or digest that was tested.

## 3. Identifying Source Code and Approved Changes

A Commit SHA is the content identifier of a revision in a version control system. Release records should store the full SHA rather than only branch names like main, release, or stable because branches move over time.

Source details to record:

- Repository URL or repository ID.
- Full Commit SHA of each component.
- Release tag and relationship between the tag and the commit.
- Source branch and target merge branch.
- PR/MR ID along with review status.
- Reviewer/approver identities per the management system.
- Submodule revisions or dependency sources if built together.
- Related configuration or migration changes.

Do not use a branch name as the sole evidence. A branch can receive new commits after a pipeline runs; if only the branch name is recorded, investigators may not know the exact source that was built.

Review evidence helps prove changes went through a controlled process. Record the merged PR/MR, reviewed commits, actual post-merge commit, reviewers, approvals, timestamps, required checks, and any branch protection bypass exceptions. If a PR is squashed or rebased, the final commit SHA may differ from the original commits. The release manifest must point to the actual built revision; the PR/MR provides review context.

In a monorepo, a single commit can produce multiple artifacts. In multi-repo setups, a single release can combine multiple revisions. The manifest must record the individual source revision for each component and the set of components belonging to the same release. Do not record only the main application commit if the build also pulls code from submodules, generated sources, or secondary repositories without fixed versions.

## 4. Linking Check Results to the Exact Source and Artifact

A test result is only valuable when it is known exactly what object was tested, in what environment, with what configuration, and in which run. A "green pipeline" line is insufficient without knowing which stages ran, which tests were skipped, or which build the report belongs to.

| Check Layer | Examples | Traceability Questions |
|---|---|---|
| Source validation | Format, lint, type check, static analysis | Which commit did it run on? |
| Unit test | Function and module checks | Which revision do the suite, coverage, and report belong to? |
| Integration test | Database, broker, external contracts | Which dependencies/versions and environment were used? |
| Contract test | API/schema compatibility | Which provider/consumer versions were verified? |
| End-to-end test | User journeys | Which artifact and configuration were executed? |
| Performance test | Load, stress, soak, capacity | Which build digest, workload profile, and environment? |
| Security test | SAST, SCA, secret scan, container scan, DAST | Which findings were remediated or accepted? |
| Policy/compliance | License, deployment policy, configuration policy | Which policy version and exceptions were applied? |
| Smoke/readiness test | Post-deployment checks | Which deployment ID and actual environment were checked? |

Some checks run on source before building, some run on binaries or images after building, and some run on the deployed release. Records must reflect the exact scope:

- Unit tests on a source revision do not by themselves prove a registry image was not altered after build.
- Image scans must be bound to the scanned image digest.
- Integration tests must record dependencies and configurations that affect outcomes.
- Smoke tests must record the deployment ID or running release digest.
- Performance results must record build digest, instance size, workload, and environment.

Whenever possible, test the produced immutable artifact and then promote that exact artifact. If rebuilding for each environment is unavoidable, explain the differences, prove identical source/toolchain, and record separate digests; do not assume two builds produce identical content.

Release evidence must reflect pass, fail, skipped, cancelled, or inconclusive statuses; total tests; timestamps; suite/tool versions; report references; flaky tests and retries; coverage/performance thresholds; open findings and handling decisions. Do not mask failed results by keeping only the last retry. If a suite was skipped, explicitly state the scope, reason, owner, and accepted risk.

Do not store a generic field like tests_passed=true without a list of suites and reports. A release may pass unit tests without having run integration tests, or pass source scans without an image scan. Records must show which evidence is present and which is missing.

## 5. Build Provenance and Reproducibility

Build provenance describes how an artifact was created: source revision, builder, pipeline, toolchain, dependencies, parameters, and timestamp. It helps recipients evaluate whether the artifact came from a trusted process.

Provenance components:

- Source repository and commit SHA.
- Build system/builder identity.
- Pipeline definition revision and run ID.
- Start/end timestamps.
- Toolchain, compiler, runtime, and provider versions.
- Dependency lockfile or dependency digests.
- Non-sensitive build parameters.
- Base image and image digest.
- Output artifact digest.
- Identity of the service account or workload executing the build.
- Signed attestation if required by policy.

Do not put secrets or credentials into provenance. Record secret reference names, versions, or identity providers when traceability is needed, never values.

A reproducible build is the ability to produce identical artifact content from the same source and defined build environment, within tool capabilities. Build once, promote many is the practice of creating an artifact once and advancing that exact artifact through staging, pre-production, and production.

Building once reduces the risk of staging and production running two different binaries despite having the same version label. Environment configurations, secrets, and runtime policies may still differ; they must be managed separately and linked in the deployment record.

If an artifact is non-reproducible due to timestamps, nondeterministic compilers, or unlocked dependencies, provenance must still record the exact output digest. Do not claim two artifacts are identical solely based on shared commit and version strings.

Lock dependencies via lockfiles or digests wherever possible. Record builder, compiler, base image, package repository snapshot, and build script revision versions. If dependencies are fetched from external registries whose contents can change, verify checksums or signatures per policy. Build pipelines require least privilege, managed runners, and actor traceability.

## 6. Artifact Identity and Immutability

An artifact is the deployed content, such as a container image, package, binary, chart, static bundle, or database migration bundle. Tag names are useful for humans but do not always uniquely identify content.

- Tags like 1.8.4, release-2026.12, or stable can be overwritten if the registry permits it.
- Digests like SHA-256 are computed from artifact content and identify specific content.
- Deployment records should store both human-readable tags and actual digests.
- Promotion must verify that the digest in the target registry matches the approved digest.

For example, order-api:2.4.1 is a release label. The SHA-256 digest is the deployed content identifier. If the tag is overwritten after staging tests, production may pull different content than what was tested if relying solely on the tag.

Protect artifacts using these controls:

- Enable immutable tags or overwrite-prevention policies if supported by the registry.
- Restrict push, delete, and retag permissions.
- Separate build, promote, and deploy permissions.
- Protect the registry with authentication and auditing.
- Retain artifacts long enough to support rollbacks and investigations.
- Verify digests when copying or replicating across registries.
- Do not rebuild an artifact under the same version label after release.

If a bug fix is needed, release a new version or new release candidate following the process. Do not silently alter the content of an approved artifact.

A release may include frontend, API, worker, chart, and migration components. The manifest must list each artifact with repository, version, digest, and compatibility relationships. If a worker is updated independently, it must be clear which API releases are compatible with that worker and whether rolling back one component creates a version mismatch.

## 7. SBOM, Vulnerability, and License Evidence

A Software Bill of Materials (SBOM) describes the software components inside an artifact, such as direct/indirect libraries, versions, package identifiers, and dependency relationships. SBOMs support impact analysis when a new dependency vulnerability is disclosed.

The SBOM must be bound to the specific digest or release artifact. An SBOM generated from source before building may not fully reflect the final content if packaging adds dependencies, generated binaries, or base images. For containers, both base image packages and application layers must be considered.

Information to store: SBOM format/version, artifact digest, SBOM generation tool/version, timestamp, source revision, build run, validation result, storage location, and access permissions.

Vulnerability scan results must record scanner version, database/signature version, timestamp, scan scope, and findings. A temporarily accepted finding requires a finding ID, severity, affected artifact digest, acceptance rationale, exploitability assessment, mitigations, owner, approver, and expiration date.

Do not mark a scan as passed if findings were actually ignored or suppressed without documentation. Severity thresholds and exception policies are defined by the organization; release evidence must reflect actual decisions. For licenses, store license scan reports and exception lists per artifact.

## 8. Artifact Signing and Provenance Verification

Digital signatures verify that an artifact or attestation originates from a trusted signing identity and that content has not been altered since signing. A signature does not by itself prove source is secure or tests are complete; it only verifies the established trust relationship between the signer and the signed content.

Signing and verification workflow:

1. Build the artifact in a managed pipeline.
2. Compute the digest for each artifact.
3. Generate provenance/attestation linking the digest to source and build run.
4. Sign the artifact or attestation using a managed identity/key.
5. Store the signature, certificate/identity metadata, and timestamp.
6. When promoting/deploying, verify digest, signature, signer identity, and policy.
7. Reject artifacts that fail verification or violate policy, unless an approved exception exists.

Release signing keys carry high privilege because they enable artifacts to pass verification policies. Store keys in KMS/HSM or a managed signing service where appropriate; restrict identities permitted to sign; separate build and signing permissions if needed; audit every signing and rotation event; define procedures for compromised keys or expired certificates; and retain signer identity history to verify older releases.

Do not share private signing keys in repositories, plaintext CI variables, or personal machines. With keyless signing, verify OIDC identity, issuer, repository/workflow claims, and trust policies.

## 9. Release Manifest: The Central Linking Record

A release manifest is a structured record describing the contents of a release and associated evidence. It enables operators to start from a release ID and trace the entire chain without manually piecing together information from multiple systems.

| Category | Suggested Fields |
|---|---|
| Release identity | Release ID, version, created_at, owner |
| Source | Repository, commit SHA, tag, PR/MR, and issue |
| Build | CI provider, pipeline ID, run ID, builder identity |
| Tests | Suite, result, report URI, test environment, and skips/exceptions |
| Security | Scan report, SBOM, vulnerability exceptions, and policy version |
| Artifact | Type, repository, tag, digest, signature, and provenance |
| Configuration | Config revision, chart/manifest revision, parameter set reference |
| Deployment | Environment, deployment ID, actor, timestamp, and rollout strategy |
| Approval | Reviewer, release approver, change record, and decision |
| Rollback | Previous known-good release, artifact digest, and compatibility notes |

Manifests should be generated automatically by pipelines and deployment systems whenever possible. Avoid manually entering digests or commits, which is error-prone. If fields are added manually, record the actor and source.

Example release manifest:

~~~yaml
release:
  id: "order-api-2.4.1"
  service: "order-api"
  created_at: "2026-12-01T10:00:00Z"
  owner: "Order Platform"
source:
  repository: "scm.example.internal/orders/order-api"
  commit: "0123456789abcdef0123456789abcdef01234567"
  tag: "v2.4.1"
  pull_request: "PR-1842"
build:
  pipeline: "release-build"
  run_id: "run-78421"
  builder_identity: "ci-release-builder"
  toolchain: "build-image-2026.11"
tests:
  - suite: "unit"
    result: "passed"
    report: "evidence/unit-run-78421"
  - suite: "integration"
    result: "passed"
    report: "evidence/integration-run-78421"
security:
  sbom: "evidence/sbom-order-api-2.4.1"
  image_scan: "evidence/image-scan-order-api-2.4.1"
  exceptions: []
artifact:
  type: "container-image"
  repository: "registry.example.internal/orders/order-api"
  tag: "2.4.1"
  digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  signature: "evidence/signature-order-api-2.4.1"
  provenance: "evidence/provenance-order-api-2.4.1"
deployment:
  - environment: "staging"
    deployment_id: "deploy-stg-551"
    artifact_digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    config_revision: "config-91ab"
    result: "verified"
rollback:
  previous_release: "order-api-2.4.0"
  previous_digest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  compatibility_review: "evidence/rollback-compatibility-2.4.1"
~~~

The values in this example are illustrative data, not real repositories or digests. Real manifests must reference evidence storage systems with appropriate access controls; do not embed secrets or sensitive data.

## 10. Promotion Across Environments

Promotion advances the same release from one environment to another after required gates pass. The goal is to ensure production receives the exact artifact that was tested and approved.

Build once, promote many workflow:

1. Select a reviewed source revision.
2. Build the artifact in a managed pipeline.
3. Run tests and scans per policy.
4. Generate digest, SBOM, provenance, and signature.
5. Create the release manifest.
6. Deploy the artifact by digest to staging.
7. Run appropriate smoke, integration, or acceptance tests.
8. Approve promotion and deploy that exact digest to production.
9. Verify runtime is running the approved digest.

Do not rebuild the image just to change the tag name when promoting. If environment-specific configuration is needed, manage config revisions separately and record them in the deployment record. The artifact can remain identical while endpoints, replica counts, secret references, or feature flags differ.

Release gates can check required reviews, required test suites, vulnerability thresholds/exceptions, SBOM/provenance/signatures, artifact digest, staging deployment, smoke tests, change windows, approvers, and rollback targets. Gates must rely on identifiable evidence, not merely job names or manual labels. If a report is inaccessible or does not match the digest, treat it as missing evidence.

Deployment manifests should use digests rather than mutable tags when supported by the platform. After deployment, query runtime or platform inventory to verify the actual image digest/package version. For charts or packages, record the version and checksum of the deployed package along with the image digests referenced inside.

## 11. Linking Configuration and Environment Changes to a Release

An artifact is not the entire release. Configuration can significantly alter application behavior without building a new binary.

Configuration details to link:

- Config repository revision or config bundle digest.
- Helm chart/Kubernetes manifest revision.
- Feature flag snapshot or flag configuration version.
- Secret reference and version metadata, without storing secret values.
- Database schema version and migration ID.
- Runtime parameter set or policy version.
- Infrastructure/platform versions affecting compatibility.

If production uses configuration different from staging, record the differences and rationale. Configuration must be reviewed, access-controlled, and recoverable. A tested artifact may behave differently when production enables an unverified feature flag.

A release may include schema migrations. Link the migration ID, script checksum, execution status, and schema version. If a migration is not backward-compatible, rolling back to an old artifact may fail against the new schema.

Apply expand-and-contract when possible:

- Expand: add new structures compatible with the old version.
- Deploy: deploy application versions capable of reading/writing during the transition phase.
- Migrate: backfill or migrate data according to plan.
- Contract: remove old structures once no version depends on them.

The manifest should record executed migrations, statuses, and the rollback/roll-forward strategy. Do not record only the artifact version while ignoring data changes.

## 12. Rollback Requires Tracing to a Known-Good Version

Safe rollback requires knowing which artifact ran previously, which configuration accompanied it, which migrations were applied, and whether dependencies are compatible. "Redeploying the old tag" is insufficient if the tag can change or the database schema has moved forward.

A known-good release is a version verified to work under appropriate conditions and still deployable. The record should include release ID, artifact digest, source revision, build provenance, test/scan evidence, compatible config revision, schema/migration state, dependency/API compatibility, deployment history, and rollback runbook.

Do not assume the immediately preceding version is known-good. The previous version might have an undiscovered bug, schema incompatibility, or a deleted artifact.

| Current Component | Information Needed for Rollback |
|---|---|
| Application image/package | Known-good digest/version and registry location |
| Helm/chart/config | Compatible revision and environment values to restore |
| Feature flags | Snapshot or reversible change history |
| Database schema | Migration state, backward compatibility, and roll-forward options |
| Message/event schema | Consumer/provider compatibility and handling of queued messages |
| External integration | API version, endpoint, and credential references |
| Infrastructure | IaC revision and plan to avoid destructive data impact |

Rollback does not always mean reversing the database. A migration may not be safely reversible, especially when data has been written under the new schema or transformed destructively. In such cases, options may include rolling forward with a compatible fix, restoring data from backup, or running a compensating migration. The decision must be based on data state and business impact.

The release manifest must indicate the rollback target and compatibility notes. If no rollback plan has been identified, explicitly document the risk and obtain authorized acceptance before release.

## 13. Deployment Records and Runtime Verification

A deployment record connects the release manifest to a specific environment and deployment event. It must show who deployed, when, by what method, and with what result.

A deployment record should store deployment ID, release ID, environment, cluster/namespace/region, actual artifact digest, config revision, secret reference version if permitted, deployment strategy, actor/service account, approval/change request, start/end timestamps, rollout status, smoke tests, and SLIs during the observation window.

After deployment, compare the release manifest against runtime inventory:

- Does the actual image digest match?
- Are any pods/nodes unexpectedly still running the old version?
- Are there any unknown artifacts or unapproved image tags?
- Is the config revision correct?
- Is the migration/schema version compatible?
- Is canary/blue-green routing pointing to the right release?

A successful deployment pipeline only proves that deployment commands completed according to the tool. Only runtime verification confirms what content the environment is actually running.

## 14. Protecting the Release Supply Chain

Release traceability is only trustworthy when systems generating and storing evidence are protected. If unauthorized users can modify pipelines, artifacts, reports, or manifests, the chain of links can be forged.

Required controls:

- Protect branches and require reviews for pipeline definitions.
- Keep runners/build environments managed, patched, and properly scoped.
- Separate build, sign, promote, and deploy identities according to risk level.
- Restrict artifact push/delete/retag operations.
- Sign artifacts or attestations and verify signers.
- Store evidence in systems with access control, auditing, and retention.
- Prevent modifying or overwriting release manifests after approval.
- Protect CI secrets, tokens, and credentials; do not expose them in logs/provenance.
- Monitor policy changes and scanner suppressions.

An artifact with a valid signature can still contain bugs or vulnerabilities. Provenance shows which process created the artifact; test/scan evidence shows which checks were performed. ORR requires both along with runtime validation.

Retention for artifacts and evidence must be long enough to support rollbacks, incident investigations, audits, and archival obligations. If artifacts are retained while SBOMs, signatures, or test reports are purged early, the team may be unable to verify older releases when needed.

## 15. Responding When an Untraceable Artifact or Release Is Discovered

If production is running an artifact without clear source revision, digest, build provenance, or test evidence, treat it as a release risk.

1. Record the environment, service, artifact/tag/digest, and deployment ID.
2. Freeze further changes or promotions until content is identified.
3. Collect registry metadata, runtime image digests, CI runs, and deployment logs.
4. Reconcile the artifact against verifiable source and build outputs.
5. Inspect signatures, provenance, SBOMs, and scans if available.
6. Assess security, data, and runtime behavior risks.
7. Decide whether to keep, replace with a verified artifact, or roll back per process.
8. Supplement manifests/evidence if origin can be proven; do not fabricate retroactive evidence.
9. Remediate the pipeline, registry permissions, or retention gap that allowed it.

Do not attach an approximate commit to an artifact merely because the version tag looks similar. If origin cannot be proven, explicitly record it as undetermined and escalate to the release/security owner.

## 16. Example: Investigating a Faulty Release

After deploying order-api version 2.4.1, checkout error rates rise. The team needs to know whether they can roll back to 2.4.0.

**Source tracing:** The release manifest shows 2.4.1 was built from a specific commit SHA, linked to a reviewed PR and an issue modifying fee calculation logic. The team checks the actual merge commit and confirms the pipeline run used the exact SHA.

**Check tracing:** Unit and integration tests passed on the build run. Performance smoke tests have a report and workload profile. Image scanning detected one medium finding that was accepted with an expiration date. The SBOM is bound to the image digest. The team confirms no mandatory tests were skipped.

**Artifact tracing:** The registry shows image 2.4.1 has a specific digest. Signature and provenance confirm the artifact was built by the release builder. Both the staging deployment record and the production deployment record reference that same digest.

**Rollback assessment:** The 2.4.0 manifest indicates a known-good digest, config revision, and schema version. The team checks that 2.4.1's migration was additive and backward-compatible, so the 2.4.0 image can be redeployed while keeping the current schema. If the migration had deleted or transformed data incompatibly, a roll-forward or separate data plan would be needed.

**Post-rollback evidence:** The deployment record captures the 2.4.0 digest, checkout smoke tests, SLIs, and rollout completion time. Runtime inventory confirms no instances remain running the 2.4.1 digest outside investigation scope.

This example demonstrates how traceability shortens decision time. The team knows exactly what is running, which checks were performed, and whether the rollback target is schema-compatible.

## 17. Evidence Required in an Operational Readiness Review

ORR must verify traceability from source to runtime and from runtime back to a known-good release. Evidence must match the exact revision, digest, environment, and timestamp.

| Topic | Evidence to Inspect | Review Question |
|---|---|---|
| Source identity | Repository, commit SHA, tag, and submodule revision | Can the source that produced the release be identified? |
| Change review | PR/MR, reviewer, approval, merge record | Were changes reviewed according to process? |
| Build provenance | Builder, pipeline/run ID, toolchain, and dependency versions | In which trusted environment was the artifact built? |
| Test evidence | Suite, result, report, skips/retries, and artifact mapping | Are tests bound to the exact source/artifact? |
| Security evidence | SBOM, image scan, SCA/SAST, exceptions, and policy version | Were findings remediated or accepted with expiration? |
| Artifact identity | Registry, tag, digest, signature, and immutability policy | Can actual content be identified and overwrites prevented? |
| Release manifest | List of artifacts, configs, migrations, and evidence references | Is there a complete, auditable release record? |
| Promotion | Staging/prod deployment records and digest comparison | Is production running the exact tested artifact? |
| Runtime verification | Inventory, rollout status, config revision, and smoke tests | Does runtime match the release manifest? |
| Rollback | Known-good release, digest, schema/config compatibility | Can a known-good version be located and redeployed? |
| Retention | Registry, report, manifest, and deployment history retention | Does evidence persist when needed for investigation or rollback? |
| Access/audit | CI, registry, signer, deploy permissions, and audit logs | Who can build, sign, promote, deploy, or alter evidence? |

Before handing over the release process, demonstrate that:

- Every release has an identified source revision and change review.
- Build runs and toolchains are identifiable and traceable.
- Test results specify suites, statuses, and tested sources/artifacts.
- Test skips, retries, flaky results, and exceptions are documented.
- Artifacts have immutable digests or equivalent content-verification mechanisms.
- SBOMs, scans, provenance, and signatures are linked per policy.
- Release manifests list artifacts, configurations, and migrations.
- Promotion uses the exact approved artifact.
- Deployment records and runtime inventory verify the actual digest.
- Known-good releases can be located and include compatibility notes.
- Evidence is retained long enough with appropriate access controls and auditing.
- Owners and runbooks can trace, redeploy, or roll back.

If a running artifact cannot be linked to source/build/test evidence, record it as a readiness gap. Do not mark it passing based solely on a version string or release label.

## 18. Incident Release Traceability Runbook

When investigation or rollback is needed, the on-call responder should start from the deployment record and trace back to the release manifest.

1. Identify the service, environment, deployment ID, and failure start time.
2. Retrieve the release ID, artifact tag, and actual digest from runtime.
3. Reconcile the digest against the registry and release manifest.
4. Trace source commit, PR/MR, build run, and provenance.
5. Inspect tests, scans, SBOM, exceptions, and approvals.
6. Compare the current release against the known-good release.
7. Check config revision, feature flags, schema/migrations, and dependency compatibility.
8. Choose rollback or roll-forward per runbook and approval authority.
9. Verify post-deployment digest, smoke tests, and SLIs.
10. Save the incident timeline, release mapping, and final decision.

If the runtime digest does not match the manifest, halt further promotions and escalate to the release/security owner. Do not alter the manifest to make the record match runtime without first investigating the origin.

## 19. Common Mistakes

**Storing only version tags.** Tags can be overwritten and do not uniquely identify content. Store digests and verify them at deploy time.

**Using branch names instead of commit SHAs.** Branches move over time. Record the actual built SHA.

**Assuming a green pipeline means the release was fully checked.** Some stages may have been skipped or reports may belong to different sources. Record suites, statuses, and tested targets.

**Rebuilding during promotion.** Production artifacts may differ from tested artifacts. Build once and promote the same digest when the workflow permits.

**Not binding scans to digests.** Old scan reports do not prove the current artifact has no vulnerabilities. Record digest and scanner/database versions.

**SBOM not matching the final image.** Source SBOMs can omit base images or dependencies added during packaging. Generate and verify SBOMs for the final artifact.

**Treating signatures as proof of quality.** Signatures verify signing origin and integrity, not that software is bug-free. Combine tests, scans, and runtime validation.

**Not retaining old release manifests and reports.** When an incident occurs, the artifact may remain while evidence has been deleted. Align retention with rollback and investigation needs.

**Rolling back by only changing the image tag.** Config, schema, messages, and external dependencies may be incompatible. Check the full release state before rolling back.

**Editing records after an incident to legitimize an artifact.** Do not fabricate assumed source or test links. Document what cannot be verified and treat it as a finding.

## 20. Review Closing Checklist

Before ORR confirms release traceability readiness, verify:

- Source repository, commit SHA, PR/MR, and approvals are linked.
- Build pipeline/run, builder identity, and toolchain version are recorded.
- Every test report specifies suite, status, timestamp, and source/artifact target.
- Test retries, skips, flaky results, and exceptions are not hidden.
- Artifacts have verified repositories, tags, and digests.
- SBOMs, vulnerability scans, license evidence, provenance, and signatures are bound to the exact digest.
- The registry has appropriate push/delete/retag permissions and immutability policies.
- The release manifest lists all relevant artifacts, config revisions, and migrations.
- Staging and production promote the same approved artifact digest.
- Runtime inventory confirms actual content after deployment.
- Known-good releases and rollback compatibility are defined.
- Evidence, artifacts, and deployment history have appropriate retention.
- Runbooks explain how to trace source, tests, artifacts, and rollbacks.
- Every gap has an owner, deadline, and authorized risk acceptance decision.

Release traceability helps the team know exactly what is running and why that version was allowed to be released. When source, reviews, tests, provenance, artifacts, configurations, and deployments are linked via stable identifiers, investigation, verification, and rollback become faster, better grounded, and less dependent on the on-call responder's memory.
