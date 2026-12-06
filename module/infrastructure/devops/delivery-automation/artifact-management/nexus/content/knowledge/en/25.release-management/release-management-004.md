# Distinguishing Nexus Repository 2 and Nexus Repository 3 Staging Tools

> **Chapter:** Release Management  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Compare staging models in Nexus Repository 2 and Nexus Repository 3; understand Staging Suite, staging profiles/rulesets/repositories in Nexus 2 and the hosted repository, component tags, REST API, and CI/CD orchestration model in Nexus 3; plan release workflow migration.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain what problems staging solves in the artifact lifecycle.
2. Recognize Staging Suite and the objects Staging Profile, Staging Repository, Staging Ruleset, and Build Promotion in Nexus Repository 2.
3. Describe the deploy, close, validate, promote/release, or drop workflow in Nexus 2.
4. Explain Nexus Repository 3's staging model based on hosted repositories, component tags, and REST APIs.
5. Distinguish dynamic per-build staging repositories from a fixed set of stage-based hosted repositories.
6. Identify differences in formats, UI, metadata, permissions, and workflow orchestration.
7. Select suitable staging architectures for Maven, npm, Docker/OCI, Helm, and Raw on Nexus 3.
8. Call move/delete staging APIs by tag and verify digests/counts before promotion.
9. Build access boundaries so consumers only see artifacts appropriate to their stage.
10. Plan process migration from Nexus 2 to Nexus 3 without assuming in-flight staging data transfers automatically.

**Key point:** Nexus Repository 2 and Nexus Repository 3 have two distinct staging models. Nexus 2 uses Staging Suite with temporary repositories created per build; Nexus 3 uses tags to group components/assets and REST APIs to move them between hosted repositories in a CI/CD-orchestrated workflow. Sonatype confirms there is no direct compatibility between the two models. [Sonatype — Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html)

## 2. What Is Staging and Why Is It Needed?

Staging is the phase of holding artifacts after build but before exposing them to production users or public release repositories. A release candidate is isolated to run verification steps:
- Unit/integration/acceptance tests.
- Dependency, license, and vulnerability checks.
- Checksum, signature, provenance, and SBOM verification.
- Compatibility testing against a UAT environment.
- Approval by a release manager or change authority.

If requirements pass, the artifact is promoted to the next stage. If it fails, the candidate is discarded or retained for investigation.

Staging helps organizations answer:
- Which build is currently under test?
- Which artifacts belong to the same build/release candidate?
- Who approved it and based on which results?
- Which exact components reached production?
- Can an untested artifact be mistakenly downloaded by production consumers?

```mermaid
flowchart LR
  B["Build"] --> I["Incoming / Candidate"]
  I --> T["Test / UAT"]
  T --> G{"Quality gate"}
  G -->|Pass| P["Production / Release"]
  G -->|Fail| D["Drop / Quarantine"]
  P --> C["Consumer"]
```

Staging does not replace CI tests, security scans, or approvals. The repository manager provides storage, visibility controls, and artifact-transfer mechanisms; CI/CD or release processes decide when to move.

## 3. Nexus Repository 2: Staging Suite

### 3.1. Per-Build Temporary Repository Model

In Nexus Repository 2 Professional, Staging Suite organizes the build promotion workflow around staging profiles and temporary repositories:
- CI deploys components into a matching profile.
- Nexus creates a staging repository to hold the build's components.
- Operators/CI close the staging repository.
- Staging rulesets evaluate rules.
- Closed builds can be promoted/released to target repositories or dropped if failing.
- Temporary repositories can be cleaned up by policy/tasks.

Nexus 2 typically creates a separate repository per build rather than keeping a single fixed repository for all builds. This isolates candidates well, but poor housekeeping can accumulate large numbers of staging repositories.

### 3.2. Objects in Staging Suite

| Object | Role |
|---|---|
| Staging Profile | Defines how deployments are captured into staging, target repositories, and associated rules |
| Staging Repository | Temporary repository holding artifacts for one build/release candidate |
| Staging Ruleset | Rules validating components before a staging repository is closed |
| Staging Upload | UI feature for manually uploading components under a staging profile |
| Build Promotion | Workflow actions to close, promote/release, or drop a build |

