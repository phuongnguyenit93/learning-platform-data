# Designing Snapshot, Release Candidate, and Release Flows

## 1. The Artifact Lifecycle Management Problem

A build pipeline can produce artifacts multiple times a day. There are builds for continuous integration, test builds for QA, release candidates, and official builds used by production applications. If everything is pushed to the same repository or overwrites the same version, operators struggle to answer critical questions:

- Which build was produced from which commit and build run?
- Which artifact has passed testing, security scanning, and approval?
- Is QA testing the exact same bytes that will go to production, or a different build?
- Who is allowed to modify an artifact after release?
- When a release candidate fails, which components need to be removed?
- After release, how do you reproduce the exact artifact and verify its integrity?

In **Sonatype Nexus Repository**, you can organize the artifact lifecycle using separate hosted repositories for snapshots and releases; group repositories to provide stable read endpoints for each stage; CI/CD to orchestrate builds, checks, and publishing; and Staging/Build Promotion to support tagging, moving components between hosted repositories, and discarding failed candidates if your Nexus license permits.

This lesson belongs to the **Release Management** chapter, in the module on operating Nexus Repository to manage, distribute, and control artifacts across the build and release pipeline. The focus is on designing snapshot, release candidate (RC), and release flows, preserving release immutability, managing promotion, and handling rollbacks.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish between snapshots, release candidates, and official releases.
2. Choose hosted repositories and version policies suited to each stage.
3. Design group repositories as lifecycle-based read endpoints.
4. Organize build IDs, component tags, release manifests, and metadata for traceability.
5. Build quality gates before promoting artifacts.
6. Use Staging/Build Promotion when entitlement supports it, or orchestrate publishing flows via CI according to edition capabilities.
7. Protect releases from redeploy, handle failed candidates, and plan rollbacks.

> **Scope:** Examples use Maven as the illustrative format, then extend to npm and Docker. Repository names are examples only; replace them with actual IDs. Nexus Staging/Build Promotion is a feature requiring a licensed entitlement in published Sonatype editions. Do not assume every deployment has this feature. Always verify the instance's license, version, and API Reference.

## 2. Distinguishing Snapshots, Release Candidates, and Releases

These three states represent three different levels of stability and testing evidence.

| State | Purpose | Maven version example | Key rule |
|---|---|---|---|
| Snapshot | Continuous build during development | 2.7.0-SNAPSHOT | Can be republished according to snapshot policy; do not use as an official release |
| Release candidate (RC) | Near-final build for testing and approval | 2.7.0-rc.1 or build tag rc-1 | Must uniquely identify the exact source/build and bytes tested |
| Release | Official build for consumers | 2.7.0 | Immutable; do not change the contents of the same version after release |

### 2.1. Snapshot

A snapshot reflects an unfrozen development state. For Maven, versions ending in -SNAPSHOT are treated by Maven as snapshots. Upon deployment, a Maven repository can store timestamped snapshots and metadata pointing to the latest build. Therefore, the same coordinates 2.7.0-SNAPSHOT can resolve to a different build over time.

Use snapshots to:
- Integrate between modules under active development.
- Run nightly or branch builds.
- Continuously deliver new builds to internal QA.
- Detect issues early before freezing a release.

Do not use snapshots for production dependencies or as the sole evidence of an approved artifact. When you need to reproduce a specific build, record the build ID, timestamped version, checksum, and source revision.

### 2.2. Release Candidate

An RC is a candidate built from a selected source revision to run final testing. Multiple candidates such as 2.7.0-rc.1 and 2.7.0-rc.2 may be issued if defects are found and a rebuild is needed.

Each RC must have a distinct identity:
- Unique version/package identifier or build identifier.
- Source commit SHA/tag.
- Pipeline/build number.
- List of dependencies and toolchain.
- Checksum of each asset.
- Test, scan, and approval results.
- Reference to the release manifest.

