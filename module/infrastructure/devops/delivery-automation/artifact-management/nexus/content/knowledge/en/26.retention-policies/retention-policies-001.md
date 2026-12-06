# Classifying Data to Retain Long-Term vs. Data Safe to Clean Up

## Lesson Objectives

Nexus Repository stores many types of data with very different values and lifecycles. A deployed production release, a daily snapshot build, an upstream dependency cache, an old Docker image, an SBOM for auditing, and an incomplete upload file should not have the same retention period. If everything is kept indefinitely, the Blob Store and database grow continuously, backup/restore slows down, costs increase, and forgotten components continue to be used by consumers. If cleaned up too early, development teams may lose the ability to rebuild releases, investigate incidents, or meet audit requirements.

A retention policy must classify data by **purpose, criticality, usage level, reproducibility, and legal obligations**. Nexus Cleanup Policies identify which components qualify for cleanup; the cleanup task performs a soft delete, and the compact blob store task is what reclaims physical storage. Policies must be designed alongside the repository lifecycle, backups, access permissions, release processes, and audit requirements.

This lesson belongs to the **Retention Policies** chapter in the Sonatype Nexus Repository operations module for managing and distributing artifacts across build/release pipelines. After this lesson, you will be able to:

- Classify long-term retention data, short-term data, and reproducible caches.
- Distinguish between component, asset, blob, metadata, and cleanup tasks in Nexus.
- Choose Component Age, Component Usage, Release Type, Asset Name Matcher, and Retain Select Versions appropriately for your goals.
- Understand how cleanup conditions are combined and the limitations by format/edition/version.
- Create and assign a Cleanup Policy to hosted/proxy repositories.
- Preview results, evaluate false positives, and roll out in phases.
- Distinguish soft delete from compact blob store and displayed storage capacity.
- Design multi-step Docker cleanup to avoid accidentally deleting images/layers still in use.
- Build a retention matrix by lifecycle, audit, SBOM/provenance, and legal hold.
- Protect releases, rollback candidates, and components actively used by consumers.
- Monitor tasks, Blob Store capacity, database, logs, and troubleshoot issues.
- Establish backup, restore, exception, and periodic retention review processes.

> **Scope:** Sonatype Nexus Repository 3.x, Cleanup Policies, and maintenance tasks. UI, criteria by format, endpoints/APIs, task schedules, and entitlements vary by edition/version. Retention periods in this lesson are examples for policy design, not mandatory durations for every organization. Verify the exact Cleanup Criteria of your Nexus instance before attaching a policy in production. Do not treat a Cleanup Policy as a replacement for backups, legal holds, or vulnerability management processes.

## 1. Retention Is a Lifecycle Decision, Not Just Deleting Old Files

A retention policy answers three questions:

1. **What needs to be kept?** Release artifacts, build candidates, proxy caches, test evidence, SBOMs, signatures, provenance, installers, metadata, or incomplete upload files.
2. **How long and under what conditions?** By version, age, last download, release type, number of most recent versions, audit regulations, or active deployment status.
3. **What happens upon expiration?** Soft delete, quarantine, archive, request approval, compact blobs, or retain permanently.

A single day threshold cannot be used for every repository. Production releases may need to be kept for years; PR builds may only need a few days; unused proxy caches can be cleaned up after a period of inactivity; SBOMs and provenance need to follow the release lifecycle for investigating newly discovered vulnerabilities.

### 1.1. Consequences of Retaining Indefinitely

- The Blob Store grows rapidly and may run out of space.
- The component database and indexes become larger, consuming more resources for search/browse/maintenance.
- Backups take longer, increasing storage and data transfer costs.
- Developers may accidentally install old versions or components with known vulnerabilities.
- Unowned data persists, making classification and auditing difficult.