Menus and names may vary by Nexus 2 version, edition, and configuration. Staging Suite is a Nexus Repository 2 Professional feature; do not apply these UI instructions to Nexus 3. [Sonatype — Nexus Repository 2 Help](https://cdn.download.sonatype.com/repository/downloads-prod-group/2/Sonatype%20Nexus%20Repository%202%20Help.pdf)

### 3.3. Nexus 2 Workflow

```mermaid
flowchart TD
  A["Maven build / deploy"] --> B["Staging Profile captures deployment"]
  B --> C["Create dedicated staging repository"]
  C --> D["Upload components"]
  D --> E["Close staging repository"]
  E --> F{"Staging Ruleset pass?"}
  F -->|No| G["Drop staging repository"]
  F -->|Yes| H{"Release decision"}
  H -->|Promote| I["Build Promotion repository"]
  H -->|Release| J["Release repository"]
  I --> K["Consumer access"]
  J --> K
```

Exact implementation depends on the profile and Maven plugin/Ant tasks:
1. Maven/CI deploys to a staging profile.
2. Nexus creates a temporary staging repository.
3. CI or release manager identifies the repository ID.
4. Close the staging repository to run rules/checks.
5. If failing, drop the repository or retain for investigation.
6. If passing, promote per build promotion profile or release repository.
7. Verify artifacts appear in the target repository.
8. Clean up old staging repositories per lifecycle.

### 3.4. Close, Promote, Release, and Drop

| Action | Meaning in Nexus 2 workflow |
|---|---|
| Open | Candidate is actively receiving deployments |
| Close | Stops accepting content and runs validation/closing checks on the staging repository |
| Promote | Moves closed content to a configured build promotion repository/profile |
| Release | Finalizes publication so consumers use it from the release repository |
| Drop | Discards an unacceptable staging candidate |

Do not equate close with release. Close is the candidate checkpoint; release is the publication action after meeting policy. Promote/release must be restricted to appropriate roles.

### 3.5. Maven Staging Plugin

Nexus Repository 2 Professional includes the Nexus Staging Maven Plugin/Ant Tasks to drive the flow from builds:
- Specify the staging profile.
- Deploy via the staging mechanism instead of deploying directly into the release repository.
- List staging repositories accessible to the user.
- Close, drop, promote, or release staging repositories via goals/tasks.

Documented plugin goals include `rc-list`, `rc-close`, `rc-drop`, `rc-release`, and `rc-promote`. Illustrative examples:

```bash
mvn nexus-staging:rc-list \
  -DserverId=nexus \
  -DnexusUrl=https://nexus2.example.internal/nexus

mvn nexus-staging:rc-close \
  -DserverId=nexus \
  -DnexusUrl=https://nexus2.example.internal/nexus \
  -DstagingRepositoryId=project-1234

mvn nexus-staging:rc-drop \
  -DserverId=nexus \
  -DnexusUrl=https://nexus2.example.internal/nexus \
  -DstagingRepositoryId=project-1234 \
  -DstagingDescription="Rejected by QA"
```

These illustrate workflow recognition, not complete configurations. Obtain plugin versions, `serverId`, profile IDs, and repository IDs from your actual environment. Never put literal passwords in POMs or command lines; configure server credentials in secured Maven `settings.xml`.

The Maven plugin for Nexus Repository 2 staging differs from the Nexus Repository Maven Plugin for Nexus Repository 3. Do not swap plugins merely by changing the URL. [Sonatype Support — Nexus Staging Maven Plugin](https://support.sonatype.com/hc/en-us/articles/213465438-Advantages-of-using-the-Nexus-Staging-Maven-Plugin-and-Ant-Tasks) [Plugin goals](https://github.com/sonatype/nexus-maven-plugins/blob/main/staging/maven-plugin/README.md)

### 3.6. Limitations of the Nexus 2 Model

Sonatype highlights key drawbacks:
- Staging Suite focused primarily on the Maven 2 format.
- Deployment/approval workflows are increasingly managed outside the repository manager.
- Creating a staging repository per build causes repository counts to balloon if housekeeping is weak.
- Once a build is absorbed into the release repository, build identity becomes harder to trace unless metadata is thoroughly stored.

Nexus Repository 2 officially reached sunset on 2025-06-30; the product no longer receives new features or bug fixes past this milestone. For still-running systems, plan upgrades/migrations rather than building long-term new processes on a sunset platform. [Sonatype — Nexus Repository 2 Version Status](https://help.sonatype.com/en/sonatype-nexus-repository-2-version-status.html)

## 4. Nexus Repository 3: Tagging and REST-Based Staging

### 4.1. Stage-Based Hosted Repository Model

Nexus Repository 3 replaces per-build staging repositories with a fixed set of hosted repositories representing lifecycle stages, for example:
- `maven-dev-hosted`
- `maven-uat-hosted`
- `maven-prod-hosted`

Each build is a set of components identified by a tag. CI attaches the same tag to all artifacts belonging to a release candidate; REST APIs use that tag to move the exact component set to the next hosted repository.

Characteristics:
- Relatively fixed set of stage-based hosted repositories.
- Each build/release candidate is identified by a component tag.
- Workflows and approvals are orchestrated externally by CI/CD or release systems.
- Nexus provides REST endpoints to move or delete components/assets matching criteria.
- Custom metadata can be attached to tags/builds.
- Read permissions can be applied per stage so unapproved candidates remain hidden from production consumers.

**Nexus 3 Staging belongs to licensed entitlements** such as Nexus Repository Pro, Pro+, and Nexus Repository Enterprise Sonatype Cloud/Self-Hosted per feature documentation. Verify edition/license and actual APIs before designing pipelines. Do not assume every Nexus Repository Community instance has staging endpoints. [Sonatype — Staging](https://help.sonatype.com/en/staging.html)

### 4.2. Three Building Blocks

| Building block | Purpose |
|---|---|
| Hosted repositories | Store components at each stage; act as source/destination for moves |
| Component tags | Group multiple components/assets into one logical build |
| REST endpoints | Move or delete component sets matching search/tag criteria |

A tag is a build identifier label, e.g., `billing-api-build-1842`. Metadata such as commit SHA, CI job, pipeline run, source branch, or release candidate ID can be attached. Tags do not replace signatures/digests, do not prove trusted source by themselves, and are not permission boundaries.

### 4.3. Nexus 3 Workflow

```mermaid
flowchart TD
  A["CI build"] --> B["Upload to dev/incoming hosted"]
  B --> C["Associate component tag"]
  C --> D["Test / scan / verify"]
  D --> E{"Quality gate"}
  E -->|Fail| F["Delete tagged candidate or quarantine"]
  E -->|Pass| G["REST move to UAT hosted"]
  G --> H["UAT validation"]
  H --> I{"Release approval"}
  I -->|Reject| F
  I -->|Approve| J["REST move to production hosted"]
  J --> K["Production group: read"]
```

Tag name examples:
- `billing-api-build-1842`
- `billing-api-commit-a1b2c3d`
- `release-1.4.2-rc1`

Use a unique, stable tag per candidate and never reuse tags across builds. Tags should be short, meaningful, and unique to prevent confusion; additional metadata helps trace back to the build source.

### 4.4. Stage-Based Repository Configuration

A common architecture pairs one read group per stage with one writable hosted repository for that stage:

| Stage | Consumer read group | Stage write/move hosted | Proxy dependency |
|---|---|---|---|
| Development | maven-dev | maven-dev-hosted | maven-central-proxy |
| Testing/UAT | maven-uat | maven-uat-hosted | maven-central-proxy |
| Production | maven-prod | maven-prod-hosted | maven-central-proxy |

Groups can include later-stage hosted repositories if cross-stage dependencies are required, subject to explicit policy and permissions. Production consumers should not read candidate repositories merely for configuration convenience. One read group endpoint per stage ensures build tools and developers receive the right dependency set.

Stage hosted repositories should share the same Blob Store if possible. When source and destination share a Blob Store, moves may only need database metadata updates; different Blob Stores may require copy/soft-delete, increasing server load and temporary storage. [Sonatype — Staging Concepts](https://help.sonatype.com/en/staging-concepts.html)

### 4.5. Tagging a Build

Create a tag:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_API_USER:$NEXUS_API_PASSWORD" \
  -H "Content-Type: application/json" \
  -X POST \
  "https://nexus3.example.internal/service/rest/v1/tags" \
  -d '{
    "name": "billing-api-build-1842",
    "attributes": {
      "built-by": "ci-release",
      "commit": "FULL_GIT_SHA",
      "pipeline-run": "1842",
      "source-ref": "refs/tags/v1.4.2"
    }
  }'
```

Verify endpoints and payloads against your Nexus instance's API Reference. You can create a tag first and then associate components, or attach tags upon upload if the upload API/integrated tooling supports it. Sonatype recommends automated tagging so artifacts of the same build are grouped consistently.

Associate artifacts using search criteria:

```http
POST /service/rest/v1/tags/associate/{tagName}
```

Do not use overly broad searches. If criteria match artifacts from another build, the tag may pull in unrelated components. Verify the list of tagged components before moving.

## 5. Move and Delete REST APIs in Nexus 3

### 5.1. Move

Endpoint:

```http
POST /service/rest/v1/staging/move/{destinationRepository}
```

Source repository and tag can be selected via query parameters. Example moving all components tagged `billing-api-build-1842` from hosted dev to hosted UAT:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_STAGING_USER:$NEXUS_STAGING_TOKEN" \
  -X POST \
  "https://nexus3.example.internal/service/rest/v1/staging/move/maven-uat-hosted?repository=maven-dev-hosted&tag=billing-api-build-1842"
```

This request mutates repository state; run it only after quality gates and proper approval. The response returns details of moved components. CI should verify:
- HTTP status and response body.
- Correct destination repository.
- Moved component list matches the release manifest.
- No missing or unexpected components.
- Tag/build identity retained for audit.

### 5.2. Deleting Failed Candidates

Endpoint:

```http
POST /service/rest/v1/staging/delete
```

Example deleting a failed tagged candidate within a specific source repository:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_STAGING_USER:$NEXUS_STAGING_TOKEN" \
  -X POST \
  "https://nexus3.example.internal/service/rest/v1/staging/delete?repository=maven-dev-hosted&tag=billing-api-build-1842"
```

Delete has an irreversible effect through that operation itself. Before invoking:
1. Verify repository and tag.
2. Count/list components to be deleted.
3. Check the release manifest and build ID.
4. Save necessary evidence, logs, and digests.
5. Permit only authorized cleanup/release jobs to delete.
6. Use quarantine/preservation if needed for investigation or rollback.

Do not omit the repository query parameter if policy requires limiting scope; never reuse generic tags like `candidate` across multiple builds.

### 5.3. Move Permissions

According to Sonatype's Staging documentation, move requires:
- Source repository: `nx-repository-view-<repo-format>-<repoId>-delete`.
- Destination repository: `nx-repository-view-<repo-format>-<repoId>-add`.

This reflects removing components from the source and adding them to the destination. Grant exact permissions for the specific stage; never grant `nx-admin` solely to move. The delete endpoint and other REST APIs must be permissioned according to your API Reference/version. [Sonatype — Staging](https://help.sonatype.com/en/staging.html)

## 6. Core Differences Between Nexus 2 and Nexus 3

| Criterion | Nexus Repository 2 | Nexus Repository 3 |
|---|---|---|
| Mechanism | Staging Suite | Component tagging + REST staging APIs |
| Staging unit | Per-build temporary staging repository | Tag representing a group of components/build |
| Repository count | Can grow with build count | Fixed set of stage-based hosted repositories |
| Workflow | Many operations inside Nexus UI/profile/ruleset | Orchestrated by CI/CD or release systems |
| Rules/approvals | Staging Ruleset and Nexus 2 workflows | Quality gates/approvals usually external |
| Formats | Focused on Maven 2 | Multiple supported hosted formats |
| Promotion | Build Promotion/release from staging repository | Move components by search/tag between hosted repos |
| Build metadata | Easy to lose build identity when staging repo disappears | Tag/build metadata persists across promotion |
| Automation | Nexus 2 Maven Staging Plugin/Ant Tasks and legacy APIs | REST APIs, CI plugins/integrations suited to Nexus 3 |
| Migration | Dedicated profiles/repositories/rulesets | Must redesign repositories, tags, roles, and pipelines |

Per Sonatype documentation, Nexus 3 staging currently supports Apt, Docker, Helm, Maven, npm, NuGet, PyPI, Raw, and Yum hosted repositories. Move only between repositories with the same version policy; do not move directly from a snapshot repository to a release repository. [Sonatype — Staging](https://help.sonatype.com/en/staging.html)

### 6.1. Build Identity

In Nexus 2, each build has its own staging repository; after promotion, the staging repository disappears/is absorbed by the workflow, making build identity harder to trace unless metadata is stored separately.

In Nexus 3, tags attach to groups of components representing a build. Tags and custom attributes can store CI build ID, commit, source branch, pipeline URL, or release candidate. As components move across stages, build identity remains useful for auditing and traceability.

However, tags do not replace digests, signatures, or provenance. Pipelines must link tags to release manifests and verify the exact component set.

### 6.2. Format Differences

Nexus 2 Staging Suite primarily applied to Maven 2. Nexus 3 staging expands to multiple hosted formats, though not all repository types are supported:
- Staging move only supports hosted repositories listed by Sonatype.
- Destination and source must share the same version policy.
- Docker has limitations when source/destination is a writable member of a Docker group.
- Docker staging move copies layers to the destination without removing layers from the source; do not use move as a Docker space-reclamation mechanism.
- For Docker, pushing directly to the appropriate target repository may be needed rather than moving through a writable group member.

Verify instance version, format, and entitlement before building workflows; do not generalize from Maven to every format.

## 7. What Staging Does Not Do Automatically

Staging does not automatically guarantee:
- Source branches were protected.
- Builds originated from trusted CI runners.
- Approvers are independent from publishers.
- Signatures/provenance are valid.
- Vulnerability/license policies passed.
- Release versions are protected from overwrite across every repository.
- Backups/rollbacks are ready.

CI/CD must execute builds, tests, scans, approvals, and provenance verification. Nexus provides storage isolation, component tags, repository access controls, and transfer endpoints. Release managers determine promotion conditions.

A candidate with a valid tag built from an unauthorized branch must still be rejected. A successful move API response is not proof of artifact safety; compare digests against test/scan results and release evidence.

## 8. Designing Read/Write Permissions per Stage

| Role | Dev group | Dev hosted | UAT group | UAT hosted | Prod group | Prod hosted |
|---|---|---|---|---|---|---|
| Developer | Read | Add per policy | Read if needed | No | No | No |
| CI build | Read | Add | No | No | No | No |
| QA | Read | No | Read | No | No | No |
| Release promoter | Read | Source delete/move | Destination add | Source delete/move | Destination add | Per workflow |
| Production consumer | No | No | No | No | Read | No |
| Nexus admin | Per duty | Per duty | Per duty | Per duty | Per duty | Per duty |

Columns represent logical permissions; create roles with exact privilege IDs on your instance. For moves, the promoter needs delete on source and add on destination. This does not mean production consumers need direct read access on every source repository.

Separate CI writers into dev/incoming; tester readers from the UAT group; release promoters moving only after approval; production consumers reading only from the prod group; and cleanup operators with limited, audited delete rights.

## 9. Housekeeping, Cleanup, and Retention

### Nexus 2

Each build gets its own staging repository; clean up:
- Unused open/closed/promoted repositories.
- Failed candidates requiring evidence retention or policy-based drop.
- Old repositories requiring time- and audit-based retention.
- Configure version-appropriate scheduled cleanup, verifying state and inactivity before deletion.

Do not delete staging repositories still referenced by tests or incidents. Certain Nexus 2 versions provide a scheduled task to drop old staging repositories; configuration depends on the running version. [Sonatype Support — Automatically dropping old staging repositories](https://support.sonatype.com/hc/en-us/articles/213465448-Automatically-dropping-old-staging-repositories)

### Nexus 3

Apply stage-specific cleanup policies:
- Development/candidate: shorter retention, able to delete unreferenced builds after expiry.
- UAT: retain long enough for testing, sign-off, and audit.
- Production: retain per release retention, rollback, and compliance.
- Tags: define retention duration and purge procedures for old tags.
- Blob store: monitor soft deletes/compaction and associated tasks.

Staging moves between repositories do not automatically free all physical space. Especially for Docker, layers can be shared across images/repositories; cleanup policies must be designed specifically.

## 10. Migrating Workflows from Nexus 2 to Nexus 3

There is no one-to-one conversion from Staging Suite to tagging/REST staging. Sonatype clearly states Nexus 3 staging is incompatible with Nexus 2 staging; active in-flight staging repositories in Nexus 2 do not migrate automatically. [Sonatype — Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html)

### 10.1. Current-State Inventory

Document:
- Staging Profiles and related targets/repositories.
- Staging Rulesets and mandatory rules.
- Build Promotion Profiles and destination release repositories.
- Maven plugin/Ant task versions, goals, and parameters.
- CI jobs, credentials, approvals, and notifications.
- Staging repositories still open/closed/promoted.
- Build identities, tags, coordinates, checksums, and retention requirements.

Distinguish rules to retain, rules to replace with CI tests/policies, and obsolete workflows.

### 10.2. Designing the Target Model

1. Create hosted repositories for dev/UAT/prod stages by format.
2. Create read group endpoints for each stage.
3. Identify Blob Stores; consider sharing one store to reduce move overhead.
4. Design a unique tag naming convention per build/release candidate.
5. Define metadata to attach to tags.
6. Create separate roles for uploaders, testers, promoters, and consumers.
7. Integrate move/delete REST APIs into CI/CD.
8. Apply cleanup policies per stage.
9. Verify format/version policies and Docker limitations.
10. Document rollback and audit evidence.

### 10.3. Handling In-Flight Staging Builds

Before cutover:
- Decide whether to release, drop, or retain each in-flight staging repository in Nexus 2.
- If history must be preserved, export/back up metadata and artifact identities per retention policy.
- Do not assume old staging repositories will appear as tags on Nexus 3.
- For builds needing continued testing, publish/associate component tags under the new Nexus 3 workflow.
- Freeze deployments to Nexus 2 during the cutover window and verify consumers switched endpoints.

### 10.4. Pilot and Cutover

Run a pilot for one project:
1. Choose a project with one build and clear dependency scope.
2. Create candidate/UAT/prod hosted and group repositories.
3. Attach tags from the CI build.
4. Move the candidate to UAT.
5. Run tests, scans, and approvals.
6. Move the same tag to prod, comparing component lists and digests.
7. Verify consumers read only the intended group.
8. Test dropping a failing candidate in the lab.
9. Measure timing, storage, and logs.
10. Standardize the runbook before scaling out.

Do not migrate en masse before verifying permissions, version policies, format support, and rollbacks.

## 11. Troubleshooting Staging

| Symptom | Possible cause | What to check |
|---|---|---|
| Nexus 2 does not create staging repo | Wrong profile/target or deployment mismatch | Profile activation, repository targets, logs |
| Close fails | Staging ruleset failed or missing permission | Rule output, component metadata, user role |
| Promote/release rejected | Wrong repository/profile/permission | Build Promotion profile and staging state |
| Too many Nexus 2 staging repositories | No housekeeping | Scheduled tasks, age/state, retention |
| Nexus 3 move returns 403 | Missing delete on source or add on destination | Privileges on both repositories |
| Nexus 3 move finds no components | Wrong tag/source search or tag not associated | Search by tag and repository first |
| Cannot move between snapshot and release | Different version policies | Source/destination policies |
| Docker staging move fails | Writable group member limitation | Source/destination Docker group config |
| Docker source size doesn't shrink after move | Layers copied/shared, not reclaimed | Cleanup policy and unused manifests/images tasks |
| UAT sees missing artifacts | Tag excludes some components or upload incomplete | Release manifest and tagged component list |
| Production reads candidates | Overly broad group members/access policy | Group membership, roles, and direct URLs |
| Tag shared across builds | Non-unique naming or reuse | Tag inventory, CI build ID |
| Missing in-flight builds after migration | No direct conversion | Nexus 2 inventory, republish/tag in Nexus 3 |
| Move API succeeds but deployment fails | Different digest, dependency, or runtime | Release evidence, group URL, artifact readback |

Diagnose in sequence: entitlement/version → repository layout → source/tag selector → source/destination permissions → version policy/format limits → API response → audit/logs → consumer endpoint.

## 12. Lab: Simulating Both Staging Models

### Part A — Nexus 2 Model (Lab/Legacy Environment)

1. Identify the Staging Profile.
2. Check the Staging Ruleset and Build Promotion Profile.
3. Deploy a Maven test build through the profile.
4. Record the staging repository ID.
5. Close the staging repository.
6. Observe rules passing/failing.
7. Promote/release a passing build or drop a failing build.
8. Record state transitions and created repositories.
9. Observe staging repository lifecycle after promotion.
10. Do not run this lab on a sunset production Nexus 2 without change approval.

### Part B — Nexus 3 Model

1. Verify edition/license includes Staging.
2. Create dev/UAT/prod hosted repositories and group read endpoints.
3. Create separate publisher and promoter roles.
4. Upload 2–3 artifacts to dev hosted.
5. Create a unique tag and associate the artifacts.
6. Search by tag and compare the list against the release manifest.
7. Move the tag to UAT via REST API.
8. Test and approve; move the same tag to prod.
9. Verify artifacts from the production group and compare digests.
10. Create a failing candidate in the lab and delete it using the staging delete API after verifying scope.

### Part C — Comparison and Migration

Document which profile/ruleset/repository IDs the old workflow used; which hosted stages/tags/REST endpoints the new workflow uses; which rules move to CI tests/approvals; which permissions change; which formats need custom design; how in-flight staging builds are handled; and rollback, retention, and audit evidence.

### Lab Results Sheet

```text
Nexus 2 version / edition: ________________________________
Nexus 3 version / edition: ________________________________
Staging feature entitlement: ______________________________
Nexus 2 staging profile: __________________________________
Nexus 2 ruleset: __________________________________________
Nexus 2 staging repository ID: ____________________________
Nexus 2 state transitions: ________________________________
Nexus 3 source hosted: ____________________________________
Nexus 3 destination hosted: _______________________________
Build tag: ________________________________________________
Tagged component count: __________________________________
Move API result: __________________________________________
Source/destination version policy: ________________________
Publisher/promoter roles: _________________________________
Digest and component-list verification: ___________________
Docker limitation tested (if applicable): _________________
In-flight migration decision: _____________________________
Cleanup/retention policy: _________________________________
Evidence / owner / review date: ___________________________
```

## 13. Self-Check Questions

1. What problem does staging solve between build and production?
2. What are the main components of Nexus 2's Staging Suite?
3. How do Staging Profiles and Staging Rulesets differ in role?
4. How does close differ from promote/release in Nexus 2?
5. Why can Nexus 2 accumulate hundreds of staging repositories?
6. Which format does Nexus 2 Staging Suite primarily support?
7. What does Nexus 3 use tags to represent?
8. What are the three building blocks of Nexus 3 staging?
9. Why are Nexus 3 staging workflows typically orchestrated by CI/CD?
10. Does tag metadata replace digests/signatures/provenance?
11. What permissions does the move API require on source and destination?
12. Why must source and destination have the same version policy?
13. Which hosted formats are supported by Nexus 3 staging per documentation?
14. Why is staging move unsuitable for a Docker writable group member?
15. Why doesn't moving Docker images automatically reduce source repository storage?
16. Why don't Nexus 2 in-flight staging repositories automatically migrate into Nexus 3 tags?
17. Which items must be inventoried before cutover?
18. How do you prove the promoted component set matches the release manifest?

## 14. Official References

1. [Sonatype — Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html) — differences between Nexus 2/3 staging, migration, and in-flight repositories.
2. [Sonatype — Staging](https://help.sonatype.com/en/staging.html) — entitlement, hosted repositories, tags, REST move/delete, privileges, and format limitations.
3. [Sonatype — Staging Concepts](https://help.sonatype.com/en/staging-concepts.html) — stage-based hosted/group architecture, tags, move API, and CI/CD workflows.
4. [Sonatype — Nexus Repository 2 Help, Staging Suite](https://cdn.download.sonatype.com/repository/downloads-prod-group/2/Sonatype%20Nexus%20Repository%202%20Help.pdf) — profiles, staging repositories, rulesets, uploads, and build promotion in Nexus 2.
5. [Sonatype Support — Nexus Staging Maven Plugin and Ant Tasks](https://support.sonatype.com/hc/en-us/articles/213465438-Advantages-of-using-the-Nexus-Staging-Maven-Plugin-and-Ant-Tasks) — close/promote/release/drop in Nexus 2.
6. [Sonatype — Nexus Repository 2 Version Status](https://help.sonatype.com/en/sonatype-nexus-repository-2-version-status.html) — sunset date and support status of Nexus 2.
7. [Sonatype — Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html) — Maven plugin for deploy/move/delete in Nexus 3 staging.

> **Completion criteria:** learners can explain Nexus 2's Staging Suite and Nexus 3's tag/REST staging; identify appropriate formats/entitlements/version policies; build stage-based hosted/group setups and unique tags; execute moves/deletes with proper permissions, approvals, and digest verification; and produce an inventory, in-flight build disposition decisions, retention policies, and a cutover plan when migrating from Nexus 2.