Do not overwrite rc.1 with bytes from another build. If a rebuild is required, create rc.2 or a new build identity. This ensures QA knows exactly which candidate was tested.

### 2.3. Official Release

A release is assigned a stable version, for example 2.7.0. Once released, the artifact, metadata, and checksum must be fixed. If a bug is discovered after release, issue a new version (2.7.1) or use deployment rollback to an older version. Do not modify the bytes of 2.7.0 in the repository to "hot-patch" it.

A release should have:
- A stable and unique version.
- An immutable source tag/commit.
- Build provenance and checksums.
- Appropriate testing/security reports.
- Approving person or system.
- Release timestamp and release notes.
- Links to the component/assets in Nexus.

## 3. Designing Repositories by Lifecycle

You do not need to create a repository for every build. A fixed set of repositories, combined with groups and tags, keeps endpoints stable and avoids accumulating hundreds of short-lived repositories.

Maven example:

| Repository ID | Type | Version policy | Purpose |
|---|---|---|---|
| maven-central-proxy | Proxy | Mixed | Cache dependencies from Maven Central |
| maven-snapshots | Hosted | Snapshot | Development/nightly artifacts |
| maven-incoming | Hosted | Mixed or format-appropriate policy | Receive new artifacts for validation |
| maven-rc | Hosted | Release-compatible/Mixed depending on configuration | Store identified RCs |
| maven-releases | Hosted | Release | Approved production artifacts |
| maven-dev-group | Group | — | Read endpoint for developers/builds |
| maven-qa-group | Group | — | Read endpoint for QA |
| maven-prod-group | Group | — | Read endpoint for production consumers |

Version policy configuration must be compatible with the format and Nexus version. For Maven, the maven-snapshots repository should use the Snapshot policy; maven-releases should use the Release policy. Incoming or rc repositories can use Mixed if they need to accept test versions without the -SNAPSHOT suffix, but you must properly consider format rules and how promotion works. Do not choose a version policy based solely on the repository name.

### 3.1. Hosted, Proxy, and Group in Workflows

- **Hosted** is where Nexus stores artifacts published by the organization.
- **Proxy** fetches and caches dependencies from a remote repository.
- **Group** aggregates hosted/proxy members into a single shared read endpoint.

A group is not a promotion repository. Adding a member to a group lets consumers see the artifact through the group endpoint, but the artifact still resides in the hosted member. Moving an artifact from one stage to another requires using an appropriate promotion/copy/move mechanism or publishing according to the designed workflow.

### 3.2. Organizing Stable Endpoints

For example:
- Developers use maven-dev-group to resolve snapshots and dependencies.
- QA uses maven-qa-group to resolve candidates ready for testing.
- Production builds/deployments use only maven-prod-group or an approved release endpoint.

Keep endpoint URLs stable and change group membership when lifecycle policy changes. Do not let production consumers use a group that has maven-snapshots or maven-incoming as a member.

~~~mermaid
flowchart TD
    DEV["Developer / CI build"] --> DEVGRP["maven-dev-group"]
    DEVGRP --> SNAP["maven-snapshots"]
    DEVGRP --> CENTRAL["maven-central-proxy"]
    DEV --> IN["maven-incoming"]
    IN --> QA["maven-qa-group"]
    QA --> RC["maven-rc"]
    QA --> CENTRAL
    RC --> TEST["QA / security / acceptance gates"]
    TEST -->|"approved"| REL["maven-releases"]
    REL --> PROD["maven-prod-group"]
    PROD --> DEPLOY["Production consumers"]
~~~

The diagram illustrates the lifecycle logic. Depending on the edition, promotion may move components between hosted repositories; groups only expose read endpoints and do not automatically copy artifacts.

## 4. Snapshot Flow for Continuous Development

### 4.1. Publishing Snapshots

When a developer merges changes into a development branch:
1. CI checks out the source revision.
2. Installs dependencies via the configured group endpoint.
3. Runs compile, unit tests, and quality checks.
4. Generates a standardized snapshot version.
5. Deploys to the hosted snapshot repository.
6. Stores the build ID, commit SHA, checksum, and pipeline results.

