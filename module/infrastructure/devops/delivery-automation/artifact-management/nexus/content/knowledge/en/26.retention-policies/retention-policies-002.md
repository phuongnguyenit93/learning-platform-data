# Checking Cleanup Capabilities by Edition and Version

> **Chapter:** Retention Policies. **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage and distribute artifacts across build/release pipelines, including hosted/proxy/group repositories, Maven, npm, Docker registry, retention policies, access control, CI/CD, backup, and troubleshooting.

## 1. Problem: Seeing a Cleanup Menu Does Not Mean Every Feature Is Available

A platform team wants to automatically delete old SNAPSHOTs, packages no longer downloaded, and release versions exceeding the number to retain. In their Nexus instance, administrators see Cleanup Policies but cannot find the option to retain N versions. Another environment has the same policy name but lacks a preview button or does not support a criterion needed for the Docker format.

Cleanup in Nexus depends on multiple conditions simultaneously:

- Edition/license and active entitlements.
- Nexus Repository version and active UI (Classic UI vs. Nexus One UI).
- Data Store (OrientDB, H2, or PostgreSQL).
- Repository format and cleanup criteria supported by that format.
- Repository type (hosted/proxy), tags/manifests, and existing metadata.
- Tasks executing cleanup, cleaning unused assets, and compacting blob stores.

Therefore, before designing a retention policy, build a capability matrix for each instance instead of inferring from a single UI button. This lesson focuses on checking edition/version, distinguishing available criteria, understanding the impact of soft-delete/hard-delete, and validating policies before running in production.

After this lesson, learners will be able to:

1. Determine whether Cleanup Policies are entitled under the edition/license.
2. Check Nexus version, database type, and UI to determine feature availability.
3. Distinguish Component Age, Component Usage, Release Type, Retain Select Versions, and Asset Name Matcher.
4. Identify which formats support each criterion, including differences at the 3.70 and 3.95 milestones.
5. Explain the lifecycle of soft delete, cleanup unused asset blobs, and compact blob store.
6. Use preview, CSVs, and testing to reduce the risk of accidental deletion.
7. Recognize legacy cleanup bug advisories and know when to stop tasks.

Version information in this lesson is cross-referenced against current Sonatype documentation as of November 30, 2026. The specific UI, edition, and release of your instance must be verified prior to deployment.

## 2. Checking Edition/License Before Designing

Current Sonatype documentation lists Cleanup Policies under Nexus Repository Pro, Pro+, Enterprise, and Sonatype Cloud entitlements; Self-Hosted is supported in correspondingly licensed editions. The Cleanup Policies API also specifies it is only available in licensed Nexus Repository entitlements. Therefore, do not assume Nexus Repository Community Edition has full Cleanup Policies simply because the instance has maintenance tasks or some legacy cleanup features.

| Edition/Deployment | Cleanup Policies Capability per Current Docs | What to Verify |
| --- | --- | --- |
| Community Edition (self-hosted) | Not listed in Cleanup Policies entitlement | Check license/feature entitlement; do not assume Pro API/policy UI is available |
| Nexus Repository Pro | Includes Cleanup Policies with a valid license | Check license status and database if using Retain Select Versions |
| Nexus Repository Pro+ | Includes Cleanup Policies | Check license/features by version; Pro+ does not automatically waive per-feature database requirements |
| Nexus Repository Enterprise | Includes Cleanup Policies | Confirm tenant/self-hosted entitlement and operational responsibilities |
| Sonatype Cloud | Includes Cleanup Policies per Cloud entitlement | Some compact blob store operations are managed automatically by Sonatype |

Edition answers whether the instance has the entitlement; edition does not automatically confirm every cleanup criterion is usable. For example, Retain Select Versions also requires Nexus Repository Pro and PostgreSQL. Check the specific prerequisites for each feature.

References:

- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html)
- [Sonatype — Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html)
- [Sonatype — Cleanup Policies API](https://help.sonatype.com/en/cleanup-policies-api.html)

## 3. Building an Inventory of Version, UI, and Database

Before creating policies, compile a record for each Nexus instance:

| Attribute | How to Check | What to Record |
| --- | --- | --- |
| Nexus version/build | System Information/About or instance version endpoint | Full version, build number |
| Edition/license | License Management/Administration and subscription info | Community/Pro/Pro+/Enterprise, license status |
| Deployment | Self-hosted, SAGE, or Sonatype Cloud | Operations owner and feature boundaries |
| UI | Classic UI or Nexus One UI | UI used for configuration |
| Database | Data Store menu, nexus.properties config, and JDBC config | OrientDB/H2/PostgreSQL |
| Repository format | Repositories view | Maven/npm/Docker/Raw/PyPI/... |
| Repository type | Hosted, proxy, or group | Which repository the policy attaches to |
| Blob store | Repository/blob store settings | Blob store and storage backend |
| Retention owner | Catalog/runbook | Approver and operator |

### 3.1. Checking the Database

For Nexus releases with the new Data Store, Sonatype support documentation guides checking the data directory configuration file:

```properties
nexus.datastore.enabled=true
```

When this property is present, the instance uses H2 or PostgreSQL instead of OrientDB. To identify PostgreSQL, check the Nexus store configuration file for a PostgreSQL JDBC URL per Sonatype instructions; if absent, it may be H2. You can confirm via Administration → Repository → Data Store if that menu appears.

Configuration paths may vary by installation/container/volume method. Do not edit these configuration files just to probe the database; only read and cross-reference against documentation for the exact version.

### 3.2. Checking the UI

| Version/UI | What You Need to Know |
| --- | --- |
| Before 3.95 | Lacks new options to assign policies to specific repositories and Retain Select Versions in New UI |
| 3.95 and later, Nexus One UI | Includes new options to apply policies to selected repositories and retain version counts under supported conditions |
| Classic UI | Has the legacy policy creation/preview screen; some newer formats for Retain Select Versions require switching to Nexus One UI |

The 3.95 milestone is a UI/capability milestone for selected repositories and Retain Select Versions with additional formats; it does not mean every format, database, or edition is automatically eligible.

## 4. Feature Matrix: Which Criteria Are Supported by Format?

Cleanup criteria are determined by format. Sonatype documentation lists the main criteria:

| Format | Component Age | Component Usage | Release Type | Retain Select Versions | Asset Name Matcher |
| --- | --- | --- | --- | --- | --- |
| Maven | Yes | Yes | Yes | Yes | Yes |
| Docker | Yes | Yes | No | Yes¹ | Yes |
| npm | Yes | Yes | Yes | Yes² | Yes |
| NuGet | Yes | Yes | Yes | Yes² | Yes |
| PyPI | Yes | Yes | Yes | Yes² | Yes |
| Go | Yes | Yes | Yes | Yes² | Yes |
| Helm | Yes | Yes | Yes | Yes² | Yes |
| APT | Yes | Yes | Yes | Yes² | Yes |
| YUM | Yes | Yes | Yes | Yes² | Yes |
| Raw | Yes | Yes | No | No | Yes |
| OCI | Yes | Yes | Yes | No | No |
| Hugging Face | No | No | No | No | No |
| Bower | Yes³ | Yes³ | No | No | Yes³ |

Table notes:

1. Retain Select Versions for Docker and Maven is supported on Classic UI. Docker cleanup only evaluates tagged manifests.
2. These additional formats were added in 3.95; depending on format, they use Nexus One UI and PostgreSQL.
3. Bower cleanup applies to proxy repositories.

The table above is a selected excerpt illustrating common formats; the complete list and version-specific changes must be checked against the Cleanup Criteria by Format table on Sonatype's documentation site. An unsupported cell cannot be worked around by entering a similar criterion name in a task.

### 4.1. Key Version Milestones

| Milestone | Added Capability | Remaining Prerequisites |
| --- | --- | --- |
| 3.70 | Retain Select Versions for Maven and Docker | Nexus Repository Pro + PostgreSQL |
| 3.95 | Retain Select Versions expanded to npm, APT, PyPI, Go, Helm, NuGet, Pub, RubyGems, Swift, Terraform, YUM | PostgreSQL and Nexus One UI; still requires appropriate edition/license |
| 3.95 | Apply Cleanup Policy to a selected set of repositories in Nexus One UI | Requires using New UI and checking format/repository |

For Maven, version counts are compared by version number and the Releases selection; for Docker, manifest age is used for sorting. Newer formats apply their own normalization rules: npm per SemVer; PyPI per PEP 440; NuGet per NuGet versioning rules; YUM per RPM version comparison; Go/Helm/Terraform per the respective rules published by Sonatype.

Do not compare versions using string sorting in external scripts and assume the result matches Nexus. For instance, lexicographic order may place 10.0.0 before/after 2.0.0 contrary to numeric/semantic ordering.

## 5. Understanding Each Cleanup Criterion

A cleanup policy only selects components satisfying **all** criteria configured in the policy. Adding more conditions narrows the eligible component set using AND logic; multiple policies assigned to the same repository can overlap.

### 5.1. Component Age (Days)

This criterion is based on component age:

- Hosted repository: calculated from when the component was uploaded or updated.
- Proxy repository: calculated from when the component was first downloaded into the cache.

For example, a policy selects only components older than 180 days. This does not mean "nobody has used it in 180 days"; a recently uploaded component with zero downloads can still be selected once it reaches the age threshold.

### 5.2. Component Usage (Days)

This criterion is based on the time since the last download. Components never downloaded use the publish/update timestamp as the baseline.

For example, a policy selects components not downloaded in 90 days. Consider rarely used packages that must remain available for rollbacks, legacy builds, or disaster recovery. Download count is a usage signal, not proof that an artifact is no longer important.

### 5.3. Release Type

Separates pre-releases from official releases. Detection differs by format:

| Format | Documented Pre-Release Detection Example |
| --- | --- |
| Maven | Version contains SNAPSHOT |
| npm | SemVer version with a hyphen for prerelease |
| YUM | RPM header release property contains alpha, beta, rc, pre, prerelease, or snapshot |
| Other formats | Check the format-specific cleanup criteria |

Do not apply a single generic regex across all package formats. Docker tags, Maven versions, and NuGet prereleases have different semantics.

### 5.4. Retain Select Versions

Allows retaining the N most recent versions of each component instead of relying solely on age or download activity. For example, keeping the 10 latest versions of Maven Releases packages. For Docker, the rule uses manifest age; SemVer-style version count comparison is not applied.

Mandatory requirements per Sonatype documentation:

- Nexus Repository Pro.
- PostgreSQL database.
- Format/version supporting the criterion.
- For formats added in 3.95, use Nexus One UI.

If the Number of Versions checkbox does not appear, check all four conditions before concluding the UI is broken.

### 5.5. Asset Name Matcher

This criterion is based on component name, namespace, or repository path. Regex support differs between legacy OrientDB databases and H2/PostgreSQL environments.

**OrientDB:** uses Lucene-style regular expression syntax; not directly compatible with Perl PCRE or Java Pattern. Without wildcards, the expression may need to match the entire name.

**H2/PostgreSQL:** uses Java regular expressions; can match a substring of the component path. When migrating to PostgreSQL, Sonatype recommends adjusting matchers to include a leading slash in the path. Legacy policies may match differently or delete more assets after migration if not reviewed.

Before database migration or regex changes, run tests on representative paths and preview the policy. Do not carry over an OrientDB regex to H2/PostgreSQL without verification.

## 6. Cleanup Lifecycle: Soft Delete vs. Reclaiming Storage

Cleanup does not happen in a single operation:

```mermaid
flowchart TD
    A["Cleanup Policy assigned to repository"] --> B["Preview / review candidates"]
    B --> C["Admin - Cleanup repositories using associated policies"]
    C --> D["Component soft-deleted"]
    D --> E["Admin - Cleanup unused asset blobs"]
    E --> F["Blob marked as unused"]
    F --> G["Admin - Compact blob store"]
    G --> H["Blob hard-deleted / space reclaimed"]
```

### 6.1. Cleanup Repositories Using Associated Policies

This task applies cleanup policies assigned to repositories and soft-deletes qualifying components. Components no longer appear in the UI, but blobs still occupy physical storage. Soft delete provides a recovery window in case of accidental deletion prior to compaction.

Sonatype's documentation notes that the cleanup service task is automatically created by Nexus and re-added upon restart if deleted; there is no need to manually create a duplicate task. By default in current documentation, the cleanup service runs hourly; verify the actual schedule on your instance.

### 6.2. Cleanup Unused Asset Blobs

Format-specific tasks clean up asset blobs no longer used by components after component cleanup. Nexus creates a task per format when a repository of that format is added; by default, these tasks run on a short interval (documented as every 30 minutes). Delay properties exist to avoid soft-deleting files still being uploaded:

```properties
nexus.assetBlobCleanupTask.blobCreatedDelayHour=1
nexus.assetBlobCleanupTask.blobCreatedDelayMinute=60
```

Verify exact property names and units for your version; do not add sample properties to production simply because they appear in documentation. The delay value must be large enough to avoid marking actively uploading or newly created blobs as unused.

### 6.3. Compact Blob Store

The Admin - Compact blob store task frees space by hard-deleting soft-deleted blobs. This is a permanent step: after compaction, component recovery is no longer straightforward.

- Schedule compaction during off-peak hours.
- Run for each blob store needing reclamation.
- Ensure backups are restorable and tested.
- Avoid running compaction simultaneously with conflicting maintenance tasks or migrations.
- In Nexus Cloud, the compact task is managed and scheduled automatically; documentation notes soft-deleted blobs must be at least 3 days old before compaction, after which underlying storage may retain data for up to 45 days before permanent deletion.
- In Nexus Repository 3.80 and later, the compact task includes a Blobs Older Than property to hold soft-deleted blobs for an extra number of days before permanent deletion; default is 0 days.

Do not measure reclaimed space immediately after a policy run. Components may be soft-deleted while blobs remain until unused blob cleanup and compaction finish; object storage may also have its own lifecycle/version retention.

## 7. Preview, CSV, and Pre-Run Controls

Sonatype recommends previewing results before running cleanup in production. Preview indicates which components will be marked for cleanup at the time of the query.

### 7.1. Preview Is Not a Guarantee of the Final Deletion List

Preview is a point-in-time snapshot:

- Newly published components after the preview can change the result set.
- Components downloaded after the preview may no longer satisfy Component Usage.
- Components replaced/updated while waiting for the task may have a different age.
- Counts are approximate; actual results may differ due to concurrent changes.

Documentation states preview has a one-minute timeout to reduce performance impact. With PostgreSQL, you can generate a CSV containing namespace, name, version, and path; generation time depends on repository size. Do not treat preview as a sufficient audit record to replace backups or approvals.

### 7.2. Approval Workflow

Before enabling the task:

1. Confirm edition/license, version, database, UI, and format support.
2. List target repositories for the policy.
3. Verify criteria combined via AND and any other overlapping policies.
4. Generate preview/CSV for each repository.
5. Classify candidates: SNAPSHOT/prerelease, old proxy cache, release packages, legacy/rollback packages.
6. Cross-reference the owner catalog and release support windows.
7. Record the preview, run date, policy version, reviewer, and rationale.
8. Only enable the schedule after data owner approval.

For stable releases, consider retaining N versions and longer support durations. For snapshots or proxy caches, shorter age/usage thresholds may be used while ensuring pipelines can still fetch dependencies when needed.

## 8. API and Permissions for Managing Cleanup Policies

The Cleanup Policies API has been available since Nexus Repository 3.70.0 per current documentation and is only usable under licensed Nexus Repository entitlements. Read access requires nexus:settings.read; policy administration requires the corresponding settings edit permission.

Common endpoints:

```text
GET    /service/rest/v1/cleanup-policies
GET    /service/rest/v1/cleanup-policies/{name}
POST   /service/rest/v1/cleanup-policies
PUT    /service/rest/v1/cleanup-policies/{name}
DELETE /service/rest/v1/cleanup-policies/{name}
```

Assigning a policy to a repository is performed via the Repositories API. Therefore, successfully creating a policy does not mean the policy has been applied to any repository.

Example listing policies:

```bash
curl --fail-with-body --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header "Accept: application/json" \
  "$NEXUS_URL/service/rest/v1/cleanup-policies"
```

Before POST/PUT, retrieve the schema from OpenAPI/Swagger for your exact instance. Do not guess field formats, criteria IDs, or regex syntax from examples of other releases. Do not run DELETE policy in automation without checking which repositories are currently using that policy.

### 8.1. Least Privilege

| Activity | Permissions/Privilege Groups to Check |
| --- | --- |
| Create/edit cleanup policy | Administrator/settings permissions (e.g., nexus:* per docs) |
| Read policy via API | nexus:settings.read |
| Assign policy to repository | Repository admin edit privilege for the format/repository |
| Modify cleanup tasks | nx-tasks-update or nx-tasks-all per Tasks documentation |
| Monitor jobs | Corresponding task/log view permissions on the instance |

Separate the policy creator, repository owner, and deletion approver. Automation should use a dedicated service account; do not grant administrator privileges to a job that only needs to read previews.

## 9. Historical Cleanup Bug Advisory: Checking Database and Version

Sonatype published a Critical Cleanup Policy Bug Advisory regarding an issue that could cause cleanup policies to unintentionally delete binaries in certain deployments using H2 or PostgreSQL. Affected scope requires satisfying **all** conditions simultaneously:

- Nexus Repository versions 3.31.0 through 3.41.0.
- Deployment uses H2 or PostgreSQL (either explicitly migrated or newly installed with that database).
- One or more repositories have a Cleanup Policy assigned.
- The policy uses Component Age or Component Usage criteria.

Sonatype stated the bug was fixed in 3.41.1. The advisory instructs affected instances to disable the Cleanup Service task; if using File/Azure Blob Stores, disable the Compact Blob Store task; if using S3/Azure storage-side lifecycle rules, disable the related rules and preserve existing backup media.

H2/PostgreSQL deployments with cleanup policies must be evaluated against the advisory; do not create new policies or continue running tasks before confirming the version/fix path with Sonatype support documentation. This advisory targets the 3.31.0–3.41.0 range; do not extrapolate that all newer Nexus releases share the same bug. However, every upgrade still requires checking release notes and regression testing before enabling cleanup.

### 9.1. Identification Checklist

1. Record the full Nexus version/build.
2. Identify OrientDB, H2, or PostgreSQL.
3. Inventory repositories with cleanup policies.
4. Inventory policies using Component Age or Component Usage.
5. If the version is within 3.31.0–3.41.0 and DB is H2/PostgreSQL, cross-check all advisory conditions immediately.
6. If affected, follow Sonatype's instructions to disable tasks and preserve backups; do not run compaction on your own to try reclaiming space.
7. After upgrading/fixing, verify backup/restore, policy previews, and tasks before re-enabling.

Reference: [Sonatype — Critical Cleanup Policy Bug Advisory](https://help.sonatype.com/en/critical-cleanup-policy-bug-advisory.html).

## 10. Replication, Migration, and Storage Differences

### 10.1. Content Replication

Cleanup policies only run on the instance where the task executes. Content Replication does not automatically replicate deletions to remote repositories. If you have multiple Nexus instances/remotes, each requires appropriate policies/retention managed independently. Do not assume deletion at the source deletes at the destination or vice versa.

### 10.2. OrientDB to PostgreSQL Migration

When migrating databases, review Asset Name Matchers:

- OrientDB uses Lucene regex syntax.
- H2/PostgreSQL uses Java regex.
- A leading slash in the path may be required for PostgreSQL matchers to match properly.
- Re-preview every policy before enabling cleanup tasks on the new database.

Also confirm that the Retain Select Versions criterion only appears when edition/license, PostgreSQL, version, and UI requirements are met.

### 10.3. Blob Stores and Lifecycle Rules

Nexus has dedicated blob stores for storing component/asset bytes. Do not delete or modify files directly inside a blob store using filesystem/object storage APIs; use supported Nexus tasks/APIs. If using S3/Azure lifecycle rules, avoid letting storage-side rules delete blobs still referenced by Nexus metadata. Align cleanup, compaction, and lifecycle rules to prevent unintended double deletion.

## 11. Decision Matrix Before Enabling a Policy

| Question | If Answer Is No | Action |
| --- | --- | --- |
| Does edition/license include Cleanup Policies? | No entitlement | Stop policy/API design; check feature/contract with Sonatype |
| Does Nexus version support required API/UI? | Older version | Check version docs, plan upgrade |
| Does database meet Retain Select Versions requirements? | Not PostgreSQL | Use other criteria; do not emulate N versions with custom sort scripts |
| Does format support the criterion? | No | Design format-appropriate manual retention or keep as-is |
| Has the regex been previewed on the current database? | Not yet | Do not enable policy; verify syntax and paths |
| Has policy preview been approved by the owner? | Not yet | Do not schedule task |
| Has backup/restore been verified? | Not yet | Postpone hard delete/compaction |
| Do cleanup and compact tasks have non-conflicting schedules? | Not yet | Adjust maintenance windows |
| Have storage-side lifecycle rules been cross-checked? | Not yet | Do not allow simultaneous hard deletions |

## 12. Lab Exercise: Checking Retain Select Versions and Cleanup Across Two Instances

**Lab Context:** Two self-hosted Nexus instances exist:

- Instance A: Nexus Repository Community Edition, OrientDB, one Maven hosted and one Docker hosted.
- Instance B: Nexus Repository Pro, PostgreSQL, Nexus Repository 3.95 or later, Nexus One UI, Maven/npm/Docker hosted.

The goal is to determine which criteria can be used, inspect policy previews, and clarify the difference between soft delete and storage reclamation.

### Execution

1. **Inventory A/B:** record edition/license, version/build, UI, database, repository format/type, and blob store.
2. **Check entitlement:** cross-reference the Cleanup Policies and Edition/Feature Availability pages; confirm whether policies/APIs are included in each instance's license.
3. **Check database:** confirm OrientDB and PostgreSQL via read-only UI/config inspection.
4. **Check Retain Select Versions:** determine that Instance A does not meet entitlement; Instance B satisfies Pro + PostgreSQL + compatible version/UI.
5. **Check formats:** cross-reference Maven/Docker from 3.70 and npm/PyPI/NuGet/Go/Helm/Apt/YUM from 3.95; document supported/unsupported formats.
6. **Create lab policy:** Maven releases policy retaining N versions and an age criterion for test packages.
7. **Assign policy:** apply the policy to the target repository via supported UI or API.
8. **Preview:** generate preview/CSV, save the component/path list, and obtain owner review.
9. **Soft-delete test:** run Cleanup Service in the lab environment; verify components no longer appear while the blob store has not reduced proportionally in size.
10. **Unused blob test:** run the cleanup unused asset blobs task and verify orphan assets are processed.
11. **Compact test:** after having a verified backup, run the compact task on the test blob store; measure before/after usage.
12. **Regex test:** on the PostgreSQL instance, test an Asset Name Matcher with a leading slash and preview results.
13. **Replication test:** confirm cleanup on instance A does not automatically delete components on instance B.
14. **Advisory check:** check for versions 3.31.0–3.41.0 + H2/PostgreSQL + Age/Usage to identify legacy bug scope.
15. **Runbook:** record edition/version/database/format matrix, policy owner, task schedule, backup proof, and rollback/recovery steps.

### Acceptance Sheet

| Code | PASS Condition | Evidence |
| --- | --- | --- |
| RET-VER-01 | Complete edition/license inventory | Screenshot/license record |
| RET-VER-02 | Accurate Nexus version and UI recorded | Version/build + UI name |
| RET-VER-03 | Correct database identified | Data Store/config evidence |
| RET-VER-04 | Retain Select Versions availability matches prerequisites | Feature matrix |
| RET-VER-05 | Format support matrix cross-referenced | Cleanup criteria table |
| RET-VER-06 | Policy applied only to selected repositories | Repository configuration |
| RET-VER-07 | Preview/CSV approved by owner | CSV/report + approval |
| RET-VER-08 | Soft delete distinguished from compaction | Component/blob store evidence |
| RET-VER-09 | Asset Name Matcher suitable for database | Regex tests and preview |
| RET-VER-10 | Historical advisory checked | Version/DB/policy assessment |
| RET-VER-11 | Replication not assumed to sync deletions | Two-instance test |
| RET-VER-12 | Backup/restore and runbook in place before hard delete | Restore evidence + runbook |

**Self-Check Questions:** Are Cleanup Policies a default feature for every edition? Why does Retain Select Versions require PostgreSQL and Pro? How do the 3.70 and 3.95 milestones differ? Why can the same cleanup policy match differently after migrating from OrientDB to PostgreSQL? How do Component Age and Component Usage differ between hosted and proxy? Why is preview not a final guarantee? Does soft delete free storage immediately? What role does compact blob store play? Does cleanup replicate deletions to remotes? Which conditions define the scope of the Critical Cleanup Policy Bug Advisory?

Learners pass when they can decide whether to enable/disable cleanup based on edition, version, database, and format; clearly explain each criterion; preview and approve candidates; verify soft delete/compaction; and prove the deployment is outside the accidental-deletion bug advisory scope before production rollout.

## 13. Official References

- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): editions, policy workflow, preview, soft delete, compaction, cleanup criteria, and format support.
- [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): cleanup service, unused asset blobs, and compact blob store tasks.
- [Sonatype — Cleanup Policies API](https://help.sonatype.com/en/cleanup-policies-api.html): versions, entitlements, and REST API for policy management.
- [Sonatype — Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html): editions and feature availability.
- [Sonatype — Critical Cleanup Policy Bug Advisory](https://help.sonatype.com/en/critical-cleanup-policy-bug-advisory.html): scope of Nexus 3.31.0–3.41.0 using H2/PostgreSQL with Component Age/Usage.
- [Sonatype — Storage Guide](https://help.sonatype.com/en/storage-guide.html): repository, blob store, and storage backend relationships.