Sonatype recommends setting cleanup policies for repositories receiving components; balancing ingest rate and cleanup rate, cleaning development faster than production, and using usage/last-download to remove unused proxy components. (https://help.sonatype.com/en/administration-best-practices.html)

### 1.2. Consequences of Cleaning Up Too Early

- Rollback to a previous release fails because artifacts are missing.
- CI cannot reproduce a build because the dependency cache was lost.
- Inability to re-inspect a package deployed months ago.
- Loss of SBOM/provenance/signatures needed for CVE or incident investigations.
- Contractual, legal, or audit evidence is no longer available.
- Another team is still referencing an artifact thought to be unused.

Retention requires an owner and a consumer inventory. Low downloads do not mean low importance: a disaster-recovery installer may not be downloaded for months but must always remain available.

## 2. Understanding Nexus Data Before Setting Policies

Relevant storage concepts:

| Concept | Meaning | Relevance to Retention |
|---|---|---|
| **Repository** | Hosted, proxy, or group endpoint | Where policies are assigned and consumers access artifacts |
| **Component** | Logical package unit, usually with name/version | Cleanup Policies typically mark components |
| **Asset** | Specific file of a component, e.g., JAR/POM/checksum | A single component can have multiple assets |
| **Blob** | Binary content stored in a Blob Store | Continues occupying storage after soft delete |
| **Component metadata** | Coordinate/version/asset and repository information | Managed by the database/metadata store |
| **Tag** | Label attached to a component or build | Useful for lifecycle; must understand tag cleanup semantics |
| **Cleanup Policy** | Rule selecting components eligible for deletion | Does not run automatically unless assigned and executed by a task |
| **Cleanup Task** | Job executing policies or cleaning up blobs | Transitions component/blob state and reclaims storage |

A Maven component may consist of a POM, JAR, checksums, and signatures. A Docker image has a manifest and multiple layers; layers can be shared across multiple tags/images. A Raw repository may store static files without package metadata like Maven. Therefore, the same rule can behave differently depending on the format.

### 2.1. Soft Delete and Hard Delete

Nexus Cleanup Policies typically mark components for deletion (**soft delete**). Components no longer appear as before in the UI, but blob data may still occupy storage. The **Admin - Compact blob store** task processes soft-deleted blobs to physically delete them and reclaim space, depending on the Blob Store/deployment capabilities. (https://help.sonatype.com/en/cleanup-policies.html; https://help.sonatype.com/en/tasks.html)

~~~mermaid
flowchart LR
    Active["Active component"] --> Policy["Cleanup Policy matches"]
    Policy --> Soft["Soft-deleted metadata/blob"]
    Soft --> Recover["Recovery window / validation"]
    Recover --> Compact["Admin - Compact blob store"]
    Compact --> Removed["Blob physically removed"]
~~~

Therefore:

- A decrease in component count does not mean disk usage drops immediately.
- Running a cleanup task does not guarantee immediate free space on the filesystem/object store.
- You must monitor the cleanup task, unused-asset cleanup, and compact task.
- Once compaction completes, recovering a component via standard metadata operations may no longer be possible; you must rely on backup/restore or upstream rebuilds.

### 2.2. A Cleanup Policy Is Not a Schedule

A policy defines **what** gets selected. The repository must have the policy assigned. A task determines **when** it executes. The compact task determines **when** physical blobs are reclaimed. Configuring a policy without assigning it to a repository or having the appropriate task will not achieve your retention goals.

## 3. Classifying Data to Retain Long-Term vs. Safe to Clean Up

An initial retention matrix:

| Data Group | Examples | Suggested Retention | Handling |
|---|---|---|---|
| Production release | Maven release, npm package, installer, deployed Docker image | Per support/audit lifecycle; potentially multiple years | Keep immutable; exclude from broad automated cleanup |
| Release rollback window | Most recent production versions | Retain enough releases/period per SLA | Keep until rollback window expires |
| UAT candidate | Version under test and release candidates | Until promote/reject decision plus audit period | Keep during active testing; drop rejected candidates |
| Development snapshot | Maven SNAPSHOT, nightly package | Short, per build cadence | Clean up old/unused versions |
| Pull-request build | Branch/PR artifacts | A few days or after merge/close | Fast cleanup |
| Proxy cache | Cached upstream dependencies | Based on last use and ability to re-fetch | Clean up unused caches |
| Docker temporary upload | Incomplete uploads | Short via dedicated task | Clean up incomplete uploads |
| Old Docker tag/image | Unreferenced tags | Per tag lifecycle | Clean up tags, then orphan manifests/layers in order |
| SBOM/provenance/signature | Evidence for each release | Same as or longer than the release | Store immutably, restrict delete permissions |
| Test report/build logs | CI evidence | Per audit/security retention | Store in appropriate log/evidence system, linked from release |
| Raw docs/current assets | Runbooks, current static sites | Per documentation lifecycle | Keep approved versions and traceable snapshots |
| Experimental upload files | Test binaries, scratch files | Very short | Clean up by dedicated owner/namespace |

Specific retention periods must be decided with the product owner, security, compliance, support, and platform teams. Before enabling cleanup, list reproducible artifacts, non-reproducible artifacts, and artifacts required to be kept for legal obligations.

### 3.1. Long-Term Retention Does Not Mean Online Repository Placement

An old release can be moved to an archive repository or archive storage with restricted read access. If long-term retention is needed without appearing in the production group, separate it from the primary consumer endpoint. When archiving, preserve the manifest/digest, signature/provenance, and sufficient metadata to identify the artifact.

### 3.2. Distinguishing Retention and Backup

- **Retention** governs which data remains available during normal operations.
- **Backup** creates recovery copies in case of errors, accidental deletion, or system failures.
- **Archive** stores data long-term for retrieval/auditing, typically with infrequent changes.
- **Legal hold** prevents deletion of data related to specific cases/obligations.

Do not replace backups by keeping many versions in the repository; backups do not replace retention policies, and retention does not replace backups.

## 4. Determining Thresholds Based on Usage Data

### 4.1. Based on Build Cadence

If a team builds daily, keeping PR artifacts for a few days may be enough for debugging. If a team releases quarterly, a 30-day cleanup could delete dependencies/components still needed for repeatable builds. Choose a window longer than the typical interval between uses, plus a buffer for holidays, release freezes, and incident investigations.

Examples:

| Usage Cadence | Window to Consider |
|---|---|
| Continuous PR builds | Per PR/merge lifecycle plus debug time |
| Nightly | Keep enough recent nightlies plus investigation window |
| Weekly build | Longer than several build cycles |
| Quarterly release | Longer than one release cycle |
| Disaster-recovery installer | Per DR policy, not solely based on last download |

Sonatype suggests using a last-download window longer than the build cadence and cleaning up proxy components not downloaded for a period such as 30 days in best-practice examples. This is a starting point for testing, not a mandatory default configuration. (https://help.sonatype.com/en/administration-best-practices.html)

### 4.2. Based on Reproducibility

Ask the owner:

- Do the source commit and build toolchain still exist?
- Can upstream dependencies disappear or change content?
- Do license/registry terms allow re-downloading?
- Are signing keys/trust metadata still verifiable?
- Can the artifact be rebuilt bit-for-bit?
- Which environments has the artifact been deployed to?
- Is there a ticket, audit, incident, or support obligation requiring retention?

An easily reproducible artifact is not automatically safe to delete; verify dependencies, owners, and policies first.

### 4.3. Based on Last Download

Components not downloaded for a long time may be unnecessary cache. However, last download is only a proxy for usage. A recovery file or production image may be rarely downloaded yet critical. Combine usage data with release registries, deployment inventories, owners, and legal holds.

## 5. Nexus Cleanup Policy Criteria

Nexus Cleanup Policies have format-specific criteria. Not every format supports every criterion; check the Cleanup Criteria table in the documentation and your instance UI. (https://help.sonatype.com/en/cleanup-policies.html)

### 5.1. Component Age (Days)

Selects components by age:

- For a **hosted repository**, age is based on when the component was uploaded or updated.
- For a **proxy repository**, age is based on when the component was first downloaded into the proxy cache.

Example: a policy selects components older than 180 days. Only apply this when age is a reasonable signal of obsolescence; do not use it alone for production releases.

### 5.2. Component Usage (Days)

Selects components by the time since the last download. If a component has never been downloaded, Nexus uses the publish/update timestamp as the baseline according to the documentation.

This is a useful criterion for proxy caches and repositories with many rarely used artifacts. Set the interval longer than the build/consumer cadence and exclude components that must be kept despite low downloads.

### 5.3. Release Type

Some formats distinguish Releases from Pre-Releases/Snapshots. Detection depends on the format; for example, Maven uses the SNAPSHOT suffix, npm relies on semver prerelease, and Yum relies on release metadata inside the RPM. Do not infer release type with arbitrary string matching when Nexus already has a format-specific parser.

Separate policies can be assigned for prereleases/snapshots and releases; typically prereleases are cleaned up faster, while releases are protected per the support lifecycle.

### 5.4. Asset Name Matcher

Some formats support filtering components by asset name. Use this when cleaning up files matching a specific pattern, though an incorrect regex can match too broadly. Before running:

1. List the asset paths intended to match.
2. Test the regex on sample data.
3. Use preview on a staging repository.
4. Check auxiliary files such as checksums, POMs, signatures, and metadata.
5. Only assign the policy once the owner approves the result set.

### 5.5. Retain Select Versions / Number of Versions

Some versions/editions support retaining the N most recent versions per component. This capability is constrained by edition, PostgreSQL, format, and version. Current documentation notes that Retain Select Versions requires Nexus Repository Pro and PostgreSQL; supported formats and version sorting rules vary.

As of Nexus 3.95, Number of Versions appears in the Nexus One UI for supported cases; check your specific instance's UI/API before using it. The Nexus Repository Cloud release notes dated September 4, 2026 announced a temporary disablement of this option for several formats due to a bug that could mark newer versions for deletion while keeping older ones. Cloud notices do not automatically apply to all Self-Hosted releases; check specific release notes/entitlements and do not enable this feature in production without verification. (https://help.sonatype.com/en/cleanup-policies.html; https://help.sonatype.com/en/2026-nexus-repository-cloud-release-notes.html)

### 5.6. How Are Criteria Combined?

Sonatype documents that criteria within a single Cleanup Policy are combined to delete only components matching **all configured conditions**. Multiple policies can be assigned to a single repository; multiple policies can overlap and select the same component. Therefore, distinguish:

- Multiple criteria in **one policy**: typically an AND condition.
- Multiple policies assigned to **one repository**: each policy can independently select components; the combined result set can be broader.
- Retain N versions policies and matchers can interact; inspect the preview on your exact version.

Do not assume adding another criterion always makes a policy "stronger" in the sense of deleting more. With AND logic, adding a criterion generally narrows the set of matching components.

## 6. Creating a Cleanup Policy Safely

### 6.1. UI Workflow

In Nexus One UI:

1. Open **Settings → Cleanup Policies**.
2. Select **Create Cleanup Policy**.
3. Enter a unique name, description, and appropriate format.
4. If supported by the UI/version, select target repositories and release type.
5. Select at least one cleanup criterion.
6. Configure the number of days/versions/asset matcher per the approved policy.
7. Use Preview Cleanup Policy Results on a test repository.
8. Inspect the list of selected components.
9. Save the policy after owner review.

In Classic UI, Cleanup Policies are typically located under Settings → Repository → Cleanup Policies. Menu names may vary by version. Sonatype states that only users with appropriate admin privileges can create/edit policies; users with repository edit privileges can assign policies to repositories. (https://help.sonatype.com/en/cleanup-policies.html)

### 6.2. Policy Naming and Description

Names should indicate scope and intent:

~~~text
maven-prerelease-14d
npm-proxy-unused-45d
docker-dev-components-30d
raw-pr-preview-7d
release-archive-exempt
~~~

The description should state the owner, repository/format, criteria, window, rationale, and ticket/policy source. Avoid generic names like cleanup-old or delete-everything.

### 6.3. Previewing Before Production

Preview shows which components a policy will mark at the time of the preview. Preview is a snapshot, not a guaranteed audit; data can change if new components are uploaded/downloaded before the task actually runs. Sonatype notes that preview has a timeout limit (one minute in current documentation) to limit performance impact. For large repositories, generating a preview may take time. (https://help.sonatype.com/en/cleanup-policies.html)

Before applying:

- Export CSV/report if supported by the UI.
- Inspect components/versions/namespaces/paths.
- Search for the artifacts in the deployment inventory.
- Compare against the release list and retention matrix.
- Look for SBOM/provenance/signatures sharing the same version.
- Check legal holds/incident holds.
- Have a second owner review for production repositories.

Do not run a preview once and then apply it days later without re-checking.

## 7. Assigning Policies to Repositories and Scheduling Tasks

### 7.1. Assigning Policies

A Cleanup Policy must be assigned to a repository:

1. Open Settings → Repositories.
2. Select a hosted or proxy repository.
3. Go to the Cleanup section.
4. Select a policy with a compatible format.
5. Move the policy to Applied.
6. Save and verify the repository settings.

Sonatype supports assigning Cleanup Policies to both hosted and proxy repositories. A group repository is an aggregation endpoint; policies must be applied to the hosted/proxy members holding the components. Do not assume assigning a policy to a group will clean up all members. (https://help.sonatype.com/en/cleanup-policies.html)

### 7.2. Repository Cleanup Task

The **Admin - Cleanup repositories using their associated policies** task executes the cleanup policies assigned to repositories. According to documentation, the task is automatically managed/created by Nexus; default schedules and rescheduling capabilities vary by version/edition. Check your instance's task list and actual server time before setting an operational schedule. (https://help.sonatype.com/en/tasks.html)

### 7.3. Cleanup Unused Asset Blobs

The **Admin - Cleanup unused asset blobs** task cleans up asset blobs that are no longer needed after components are deleted or metadata changes. This task is separate from repository cleanup; it runs per format and has a delay to avoid deleting newly created blobs during long-running uploads. Check the task/task logs per format. (https://help.sonatype.com/en/tasks.html)

### 7.4. Compact Blob Store

The **Admin - Compact blob store** task is what reclaims physical space for soft-deleted blobs. There is a task for each Blob Store needing reclamation. Schedule during off-peak hours, avoid running multiple heavy tasks concurrently, and monitor runtime, logs, and before/after capacity.

Since Nexus 3.80.0, the compact task includes a **Blobs Older Than** property to retain soft-deleted blobs for a number of days before hard deletion; the default is documented as 0 days. Use a retention delay if recovery procedures require a recovery window, while accounting for storage capacity. (https://help.sonatype.com/en/cleanup-policies.html)

~~~mermaid
flowchart TD
    Assign["Assign Cleanup Policy to hosted/proxy"] --> Schedule["Repository cleanup task"]
    Schedule --> Soft["Components soft-deleted"]
    Soft --> Asset["Cleanup unused asset blobs"]
    Asset --> Compact["Compact blob store per Blob Store"]
    Compact --> Space["Physical storage reclaimed"]
    Soft --> Review["Validate deletion logs / recovery window"]
~~~

## 8. Retention by Format

Each format has a different component model. Design policies per format and test on samples:

| Format | Data Typically Requiring Classification | Cleanup Notes |
|---|---|---|
| Maven | Release, SNAPSHOT, metadata, POM/JAR | Snapshots/prereleases can be cleaned quickly; keep releases needed for rollback |
| npm | Release version, prerelease, tarball | Lockfile/integrity and semver affect consumers |
| PyPI | Wheel, sdist, PEP 440 versions | Do not assume lexical sorting of package versions |
| NuGet | Package ID/version | Review retention per package lifecycle |
| Docker | Tag, manifest, layer, incomplete upload | Requires dedicated Docker task sequence and digest pull checks |
| Raw | ZIP, installer, docs, SBOM, logs | Needs manifest/path/owner; criteria depend on format support |
| Helm | Chart version | Keep charts actively deployed or needed for rollback |
| Apt/Yum | Package version and repository metadata | Metadata/signatures and client caches must remain consistent |

Do not force a single All Formats Cleanup Policy onto every repository when formats have distinct criteria or data has different retention needs. Verify each criterion's capabilities in the UI/API.

### 8.1. Maven

A Maven repository can store releases and SNAPSHOTs. Prereleases/SNAPSHOTs are typically cleaned up faster; deployed releases or those needed for reproducibility must have clear retention. Do not delete critical metadata using direct scripts; use supported cleanup and test a Maven client afterward.

### 8.2. npm, PyPI, and NuGet

SemVer/PEP 440/NuGet versions have distinct comparison rules. When retaining N versions, understand how Nexus normalizes/sorts versions for that format and which versions are running. Do not use simple string sorting to determine "latest versions" and delete the rest.

### 8.3. Raw

Raw repositories typically store static files by path; owners define versions, directories, and manifests themselves. Use staging/preview repositories, build IDs, and clear paths. Do not clean up READMEs/runbooks/SBOMs/provenance merely because files are rarely downloaded; check relationships to releases first.

### 8.4. Docker Requires a Dedicated Strategy

Docker cleanup involves multiple steps:

1. **Docker - Delete incomplete uploads:** soft-deletes incomplete temporary uploads.
2. **Admin - Cleanup repositories using their associated policies:** soft-deletes old components/tags per the Cleanup Policy.
3. **Docker - Delete unused manifests and images:** soft-deletes orphaned manifests/layers no longer referenced by tags.
4. **Admin - Compact blob store:** reclaims soft-deleted blob files for the corresponding Blob Store.

Sonatype warns that pull requests by digest do not reference a tag and may be cleaned up by the unused-manifest/image cleanup task. If deployment manifests pin digests while images no longer have tags, the policy could delete required images. Ensure sufficient tags/references or inventory exist to keep active images; do not run Docker orphan cleanup tasks without controls. (https://help.sonatype.com/en/cleanup-policies.html)

## 9. Building a Retention Matrix by Environment

Sample policy matrix:

| Repository | Data Type | Suggested Criteria | Example Retention | Owner |
|---|---|---|---|---|
| maven-pr | PR snapshot | Age/usage | 7–14 days | Dev team |
| maven-snapshot | SNAPSHOT | Release Type + Age | 30–60 days | Build platform |
| maven-proxy | Upstream cache | Usage | 45–90 days | Platform |
| npm-proxy | npm cache | Usage | Per application cadence | Web platform |
| docker-dev | Old dev tags | Age/usage + Docker tasks | 14–30 days | Container platform |
| raw-incoming | Temporary candidates/reports | Age + owner namespace | 14–30 days | Release engineering |
| maven-prod | Production release | Protected/exception | Per support/audit | Product owner |
| raw-evidence | SBOM/provenance/signatures | Protected/archived | Per audit | Security/compliance |

The durations in the table are starting points only. Do not apply an automated deletion Cleanup Policy to protected/exception rows without verified exclusion/approval mechanisms.

### 9.1. Fast for Development, Strict for Production

- PR/dev: clean up quickly upon merge/close or after the debug window expires.
- UAT: retain during testing, sign-off, and incident investigation.
- Production: retain per rollback window, support lifecycle, and audit.
- Proxy: retain per usage and upstream re-fetch capability; for rate-limited or licensed upstreams, use a dedicated policy.
- Evidence: retain per release lifecycle and security/compliance requirements.

### 9.2. Exception-Based Retention

A component may need to be retained regardless of age/usage because it:

- Is actively deployed in production.
- Is an approved rollback version.
- Is tied to an incident/security investigation.
- Is under a legal hold or audit request.
- Was removed or is no longer distributed upstream.
- Cannot be rebuilt because source/toolchain/license is gone.

Maintain an exception list with owners and expiration dates; do not leave permanent exceptions unreviewed.

## 10. Avoiding Accidental Deletion and Managing Immutable Releases

### 10.1. Cleanup and Redeploy Policies Are Two Different Things

A hosted repository's Deployment Policy controls uploads/redeploys; a Cleanup Policy controls selecting old components for cleanup. A release with Disable redeploy can still be cleaned up if a policy selects it; conversely, cleanup does not prevent producers from overwriting paths if redeploy is allowed.

A release repository needs:

- Disable redeploy or a verified immutability mechanism.
- Publish permissions restricted to release pipelines.
- Delete permissions separated from publishers.
- Retention/exceptions protecting production artifacts.
- Manifests/digests and evidence.
- Auditing for promotions, deletions, and cleanups.

### 10.2. Checking Dependencies and Consumers Before Deleting

Before cleaning up:

1. Search deployment inventories referencing the version/digest.
2. Search build pipelines/lockfiles still resolving the coordinate.
3. Check whether the version is pinned in manifests/release records.
4. Check Docker tags and digest references.
5. Consult the repository/namespace owner.
6. Check incident/legal holds.
7. Only then allow the policy/exception.

Nexus last-download does not fully represent the organization's entire dependency graph; a deployed system might not re-pull an image every day.

## 11. Backup, Restore, and Legal Hold

### 11.1. Backing Up Before Major Cleanups

Before introducing new policies in production, ensure appropriate backups of the database and Blob Store matching your topology/version. Backups must be consistent between metadata and blobs; individual blob files without corresponding metadata can be difficult to restore into valid components.

### 11.2. Testing Restores

A runbook should include:

- RPO/RTO.
- Repository/Blob Store/database scope.
- Encryption, owner, and backup read permissions.
- Restoring into an isolated environment.
- Verifying repository/component browsing.
- Downloading sample artifacts and comparing SHA-256.
- Verifying signatures/provenance.
- Recording unrecovered components/assets.

Do not assume soft-deleted components are recoverable indefinitely. After compaction/hard delete, you need backups or rebuild/upstream sources.

### 11.3. Legal Hold and Audit

If an artifact is tied to a dispute, incident, or compliance obligation, establish a hold in governance processes outside cleanup automation or via a tested exclusion mechanism. Record scope, owner, reason, start/end date, and approver. Confirm via ticket before lifting a hold. Do not simply assign a tag name and assume Cleanup Policy automatically recognizes it as a legal hold.

### 11.4. Replication and Cleanup

Sonatype notes that Cleanup Policies do not replicate deletions to replica repositories via Content Replication; policies run on the local instance, and remote repositories need their own cleanup policies. Therefore, the retention architecture must configure and monitor each instance/region independently rather than assuming primary deletions automatically sync to remotes. (https://help.sonatype.com/en/cleanup-policies.html)

## 12. Monitoring Capacity and Retention Effectiveness

Monitor at a minimum:

| Metric | Meaning |
|---|---|
| Blob Store bytes used/free | Physical capacity / ability to ingest new data |
| Components/assets count | Metadata and number of managed objects |
| Soft-deleted component count | Cleanup results that have not necessarily reclaimed storage |
| Compact task duration/result | Completion of hard delete/reclamation |
| Cleanup task result/failures | Whether policies/tasks ran successfully |
| Growth rate | Ingest rate vs. cleanup rate |
| Repository top consumers | Repos/teams growing rapidly |
| Backup size/duration | Impact on the recovery window |
| Component download/usage pattern | Determines whether caches are still needed |

A successful cleanup policy may reduce component count while Blob Store bytes have not yet decreased because compaction has not run or the object store has its own lifecycle. Interpret the right metrics before adjusting rules.

### 12.1. Calculating Storage Growth Rate

Example:

- Blob Store at start of month: 2.0 TB.
- Blob Store at end of month: 2.4 TB.
- Net growth: 0.4 TB/month.
- Free space: 1.2 TB.

Average growth does not accurately predict release peaks; include buffers for build spikes, Docker layers, backups, compaction tasks, and storage scaling capacity. Use per-repository trends to identify growth sources instead of merely expanding disks.

### 12.2. Inspecting Task Logs

After cleanup:

1. Confirm the task started and finished.
2. Check the number of components selected/deleted.
3. Check unused asset cleanup.
4. Check the compact task for each Blob Store.
5. Compare component counts and blob bytes.
6. Inspect audit/task logs and database/storage errors.
7. Ensure consumer smoke tests still pass.

## 13. REST API and Retention Automation

Nexus provides APIs to manage repositories, components, tasks, and cleanup policies depending on the version. Obtain paths, request bodies, and required privileges from your instance's Swagger/API tab.

Automation can:

1. Read current repositories and cleanup policies.
2. Compare desired retention configuration against actual state.
3. Verify the repository format supports the required criteria.
4. Create/update policies matching the version's schema.
5. Assign policies to the right hosted/proxy repositories.
6. Preview results/read reports.
7. Require approval if selected components or namespaces exceed thresholds.
8. Run or schedule tasks within maintenance windows.
9. Read task status/logs and record audit evidence.
10. Monitor compact tasks separately.

Do not write SQL scripts to delete component metadata/blobs or directly modify blob directories. Use supported REST APIs/UI/tasks. The DELETE component API is destructive; verify the exact component ID, repository, release holds, and approvals before executing.

### 13.1. Example Plan Output

~~~text
Repository: maven-pr
Policy: maven-pr-14d
Criteria:
  - Component Age > 14 days
  - Release Type = PRE-RELEASE
Preview:
  - Components selected: 1,248
  - Releases selected: 0
  - Protected namespaces: 0
Action: WAITING_FOR_APPROVAL
Owner: developer-platform
Ticket: RET-2026-041
~~~

This is an illustration, not a Nexus response schema. Automation should save the preview snapshot and timestamp; preview may differ from execution results because component usage/uploads change between the two points in time.

## 14. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Policy created but no components deleted | Not assigned to repository, criteria do not match, or task has not run | Check applied policies, format, and task |
| Preview selects too many releases | Criteria too broad or incorrect release type/matcher | Stop; export preview, inspect samples, and fix policy |
| Components disappeared but disk usage did not drop | Soft delete only, compact has not run | Check unused asset and compact tasks |
| Disk still high after compact | Blobs still referenced, task failed, object-store lifecycle, or metric delay | Read task logs, blob store metrics, and topology |
| Active release selected | Last-download does not reflect deployments or wrong policy scope | Stop task; exclude from policy, protect release |
| Docker image fails to pull after cleanup | Tag/manifest/layer cleaned up; deployment pinned digest only | Restore from backup/re-push, fix Docker retention |
| Docker disk usage did not drop | Orphan manifest/layer task has not run or layers are shared | Run tasks in proper sequence, check tags/references |
| Cleanup differs across replicas | Policy runs locally only; deletions do not replicate | Configure separate policies on each instance |
| Preview differs from actual count | Snapshot changed before execution time | Save timestamp, re-preview close to apply time |
| Newly uploaded assets deleted | Unused asset task ran while upload was in progress | Check delay minute/hour and task overlap |
| Task runs too long | Large repository, heavy preview/query, overlapping tasks | Run off-peak, partition repos/policies, check DB/storage |
| Retain N kept wrong versions | Format/version sorter/edition/version issue | Disable rule, check release notes, and restore if needed |

### 14.1. Component Count Drops but Blob Store Does Not Shrink

This is usually not an immediate error. Check component soft delete, unused asset cleanup, compact tasks, object storage lifecycles, and blob references. Do not repeatedly run the cleanup policy expecting free disk space if compaction has not completed.

### 14.2. Protected Release Deleted or Targeted

Stop or disable the task if critical artifacts are still at risk. Preserve task logs, preview reports, and policy configs. Identify component ID/path, repository, version, consumers, and backups. Fix scope/criteria, restore if necessary, and re-run preview before resuming.

### 14.3. Retain Select Versions Behaves Unexpectedly

This feature depends on version/edition/database/format. When upgrading Nexus, read the release notes regarding cleanup criteria. For Cloud environments, Sonatype announced on September 4, 2026 a temporary disablement of Number of Versions for several formats due to the risk of mistakenly selecting newer versions for deletion. For Self-Hosted, check the corresponding release notes; do not directly extrapolate Cloud notices. If unverified, use tested age/usage/release criteria or manual retention with approval.

## 15. Hands-On Exercises

### Exercise 1 — Data Classification

A Nexus instance has maven-pr, maven-snapshot, maven-prod, npm-proxy, docker-dev, and raw-evidence. Create a retention matrix including owner, consumer, criticality, cadence, reproducibility, legal hold, and expiry. Explain why maven-prod and raw-evidence do not use a 30-day policy.

### Exercise 2 — Cleanup Policy for PR Builds

Create a policy for prerelease/SNAPSHOT in maven-pr:

1. Select Component Age or Component Usage.
2. Specify a short window matching the PR lifecycle.
3. Preview.
4. Confirm no production releases match.
5. Assign the policy and run in staging.
6. Monitor component count and blob bytes.

### Exercise 3 — Unused Proxy Cache

For maven-central-proxy, select Component Usage. Define a threshold longer than the build cadence and test a package not downloaded within the window. Verify upstream is still available before deciding cache retention.

### Exercise 4 — Docker Cleanup

Create an image with multiple tags and shared layers. Delete test tags via policy, sequentially run incomplete upload, repository cleanup, unused manifests/images, and compact on staging. Verify whether images deployed by tag/digest are retained; pay attention to manifests pulled by digest.

### Exercise 5 — Soft Delete and Compaction

Observe the Blob Store before cleanup, after repository cleanup, and after compaction. Record component count, soft-delete count, blob bytes, and task duration. Explain why disk usage does not necessarily drop immediately after the first step.

### Exercise 6 — Legal Hold and Rollback

Place a release undergoing incident investigation on retention hold per organizational process. Preview a broad policy and demonstrate that the release is excluded from the deletion set. Practice restoring an artifact from backup into an isolated environment, re-downloading it, and comparing SHA-256.

### Exercise 7 — Version Retention Feature

Identify the Nexus version, edition, database, and format. Check whether Number of Versions is supported; read release notes before enabling. Test prerelease/stable versions on staging and verify newer versions are not mistakenly marked.

## 16. Acceptance Checklist

- [ ] Classified production releases, rollbacks, candidates, snapshots, proxy caches, Docker, evidence, and temporary uploads.
- [ ] Each repository has an owner, consumer, purpose, and retention class.
- [ ] Retention matrix approved by product/security/compliance.
- [ ] Last-download is not used as the sole signal for production/DR artifacts.
- [ ] Cleanup Criteria verified by format/version.
- [ ] Component Age differences between hosted and proxy are understood.
- [ ] Component Usage handling of never-downloaded components is verified per documentation.
- [ ] Release Type, Asset Name Matcher, and Retain Select Versions tested separately.
- [ ] Understood that criteria within a policy are combined; multiple policies can overlap.
- [ ] Policy assigned to the proper hosted/proxy repositories; not solely group endpoints.
- [ ] Preview run close to apply time, with report and owner review.
- [ ] No actively deployed/rollback/legal-hold releases mistakenly selected.
- [ ] Repository cleanup task and unused asset cleanup task are monitored.
- [ ] Compact blob store scheduled for each Blob Store needing reclamation.
- [ ] Recovery window configured via Blobs Older Than if supported and needed.
- [ ] Docker tasks configured with all steps; tag/digest/layer references verified.
- [ ] Cleanup/replication managed on each required instance.
- [ ] Database/blob store backed up before major retention changes, with restore tests.
- [ ] Task logs, audit logs, component count, and physical storage monitored.
- [ ] Owners/expirations defined for exceptions and legal holds.
- [ ] No SQL/blob-directory manipulation used to delete data directly.
- [ ] Negative tests performed proving critical releases are retained.

## Official References

1. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): criteria, assign policy, preview, soft-delete, compact blob store, Docker cleanup, and format limitations.
2. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): repository cleanup, unused asset blobs, compact blob store, and maintenance tasks.
3. [Sonatype — Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): retention by component age/last download, development and proxy repository cleanup.
4. [Sonatype — Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): lifecycle, tagging, and cleanup across build stages.
5. [Sonatype — 2026 Nexus Repository Cloud Release Notes](https://help.sonatype.com/en/2026-nexus-repository-cloud-release-notes.html): Number of Versions changes in Cloud on September 4, 2026; must distinguish from Self-Hosted.
6. [Sonatype — How to Restore Nexus Repository Usage](https://www.sonatype.com/hubfs/1-2025_Website-Assets/resource_files/Guide-How-to-Restore-Nexus-Repository-Usage.pdf): handling storage pressure, backups, and cleanup policies.