Example pom.xml:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.com/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.com/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Maven selects the repository based on the version. Credentials reside in settings.xml, and server IDs must match nexus-releases and nexus-snapshots; do not put passwords/tokens directly in the POM.

### 4.2. Snapshot Metadata and Reproducibility

Maven snapshots can generate timestamped files and maven-metadata.xml so clients can determine the latest snapshot. Redeploying the same snapshot version updates that metadata. Therefore:
- CI should record the build number and timestamped artifact identifier.
- Do not use LATEST/SNAPSHOT as a production deployment key.
- If testing requires an exact snapshot, download by timestamp/build identity or record the checksum/asset path.
- Do not clean up snapshots currently in use by integration environments.

### 4.3. Snapshot Policies

An applicable baseline:
- Only development and nightly branches may publish snapshots.
- Snapshots may only be read by internal developers/CI/QA.
- Disallow anonymous access if snapshots contain internal code.
- Clean up based on age and last download, while keeping enough builds for investigation.
- Separate snapshots by team/project if permission boundaries or cleanup rates differ.

Illustrative policy examples, to be tuned to build cadence:

| Snapshot type | Suggested retention | Used for |
|---|---|---|
| Temporary pull request | A few days | CI branch checks |
| Nightly | 1–2 weeks | Integration testing |
| Active branch snapshot | A few weeks | Team development |
| Incident-related snapshot | Per ticket/hold | Investigation and reproduction |

These are operational recommendations, not Nexus defaults. Determine retention from actual consumers and audit requirements.

## 5. Release Candidate Flow

### 5.1. Starting a Release Train

When the team decides to release 2.7.0:
1. Lock the feature scope and source branch.
2. Create an immutable source tag, e.g., v2.7.0-rc.1.
3. CI builds from the specific tag/commit.
4. Enforce dependency policy: release dependencies only, no snapshots outside an exception list.
5. Publish the RC artifact with a distinct version/package identity.
6. Generate a release manifest recording commit, pipeline run, artifact coordinates, checksums, and dependencies.
7. Start testing gates.

Do not rebuild the same RC version after modifying source code. Every build with different bytes must have a different RC/build identity.

### 5.2. Quality Gates

| Gate | Required evidence | Pass criteria |
|---|---|---|
| Unit/integration tests | Test report, test run ID | All mandatory tests pass |
| Package validation | Metadata/POM/manifest, layout | Resolvable by consumers |
| Dependency/security scan | Scan report, policy result | No blocking violations |
| License/compliance | License inventory/approval | Policy compliant |
| Functional/UAT | QA report and sign-off | Key scenarios pass |
| Compatibility | OS/runtime/client matrix | Supported platforms pass |
| Integrity | SHA-256/digest, signature | Artifact matches build output |
| Release approval | Approver, timestamp | Authorized to promote |
| Documentation | Release notes, migration notes | Completed |

Do not equate a green build with an approved release. Gates can run in parallel, but promotion decisions only occur once all mandatory evidence is present.

### 5.3. Candidate Manifest

Minimal JSON manifest example:

~~~json
{
  "release": "2.7.0",
  "candidate": "rc.1",
  "source": {
    "repository": "payments-api",
    "commit": "9f3c2d7a...",
    "tag": "v2.7.0-rc.1"
  },
  "build": {
    "pipeline": "payments-release",
    "run": "build-1842",
    "createdAt": "2026-11-30T02:15:00Z"
  },
  "artifacts": [
    {
      "repository": "maven-rc",
      "groupId": "com.acme.payments",
      "artifactId": "payments-api",
      "version": "2.7.0-rc.1",
      "sha256": "replace-with-real-digest"
    }
  ],
  "gates": {
    "tests": "passed",
    "security": "passed",
    "approval": "pending"
  }
}
~~~

The digest in the example is a placeholder, not a real checksum. A complete manifest may include all modules, classifiers, container image digests, dependency lockfiles, SBOMs, provenance, and links to reports. Do not put secrets or tokens into the manifest.

### 5.4. Rejecting an RC

If a gate fails:
- Mark the RC as rejected/failed in CI/release records.
- Do not promote the RC.
- Retain logs/reports according to incident or release retention.
- Fix the source and increment the candidate/build identity.
- Build the next RC and re-run relevant gates.
- Clean up failed candidates under cleanup policy after the hold window.

Do not edit assets of an RC already tested by QA to turn it into a new build.

## 6. Promotion with Nexus Staging/Build Promotion

### 6.1. License and Capability Conditions

Sonatype documents Staging/Build Promotion as a feature available only in licensed Nexus Repository entitlements, such as Nexus Repository Pro/Pro+, Enterprise Sonatype Cloud, and corresponding self-hosted deployments. Check your instance entitlement before designing a pipeline that depends on this API.

When Staging is available, Nexus provides building blocks:
- Hosted repositories to receive and store components.
- Component tags to mark a set of artifacts belonging to the same build.
- REST endpoints to move/promote or delete components by tag.
- External CI/CD to evaluate quality gates and invoke the API.

Staging/Build Promotion does not mean the entire QA/approval process is automatically decided inside Nexus. The pipeline remains the orchestrator of gates and evidence.

### 6.2. Tagging a Build

When CI uploads multiple components, apply a shared tag identifying the build:
- Project/job ID.
- Pipeline run/build number.
- Release candidate ID.
- Source commit.

Examples:
~~~text
payments-api-build-1842
payments-api-v2.7.0-rc.1
~~~

A tag must identify an unambiguous set of components. Avoid reusing tags across builds or applying a release tag to components not from the same source revision.

### 6.3. Promoting from Incoming to QA and Then Release

Example flow:
1. Upload components to maven-incoming.
2. Apply the build tag to all components of the run.
3. CI verifies the component list and manifest.
4. Call the staging API to move/promote tagged components to maven-rc or the QA repository.
5. QA and security test artifacts at that stage.
6. After approval, call the API to move/promote the tag to maven-releases.
7. Record the response, build tag, source/target repositories, and approver.

Do not copy endpoints or payloads from other guides without checking Swagger/OpenAPI on your running Nexus version. Obtain exact route names and request schemas directly from your instance's API Reference. Sonatype provides REST endpoints for tag, move/promote, and delete in the Staging API.

### 6.4. Move, Copy, and Group Endpoints

Promotion in Staging can move components between hosted repositories; artifacts are not necessarily duplicated physically. Exact behavior depends on the operation/version and repository/blob store. Read the API response and staging documentation before designing audit/rollback.

A group repository only acts as an aggregated read endpoint. Adding a hosted repository to a QA group does not mean components have been promoted from incoming. Ensure the operation has placed components into the intended hosted target before exposing the group to consumers.

### 6.5. Without Staging Entitlement

If the instance does not have the Staging/Build Promotion feature:
- Use CI/CD as the lifecycle orchestrator.
- Publish the RC to a separate hosted repository using a supported client/Components API.
- Keep quality gates and manifests in the pipeline/release system.
- After approval, publish the exact tested artifact to the release repository using a supported method.
- Verify the destination artifact checksum matches the approved RC.
- Restrict release write permissions to a protected publisher job only.

Do not simulate move/promotion with ad-hoc copy scripts and claim equivalence to the Staging API. You must verify metadata, component completeness, classifiers, manifests, and checksums. If copying is used, treat it as a new publish operation with reconciliation evidence.

## 7. Official Releases and Immutability

### 7.1. Maven Release Repository

A release hosted repository should set Deployment Policy to **Disable redeploy**. Sonatype documents this as the default: a client can deploy a component only once; repeated deployments of the same component are rejected. Allow redeploy permits overwriting the same component and should only be used when a process strictly requires it under controlled governance.

The release job must ensure:
- Version does not contain -SNAPSHOT.
- Coordinates do not already exist in the release repo.
- All quality gates and approvals are satisfied.
- Artifact checksums match the approved RC.
- Publisher identity writes only to the hosted release repository.
- Release manifest, notes, and provenance are saved.

### 7.2. Versioning by Ecosystem

| Ecosystem | Snapshot/development | Candidate | Release |
|---|---|---|---|
| Maven | 2.7.0-SNAPSHOT | 2.7.0-rc.1 or pre-release version by convention | 2.7.0 |
| npm | 2.7.0-dev.<build> | 2.7.0-rc.1 | 2.7.0 |
| NuGet | 2.7.0-ci.<build> | 2.7.0-rc.1 | 2.7.0 |
| Python | 2.7.0.devN | 2.7.0rc1 | 2.7.0 |
| Docker | Build/commit tag | Candidate tag | Release tag + immutable digest |

Valid version syntax and comparison precedence depend on each ecosystem's standard. Do not copy Maven conventions verbatim to npm/NuGet/Python. Release versions must never be reused for different content.

### 7.3. Docker Tags and Digests

Docker tags like 2.7.0 and 2.7.0-rc.1 are human-readable references; image content is identified definitively by its manifest digest. In the release manifest, record the registry/repository, image name, candidate/release tag, SHA-256 manifest digest, and platform/architecture manifests when using multi-arch images.

If promoting an image by retagging or copying, verify source and destination digests. Tags can be moved to point to a different digest; production consumers should pin digests when high reproducibility is required.

### 7.4. Never Modify Published Releases

If a bug is discovered after release:
- Create a new patch version.
- Publish the new artifact through the full pipeline.
- Update deployment manifests/rollout.
- Document supersedes/fixes relationships in release notes.
- Retain the old artifact for rollback/investigation per retention policy.

Do not upload new bytes to existing coordinates/version using Allow redeploy to mask a release defect.

## 8. Group Repositories and Stage-Based Artifact Visibility

Group repositories limit the set of components visible to each consumer group through an endpoint:
- maven-dev-group: snapshots + proxy public dependencies.
- maven-qa-group: RC/QA hosted + proxy dependencies.
- maven-prod-group: release hosted + approved proxy dependencies.

This establishes lifecycle distribution boundaries. However, read permission on a group can allow reading its members through the group endpoint. Do not include private repositories or sensitive snapshots in a group broader than authorized.

When adding/removing members:
1. Check which consumers use the group.
2. Assess whether the change introduces or removes versions at the same coordinates.
3. Account for client/package manager caches.
4. Check group and nested group permissions.
5. Announce changes if dependency resolution is affected.
6. After editing, test with a representative account for each consumer group.

Group membership can alter visible content without changing the URL. Therefore, group management is part of release governance; production member changes must be reviewed.

## 9. Approval, Audit, and Accountability

### 9.1. Separation of Duties

| Role | Responsibility | Recommended permissions |
|---|---|---|
| Build service | Create snapshots/incoming | Add to dev/incoming |
| Release candidate publisher | Upload RC | Add to RC repository |
| QA | Test and sign off results | Read RC, no overwrite permission |
| Security/compliance | Scan and policy review | Read artifacts/metadata, update scan results in respective system |
| Release approver | Approve production release | Approval in CI/release workflow |
| Release publisher | Promote or publish release | Narrow write permission to maven-releases / required staging API |
| Nexus administrator | Configure repositories, roles, cleanup | Scoped and audited admin permissions |

Do not grant release write permissions to every developer or pull-request job. Approvers and the service identity performing publication should have clear separation of responsibilities.

### 9.2. Audit Records

Each release should record the release version and selected candidate version; source commit/tag; pipeline run/build ID; source/target repositories; component tag if Staging is used; list of coordinates/assets or image digests; SHA-256/checksums before and after promotion/copy; results of each quality gate; approver and timestamp; promotion/publication timestamp; release notes and deployment references.

Do not store credentials/tokens. Do not rely solely on tag names; manifests and digests provide binding evidence between source, build, and components.

## 10. Lifecycle-Based Cleanup and Retention

Cleanup must follow lifecycle stages rather than applying a single retention rule to every repository.

| Repository | Cleanup goal | Must retain |
|---|---|---|
| Snapshots | Remove old/unused builds | Snapshots currently referenced by CI/QA |
| Incoming | Clean up unpromoted builds after hold period | Builds awaiting testing/investigation |
| RC | Remove rejected/expired candidates | RCs under QA or awaiting release approval |
| Releases | Long retention per policy/audit | Production versions in use and needed for rollback |
| Proxy | Clean up unused cache per policy | Dependencies still needed by builds or reproducibility |

Nexus Cleanup Policies are created by administrators, assigned to repositories, and executed via Cleanup Tasks; policies/tasks are not configured by default. Criteria can evaluate component age, last download/usage, and release type depending on format. For Maven, -SNAPSHOT is recognized as prerelease under Sonatype cleanup guidance.

Before scheduling cleanup:
1. Preview the list of components to be deleted if your version/UI supports it.
2. Verify no snapshots actively serving branches/releases are deleted.
3. Retain open RCs or those under a release hold.
4. Do not let a prerelease policy accidentally delete candidate versions the organization needs to keep.
5. Check backup schedules and retention/audit policies.
6. Test on a staging/test repository first.

Nexus Repository 3.95+ adds options to assign policies to specific repositories and retain a number of latest versions in the New UI according to current documentation. Older versions may lack matching fields; design policies around features actually present in your instance.

## 11. Rollback and Handling Failed Releases

### 11.1. RC Fails Before Production

If an RC fails:
- Do not promote.
- Mark the build/tag as rejected in release records.
- Retain logs and reports for the hold period.
- Once investigation is no longer needed, delete components via the Staging API or an appropriate cleanup policy.
- Create a new RC from fixed source with a new candidate version.

### 11.2. Promoted to the Wrong Repository

If a component was mistakenly moved to the wrong stage:
1. Halt downstream/deployment pipelines consuming that artifact.
2. Identify affected component IDs, coordinates, and tags.
3. Check whether the operation was a move or copy.
4. Use supported operations/APIs to return the component to an appropriate state or remove the erroneous build per runbook.
5. Verify group membership no longer exposes the artifact unintentionally.
6. Record an audit/change event and re-run gates.

Do not manually delete blob store/files on the filesystem. Direct storage manipulation can corrupt database/blob references.

### 11.3. Faulty Production Release

Prefer rolling back at the deployment layer to a previously released version/digest. If a fix is required:
- Create a new patch release version.
- Re-run build/test/scan/approval.
- Publish an immutable artifact.
- Update the production deployment.
- Record the release incident and superseded version mapping.

Retain old release artifacts for as long as needed for rollback and investigation; delete only under an owner-approved retention policy.

## 12. Lab: Designing a Pipeline from Snapshot to Release

### Prerequisites

- Authorized Nexus staging or lab environment.
- Hosted Maven snapshot, incoming/RC, and release repositories.
- Group endpoints for developer, QA, and production.
- Maven, a CI pipeline, and distinct scoped service identities.
- If practicing tag/move/promote in Nexus, the instance requires Staging/Build Promotion entitlement.

### Step 1 — Prepare Repositories

Create or verify:
- maven-snapshots: hosted, Snapshot policy.
- maven-incoming: hosted receiving new builds.
- maven-rc: hosted receiving candidates.
- maven-releases: hosted, Release policy and Disable redeploy.
- maven-dev-group, maven-qa-group, maven-prod-group: members aligned to lifecycle.

Do not add snapshot/incoming to the production group.

### Step 2 — Publish Snapshot

Build version 2.7.0-SNAPSHOT and deploy to the snapshot repository using Maven. Record commit SHA, build ID, and timestamped artifact/checksum. Verify a dependency consumer can resolve the snapshot from the dev group.

### Step 3 — Create RC

Create source tag v2.7.0-rc.1. Build from the tag, disallow unauthorized snapshot dependencies, publish to incoming/RC, and generate a manifest. Create a build-based component tag if using Staging.

### Step 4 — Run Quality Gates

Run tests, scans, compatibility checks, and UAT. Save reports, results, approver, and digests. Intentionally mark one gate failed in the lab to verify the RC cannot be promoted.

### Step 5 — Promote

If entitled:
- Use the Swagger API of your exact instance to tag/inspect/move/promote components.
- Promote the QA-approved tag to hosted release.
- Save source/target, tag, and response in the release record.

If not entitled:
- Use a protected release job to publish the exact tested artifact.
- Compare checksums between the RC and release repositories.
- Document the operation as a republish/copy, not Nexus Staging promotion.

### Step 6 — Verify Release

- Component/version exists in maven-releases.
- Deployment policy is Disable redeploy.
- Maven consumer resolves from prod group.
- Release checksum matches the approved RC artifact.
- Snapshots/RCs do not appear via prod group.
- Readers cannot publish to the release repository.
- Publishing the same release version a second time is rejected.

### Step 7 — Test Rollback

In the lab, discover a bug after RC creation but before production: reject it and create a new RC version. Simulate a post-release defect by rolling back deployment to the previous version, then publishing a new patch version. Do not overwrite the release version.

### Acceptance Record Template

| Field | Value |
|---|---|
| Nexus version/edition/entitlement | |
| Lifecycle repository IDs | |
| Group endpoints | |
| Source commit/tag | |
| Snapshot coordinates/build ID | |
| RC version/build ID | |
| Component tag | |
| Quality gate results | |
| Approval reference | |
| Release version | |
| Source/target repository | |
| SHA-256 before/after promotion | |
| Deployment policy | |
| Negative permission test | |
| Rollback result | |
| Owner/review date | |

Do not record tokens or secrets in the acceptance record.

## 13. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Maven deploys snapshot to release repo | Wrong URL/profile or version policy | Check distributionManagement, server ID, and repository policy |
| Release version rejected | Disable redeploy and component already exists | Use a new version; inspect existing component before retrying |
| RC resolves for developers but QA cannot see it | QA group missing RC repo or wrong ACL | Check group membership and read permissions |
| Production sees snapshots | Prod group contains snapshot/incoming or overly broad nested group | Audit members/nested groups and anonymous permissions |
| RC cannot be promoted | Missing entitlement, privilege, component tag, or wrong target repo | Verify license, API schema, tag, and permissions |
| Only part of component promoted | Tag does not cover all modules/assets | Check tag membership and manifest before promotion |
| Checksum differs after promotion | Rebuilt/redeployed or copied different bytes | Halt release, reconcile assets and build provenance; do not overwrite |
| QA tested a different build than production | Rebuilt after QA or mutable version/tag | Promote the exact artifact/digest approved by QA |
| Cleanup deleted an open RC | Policy ignores lifecycle hold | Adjust criteria, preview, and maintain hold markers/records |
| Snapshot consumers get stale builds | Metadata/cache or snapshot update out of sync | Check metadata, client cache, and timestamped version |
| Promotion confused with group membership | Only changed group member, component still in source repo | Verify component in hosted target; distinguish expose vs. move |
| Missing artifact for rollback | Release retention too short | Retain versions needed for rollback per policy and verify backups |

## 14. Pre-Release Checklist

### Repositories and Versions
- [ ] Snapshot, RC, and release have separate version/repository policies.
- [ ] Hosted repositories are the publish/promotion targets.
- [ ] Group endpoints are separated for developer, QA, and production.
- [ ] Production group does not contain snapshot or incoming.
- [ ] Release repository uses Disable redeploy.

### Build and Quality Gates
- [ ] Built from a specific source tag/commit.
- [ ] RC has a unique version/build identity.
- [ ] Manifest records components/assets/checksums.
- [ ] Tests, security, compliance, UAT, and approvals passed.
- [ ] No rebuild occurred after QA approval while keeping the same RC identity.

### Promotion and Permissions
- [ ] Staging/Build Promotion entitlement confirmed if used.
- [ ] Component tag covers all modules/assets.
- [ ] Source/target repositories are correct.
- [ ] Promotion is orchestrated via CI/API with an audit record.
- [ ] Release publisher is a dedicated identity with narrow write permissions.
- [ ] QA lacks permission to overwrite releases.

### Retention and Rollback
- [ ] Cleanup policies previewed and executed by lifecycle.
- [ ] Rejected RCs have a hold period before cleanup.
- [ ] Older release versions retained sufficiently for rollback/audit.
- [ ] Deployment-layer rollback runbook exists.
- [ ] Checksum/digest verified after promotion.
- [ ] No manual blob store edits performed for rollback.

## 15. Self-Check Questions

**Question 1.** Why shouldn't 2.7.0-SNAPSHOT be used as a production version?

*Hint:* Snapshots have time-varying update semantics; the same version can resolve to different bytes. Production requires a fixed version/digest.

**Question 2.** How does a release candidate differ from an official release?

*Hint:* An RC is undergoing or awaiting quality gates and approval. An official release is an approved, immutable artifact distributed to production.

**Question 3.** Why must each RC have a distinct build identity and checksum?

*Hint:* QA and release must prove the exact same set of bytes was tested and released; if rebuilt, a new candidate must be distinguished.

**Question 4.** Does a group repository automatically move components between hosted repositories?

*Hint:* No. A group provides an aggregated read endpoint. Promotion/moving requires a separate operation.

**Question 5.** Is Staging/Build Promotion in Nexus available in all editions?

*Hint:* No. Sonatype lists this as a feature under licensed entitlements; the license must be verified.

**Question 6.** Why should a release repository use Disable redeploy?

*Hint:* Prevents the same coordinates/version from being overwritten, ensuring consumers can trust that a release version retains its content.

**Question 7.** When a bug is found after release, should you modify the bytes of the existing version or release a patch version?

*Hint:* Keep the old version immutable, roll back the deployment if needed, and release a new version through quality gates.

**Question 8.** Why compare digests after promotion/copy?

*Hint:* Ensures production bytes match the QA-approved RC artifact, preventing accidental promotion or content alteration.

### Lesson Takeaway

Design the lifecycle by separating **snapshot → release candidate → release**, binding each stage to the right repository, group endpoint, identity, and quality gates. Snapshots serve development; RCs are frozen builds for testing; releases are immutable artifacts. Use component tags and Staging/Build Promotion when entitlement supports them; otherwise, have CI publish the approved artifact and verify checksums. Keep release repositories on Disable redeploy, govern group membership, apply lifecycle-based cleanup, and roll back at the deployment layer. Every release must be traceable from source commit to build, component, asset, digest, and approval.

## 16. References

1. [Sonatype – Staging](https://help.sonatype.com/en/staging.html): hosted repositories, component tags, REST endpoints, build/test/release promotion workflow.
2. [Sonatype – Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): lifecycle stages, CI-driven promotion, group endpoints, cleanup, and migration concepts.
3. [Sonatype – Nexus Repository Pro Features](https://help.sonatype.com/en/nexus-repository-pro-features.html): entitlement for Staging and Build Promotion.
4. [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): Maven release/snapshot hosted repositories and version policies.
5. [Sonatype – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): distributionManagement, snapshotRepository, and credential mapping.
6. [Sonatype – Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Disable redeploy, Allow redeploy, and Read-only deployment policies.
7. [Sonatype – Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): cleanup criteria, release/prerelease, and retention.
8. [Sonatype – Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html): deploy, move, and delete packages in staging workflows.
9. [Sonatype – Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html): differences between Nexus Repository 2 and 3 staging, tagging, and REST workflows.
