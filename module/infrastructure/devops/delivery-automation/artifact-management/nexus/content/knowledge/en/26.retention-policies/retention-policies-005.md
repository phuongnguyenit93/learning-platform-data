# Previewing Scope When Supported and Checking Before Applying

> **Chapter:** Retention Policies
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Designing and verifying Nexus Cleanup Policy previews before execution on hosted/proxy repositories; understanding limits by version, UI, database, and format; confirming deletion scope, evaluating drift, and deploying safely.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Explain what cleanup policy preview is for and what preview data represents.
2. Determine whether preview is available on your Nexus version, UI, database, and repository format.
3. Inspect policy criteria, repository scope, component/asset samples, and expected flagged counts.
4. Distinguish a preview snapshot from an audit log or execution guarantee.
5. Detect overly broad policies, overlapping conditions, and critical components at risk of cleanup.
6. Apply dry-runs, approvals, small-scope rollouts, and task monitoring.
7. Distinguish soft delete, unused asset cleanup, and blob compaction.
8. Establish before/after evidence and rollback/restore procedures.

**Principle:** only run cleanup once you understand which repositories the policy applies to, how criteria combine, and which components will be flagged. Preview is a point-in-time decision aid; it is not an absolute guarantee of the deletion list when the task executes.

## 2. What Is Cleanup Policy Preview?

Nexus Cleanup Policies identify which components qualify to be marked for removal based on criteria. Administrators create a policy, assign it to hosted or proxy repositories, and the cleanup task evaluates the policy and soft-deletes matching components.

Preview lets you select a repository and view the list of components a policy would target before enabling/running cleanup on that repository. Depending on version/UI/database, results can display directly or export to CSV.

Preview helps answer:

- Does the policy target the intended repository?
- Are the criteria too broad or too narrow?
- Which components/versions currently qualify?
- Are any active releases, dependencies, or packages matching?
- Do counts/paths align with retention goals?
- Do criteria, repository scope, or retention periods need adjustment?

Preview does not replace backups, approvals, or audits. Results may differ when the task runs because repositories continue receiving uploads/downloads between preview and execution.

### 2.1. Distinguishing Preview from Execution

| Activity | Result | Modifies Components? |
| --- | --- | --- |
| Open policy and view criteria | Current policy configuration | No |
| Preview | List/estimate of matching components at query time | No |
| Cleanup task | Marks matching components per policy | Yes, soft delete |
| Cleanup unused asset blobs | Soft-deletes asset blobs no longer referenced by components | Yes |
| Compact blob store | Permanently deletes eligible soft-deleted blobs, reclaims space | Yes, destructive |

Do not collapse the three cleanup tasks into one "delete immediately" concept. Each step has distinct semantics, timing, and recoverability.

## 3. Verifying Preview Capabilities Before Use

Before writing policies, verify the specific instance. UI features and cleanup criteria vary by Nexus version, edition, database, format, and deployment model.

### 3.1. UI and Version

Current Sonatype documentation states:

- In Nexus One UI, preview can display the list of marked components directly inside the policy screen.
- In Classic UI, select a repository under Preview Cleanup Policy Results and use **Generate CSV Report** to produce the component list.
- Options to assign policies directly to selected repositories from the form and **Retain Select Versions** are only available in the New UI of Nexus Repository 3.95 and later per current documentation.

Do not assume every capability of the New UI exists in Classic UI or older Nexus versions. Verify on the actual instance; if preview controls are missing, check version/UI/documentation instead of calling internal endpoints.

### 3.2. Database and Preview Conditions

Cleanup Policies documentation includes a **PostgreSQL Cleanup Preview** section describing component lists by policy and CSVs in Classic UI. Preview behavior, performance, and availability depend on database/version. Record the active database (PostgreSQL, H2, or legacy setup) along with the Nexus build before evaluating previews.

Preview has a one-minute timeout per current Sonatype documentation to limit performance impact. Large repositories may not return the full list within this limit; address this by narrowing scope, examining query performance, and consulting Sonatype Support if needed. Do not treat a timeout or empty CSV as "zero components affected."

### 3.3. Format and Criteria Support

Not all formats share the same cleanup criteria. The Cleanup Policies page provides a criteria-by-format matrix, for example:

| Criterion | Meaning | What to Verify |
| --- | --- | --- |
| Component Age | Component age in repository | How age is calculated and whether format supports it |
| Component Usage | Time since last download or never downloaded | Log/usage tracking and format semantics |
| Release Type | Filter by release/snapshot or corresponding type | Whether format has a release type concept |
| Retain Select Versions | Retain a number of most recent versions | Nexus UI/version, edition/database, and format support |
| Asset Name Matcher | Filter by asset name/pattern | Regex semantics and format |

Only select criteria supported by your instance's UI/API. Do not copy a Maven sample policy to Docker/npm without checking the criteria-by-format table.

### 3.4. Checking Entitlements

Cleanup Policies may depend on edition/features for certain capabilities, such as Retain Select Versions. Confirm Nexus edition/license and the feature matrix before designing retention around Pro features. Administering policies/tasks also requires appropriate privileges.

## 4. Understanding How Criteria Combine

Sonatype documentation states that criteria are combined to exclude only components satisfying **all conditions** declared in the policy. In other words, multiple criteria generally create a narrower match set because a component must satisfy every condition simultaneously.

For example, a policy with:

- Component Age greater than 180 days;
- Component Usage not downloaded in 90 days;
- Asset Name Matcher matching only test files.

A component only matches when it satisfies all applicable conditions. Do not assume criteria combine with OR.

### 4.1. Logic Example

Suppose:

```text
Age >= 180 days
AND
Last downloaded >= 90 days ago (or never downloaded, per criterion semantics)
AND
Asset name matches the configured expression
```

The policy may skip old components that were recently downloaded; this may be the intended behavior if the goal is retaining actively used components.

### 4.2. Multiple Policies on One Repository

Nexus allows assigning multiple cleanup policies to the same repository. Criteria can overlap and target the same components. Therefore, inspect all policies assigned to the repository, not just the policy currently open in preview.

Before applying:

1. List all policies associated with the repository.
2. Inspect the criteria and format of each policy.
3. Identify overlapping components.
4. Review task order/frequency and combined impact.
5. Confirm the new policy does not violate other retention policies.

### 4.3. Hosted and Proxy

Cleanup Policies can be assigned to both hosted and proxy repositories. Goals typically differ:

| Repository | Common Retention Goal | Risks to Check |
| --- | --- | --- |
| Hosted snapshots | Remove old snapshots/temporary builds | Deleting components still used by supported branches |
| Hosted releases | Retain releases per support/rollback/legal policy | Deleting production versions or legal holds |
| Proxy | Remove upstream packages no longer downloaded | Old builds needing cached dependencies no longer on upstream |
| Internal raw | Clean up temporary files by manifest/owner | Deleting evidence, installers, or required backups |

Do not use a single policy for all repositories when lifecycles and retention requirements differ.

## 5. Preparing Before Previewing

### 5.1. Define Retention Goals

State goals explicitly with numbers and conditions:

- How long should snapshots be kept?
- How long must proxy packages remain unused before qualifying for cleanup?
- How many versions or years must releases be kept?
- Which artifacts must be kept for rollback/support windows?
- Are there legal holds or regulatory retentions?
- Which repositories contain packages needed for legacy/offline builds?
- Who is the owner approving exceptions?

Do not write "clean up old components" without defining age, usage, and exempt artifact groups.

### 5.2. Inventory the Repository

Before previewing, record:

| Field | Value |
| --- | --- |
| Repository name | Exact name |
| Format/type | Maven/npm/Docker/raw/... and hosted/proxy |
| Blob store | Blob store name |
| Nexus version/edition | Build and license |
| Database | PostgreSQL/H2/legacy |
| Existing cleanup policies | List of currently assigned policies |
| Component/asset count | Baseline metric |
| Owner/consumers | Using teams and pipelines |
| Backup/restore status | Latest backup and restore test |

### 5.3. Backups and Recoverability

Before the first production cleanup or a broad-scope policy:

1. Create consistent backups matching your deployment architecture.
2. Back up database and blob stores at a matching snapshot/point-in-time.
3. Preserve repository, policy, task, security, and required certificate configurations.
4. Confirm backups completed with checksums/retention.
5. Test restoring into an appropriate recovery environment.
6. Confirm critical components can be browsed/downloaded after restore.

Do not assume having a backup file is sufficient. An untested restore does not prove recoverability.

## 6. Creating a Policy and Running Preview

UI paths vary by version. In Nexus One UI, Cleanup Policies are under Settings → Cleanup Policies; Classic UI typically places them under Settings → Repository → Cleanup Policies.

### 6.1. General Workflow

1. Select Create Cleanup Policy.
2. Enter a unique name, purpose description, and owner.
3. Select the appropriate format.
4. Select release type if supported by format/criteria.
5. Select one or more cleanup criteria with clear semantics.
6. If supported by New UI/version, restrict target repositories directly in the form.
7. Select a specific repository in Preview Cleanup Policy Results.
8. Generate preview/list/CSV if available.
9. Review component samples, counts, paths, and owners before Saving/Applying.

In Classic UI, preview usually requires selecting a repository and clicking Generate CSV Report. In New UI, the list may display directly. Follow guidance for your exact UI; do not assume buttons or schemas are identical.

### 6.2. Creating a Narrow-Scope Policy

Lab policy example for Maven snapshots:

```text
Policy name: maven-snapshot-lab-older-than-60d
Format: Maven
Repository: maven-snapshots-lab
Release type: Snapshot (if offered)
Criteria: Component Age >= 60 days
Owner: build-platform
Purpose: Remove abandoned snapshots from lab only
```

This is an illustrative example. Verify version, release type semantics, and format criteria before use.

### 6.3. Assigning Policies to Repositories

In repository configuration, find the Cleanup section and move the policy from Available to Applied in the UI. Assigning policies requires repository admin edit privileges. Creating policies typically requires admin privileges per Sonatype guidance.

Do not confuse saving a policy with running the task. Creating/assigning a policy only defines criteria; the cleanup task performs the actual soft delete.

## 7. Reading Previews Responsibly

### 7.1. High-Level Review

Once preview produces results, verify:

- Is the selected repository correct?
- Do the policy name and criteria match your latest edit?
- Is the total count reasonable relative to baseline?
- Do component/asset samples belong to the expected group?
- Are any latest versions mistakenly matched?
- Are any packages referenced by production or legacy builds in the list?
- Are any components under legal hold or requiring owner exemption?

### 7.2. Reviewing the CSV

In Classic UI, PostgreSQL CSV previews may include fields such as namespace, name, version, and path. Use these fields to:

1. Group by namespace/project.
2. Locate latest versions or active releases.
3. Compare against dependency manifests/lockfiles.
4. Identify owners and consuming pipelines.
5. Archive the report by run ID, policy, repository, and timestamp.

Do not edit the CSV and feed it back as cleanup input unless an API/task supports that workflow. The CSV is review evidence, not an execution command.

### 7.3. Timeouts and Large Datasets

Preview has a one-minute timeout per current documentation. For large repositories, CSV generation can take significant time; Sonatype documentation publishes estimates for a specific AWS/PostgreSQL configuration, which cannot serve as an SLA for all deployments.

If preview times out:

- Do not conclude the policy matches zero components;
- Check logs/responses to distinguish timeouts from empty results;
- Narrow repository scope or test during an appropriate window;
- Check database/query performance;
- Consult Cleanup Performance Data or Sonatype Support.

Do not increase timeouts or call undocumented internal cleanup endpoints just to force preview to run.

## 8. Preview Is a Snapshot, Not an Audit Guarantee

Sonatype explicitly notes preview is not an audit guarantee. The list of matching components can change between preview time and cleanup execution time.

Causes:

- New components are published after the preview;
- Existing components are downloaded, updating usage timestamps;
- Repository metadata changes;
- Another policy is edited or added;
- The task runs at a different time;
- Concurrent activity occurs from multiple CI jobs/clients.

Therefore:

1. Record the preview timestamp.
2. Save the policy definition/repository scope with the report.
3. Run preview close to execution time.
4. Restrict policy edits during the change window.
5. Notify owners/consumers if cleanup might impact them.
6. Review task logs and audits after execution.
7. Compare actual results with preview and explain discrepancies.

Do not use preview counts as an exact commitment of storage space to be freed.

### 8.1. Drift Example

| Time | Event | Possible Impact |
| --- | --- | --- |
| 09:00 | Preview shows 120 matching components | Baseline snapshot |
| 09:10 | CI publishes 5 more old snapshots matching criteria | Actual matches may increase |
| 09:15 | A build re-downloads 8 components | Usage criteria may change |
| 10:00 | Cleanup task runs | Actual soft-delete count differs from 120 |

This is an illustrative scenario. Actual outcomes depend on criteria, format, and timing.

## 9. Checks Before Apply/Run

### 9.1. Scope Checklist

- [ ] Policy has the correct name, format, and owner.
- [ ] Correct repository selected; not accidentally applied to a group or another repository.
- [ ] All cleanup policies currently assigned to the repository are understood.
- [ ] Criteria combine accurately per AND/format semantics.
- [ ] Preview generated from the exact policy/repository.
- [ ] Component samples align with goals.
- [ ] Latest releases/production dependencies are not mistakenly flagged.
- [ ] Legal holds, rollback windows, and support windows are respected.
- [ ] Never-downloaded components are properly evaluated.
- [ ] Docker tags, manifests, and digests are evaluated per format-specific guidance.

### 9.2. Operational Checklist

- [ ] Backups completed and restore path confirmed.
- [ ] Repository owner reviewed the preview.
- [ ] Security/release owner approved if scope impacts releases.
- [ ] Change window and notifications prepared.
- [ ] Cleanup task schedule/enabled state verified.
- [ ] Blob cleanup and compact tasks understood separately.
- [ ] Monitoring/storage baseline recorded.
- [ ] Method exists to disable/reschedule task if errors occur.
- [ ] Operator assigned to monitor task logs and results.

### 9.3. Decision Record

Record an entry:

```text
Change ID:
Nexus version / edition:
Database / blob store:
Policy name and criteria:
Repository scope:
Preview timestamp:
Preview count:
Sample reviewed by:
Backup reference:
Approver:
Execution window:
Rollback / restore owner:
Decision: APPLY / REVISE / REJECT
```

## 10. Safe Rollout

Do not deploy a new policy across all repositories simultaneously without a baseline.

### 10.1. Phases

1. **Lab:** create a small repository and test criteria.
2. **Canary:** apply to one low-risk hosted/proxy repo with a clear owner.
3. **Observe:** run preview and observe results across at least one relevant usage cycle.
4. **Controlled execution:** enable/run task during a change window.
5. **Expand:** expand repository by repository after actual results look reasonable.
6. **Review:** inspect component counts, storage, consumer build failures, and exceptions.

### 10.2. Task Scheduling Configuration

Cleanup Policies and associated tasks are not necessarily pre-configured for organizational needs. Nexus provides system tasks to run policies and clean unused blobs; default schedules may differ by release/configuration. Verify current schedules in Admin → System → Tasks rather than relying on example schedules in documentation.

The cleanup policy task typically soft-deletes matching components; the cleanup unused asset blobs task handles unreferenced blobs. Compact blob store is a separate storage-reclamation step.

### 10.3. Post-Execution Monitoring

Check:

- Task status and logs;
- Component count before/after;
- Components soft-deleted;
- Errors/warnings by repository/format;
- Consumer/CI download failures;
- Blob store size and compaction duration;
- Storage metrics after compaction completes;
- Whether essential assets/components remain readable.

Do not conclude cleanup failed solely because disk usage did not drop immediately; soft-deleted blobs may still occupy storage prior to compaction.

## 11. Soft Delete, Recovery, and Blob Compaction

### 11.1. Soft Delete

Cleanup Policies mark components for deletion in metadata. Components no longer appear as normal content in the UI, though blobs may remain in storage. This mechanism allows recovery in some scenarios before compaction deletes them permanently.

### 11.2. Cleanup Unused Asset Blobs

This task handles asset blobs no longer needed after components are deleted. The task has a delay/interval to avoid processing ongoing uploads. Maintain the task schedule per guidance for your exact version.

### 11.3. Compact Blob Store

`Admin - Compact blob store` reclaims space by physically deleting eligible soft-deleted blobs. After compaction, recovery via Nexus may no longer be possible; rely on backup/restore if recovery is needed.

Set `Blobs Older Than` if supported by your version and a soft-retention window is needed before hard delete. Check version-specific defaults/property behavior.

### 11.4. Cloud Object Storage

For S3/Azure blob stores, cloud-provider soft delete, lifecycle rules, and garbage collection can interact with Nexus compaction. Check cloud-side lifecycle configurations as well. Do not assume the compact task means bytes are instantly purged from every storage tier.

## 12. Cases Requiring Special Caution

### 12.1. Docker

Docker cleanup involves separate tasks:

- Delete incomplete uploads;
- Cleanup components per policy, which may handle tags/components;
- Delete unused manifests/images or garbage-collect data no longer referenced by tags.

Manifest requests by digest do not include tag references; tasks deleting unreferenced manifests/images can impact images accessed by digest if not carefully evaluated. Review Docker cleanup guidance and inventory deployed digests.

### 12.2. Never-Downloaded Components

The Component Usage criterion may evaluate never-downloaded components from their publish date depending on format/behavior. This group is easily misinterpreted: "no download events" does not prove a package is useless. An artifact might only be used quarterly, in rare releases, or in offline builds.

Before selecting this criterion, cross-reference build cadences, support windows, and dependency inventories.

### 12.3. Replication

A cleanup policy running on the current instance does not necessarily replicate deletions to remote replicated repositories. Each instance/repository requires its own policy and lifecycle review per Content Replication guidance.

### 12.4. Legacy Databases and Historical Advisory

Sonatype previously published a Critical Cleanup Policy Bug Advisory for Nexus Repository 3.31.0–3.41.0 using H2/PostgreSQL with cleanup policies applying Component Age or Component Usage; the advisory states the bug was fixed in 3.41.1.

This is a historical advisory and does not mean current releases share the bug by default. When operating legacy instances, cross-check version/database/criteria against the advisory and upgrade path. Do not run cleanup on a release in the affected range based solely on preview; follow the advisory and Sonatype Support.

## 13. Troubleshooting Preview and Cleanup

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Preview button not visible | Different UI/version/edition | Check One UI/Classic UI docs and version |
| Empty CSV | No matches or preview/encoding bug | Check policy, samples, logs, and release notes |
| Preview timeout | Large repository or slow query | Note timeout, inspect database/performance, scope |
| Preview count differs from cleanup count | Snapshot drift or component usage/updates | Compare timestamps, task logs, and changes |
| Policy does not clean expected components | Wrong repository assignment, format, or criteria | Check repository Cleanup section and criteria support |
| Too many components matched | Policy too broad or AND logic misunderstood | Inspect CSV samples, narrow criteria, do not run |
| Components vanished but space did not drop | Soft deleted, not yet compacted | Check blob cleanup and compact tasks |
| Compaction removed recovery ability | Hard delete completed | Restore from backup if needed |
| Docker pull by digest fails after cleanup | Manifest/layer garbage-collected | Check tags/references and Docker cleanup tasks |
| Replicas still retain components | Local cleanup does not replicate deletions | Configure separate cleanup on other instances |
| 403 creating/assigning policy | Missing admin/repository edit privilege | Verify required permissions |

### 13.1. Asset Matcher Regex and Preview

CSV previews can be affected by URL encoding when regex contains special characters. Sonatype Support documented cases where `+` in an asset matcher was mishandled in CSV preview URLs; release notes 3.88.0–3.88.2 note cleanup preview fixes for special regex characters.

If regex preview behaves unusually:

1. Confirm exact regex and format.
2. Check Nexus version/release notes.
3. Compare UI preview against task/logs in a test environment.
4. Do not modify internal endpoints in production without support guidance.
5. Upgrade to a fixed release or open a support case per process.

### 13.2. Procedure When Actual Scope Is Abnormal

1. Stop/disable subsequent tasks per runbook.
2. Record policy definition, repository, and task logs.
3. Determine whether components were soft-deleted or hard-deleted.
4. Do not run further compaction while investigating.
5. Identify backup/restore points.
6. Recover per Nexus guidance if necessary.
7. Fix policy in lab, generate a new preview, and conduct independent review.
8. Re-enable only after approval and regression testing.

## 14. Hands-On Exercise: Previewing a Cleanup Policy Before Applying

### Lab Prerequisites

- Lab or staging Nexus Repository;
- One Maven hosted/proxy repository containing no production releases;
- Admin privileged to create policies and repository operator privileged to assign policies;
- Test components with varying ages/usages;
- Lab backup/restore point;
- Ability to view task logs and blob store metrics.

### Step A — Create Fixtures

1. Publish a new component.
2. Publish a component older than the planned threshold.
3. Download one old component to update its usage timestamp if the format supports it.
4. Create an unused lab package.
5. Record component coordinates and timestamps in a fixture manifest.

### Step B — Create Policy

1. Select format and lab repository.
2. Choose an appropriate criterion, e.g., Component Age.
3. If using multiple criteria, record combination logic.
4. Set name/description/owner.
5. Do not assign policy to production.

### Step C — Preview

1. Open Cleanup Policies in the lab UI.
2. Select the lab repository under Preview Cleanup Policy Results.
3. Generate preview or CSV if supported by UI.
4. Verify expected old components appear in the list.
5. Verify new/actively used components are not unintentionally matched.
6. Record count, sample, timestamp, and policy version.

### Step D — Test Snapshot Drift

1. After previewing, download one component currently in the list.
2. Add a new component qualifying under the criteria.
3. Generate a second preview.
4. Compare counts/lists and explain differences.
5. Document that preview is a snapshot, not an audit guarantee.

### Step E — Review and Decision

1. Have the repository owner review the list.
2. Cross-reference fixture manifests/lockfiles.
3. Adjust criteria if packages to retain were matched.
4. Confirm backup/restore and approvals.
5. Select APPLY/REVISE/REJECT.

### Step F — Run Cleanup in Lab

1. Assign policy to the lab repository.
2. Run/schedule the cleanup task per procedure.
3. Check task logs and soft-deleted components.
4. Do not run compaction until recoverability is tested.
5. Test recovery per lab procedure if a fixture was mistakenly flagged.
6. Finally, run lab compaction and observe storage reclamation.

### Results Sheet

| Check | Result | Evidence |
| --- | --- | --- |
| Version/UI/database/format support | PASS/FAIL | Version inventory |
| Policy criteria and owner | PASS/FAIL | Policy definition |
| Preview generated | PASS/FAIL/BLOCKED | Preview/CSV reference |
| Component sample reviewed | PASS/FAIL | Review record |
| Snapshot difference understood | PASS/FAIL | Before/after report |
| Backup/restore available | PASS/FAIL | Backup reference |
| Cleanup soft delete | PASS/FAIL | Task log |
| Blob cleanup/compact | PASS/FAIL/NOT RUN | Task/storage metrics |
| Component recovery test | PASS/FAIL | Recovery evidence |

**Passing Criteria:** accurately determine preview availability; read scope or document why unavailable; never confuse timeouts with empty results; review component samples; understand snapshot drift; complete backups/approvals before execution; distinguish soft delete from hard delete.

## 15. Production Checklist Before Applying

- [ ] Nexus version, edition, database, and UI verified.
- [ ] Repository format supports selected criteria.
- [ ] Policy purpose, owner, and retention requirements documented.
- [ ] Repository scope targets proper hosted/proxy repos.
- [ ] All currently assigned cleanup policies reviewed.
- [ ] Criteria combination via AND logic understood.
- [ ] Preview run against the right repository and exact policy revision.
- [ ] Timeout/empty CSV distinguished from zero matches.
- [ ] Preview counts/samples reviewed by owner.
- [ ] Releases, rollbacks, legal holds, and legacy builds checked.
- [ ] Never-downloaded components reviewed separately.
- [ ] Docker digest/tag cleanup reviewed if applicable.
- [ ] Database and blob store backups restorable.
- [ ] Change approval and execution window confirmed.
- [ ] Cleanup task schedule/enabled state verified.
- [ ] Soft delete, unused blob cleanup, and compaction distinguished.
- [ ] Operator assigned to watch task logs, component counts, and storage metrics.
- [ ] Task stop and recovery procedures exist.
- [ ] Policy rolled out via lab/canary before expanding.
- [ ] Actual cleanup results compared against preview snapshot.

## 16. References

Cross-reference Sonatype documentation for your exact Nexus Repository release:

1. [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html): policy creation, criteria, assignment, preview, task flow, and soft/hard delete.
2. [Tasks](https://help.sonatype.com/en/tasks.html): cleanup repositories, unused asset blobs, and task scheduling.
3. [Cleanup Performance Data](https://help.sonatype.com/en/cleanup-performance-data.html): cleanup performance by database/deployment.
4. [Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): retention, usage-based cleanup, and repository hygiene.
5. [Critical Cleanup Policy Bug Advisory](https://help.sonatype.com/en/critical-cleanup-policy-bug-advisory.html): historical cleanup bug in Nexus 3.31.0–3.41.0 with H2/PostgreSQL; fixed in 3.41.1.
6. [Nexus Repository 3.88.0–3.88.2 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-88-0-release-notes.html): cleanup preview fixes for special regex characters and task logging.
7. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): repository configuration and policy fields.
8. [Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): backing up/restoring Nexus deployments.

## 17. Summary

Preview is a vital check before applying a Cleanup Policy, but it is only valuable when supported by your version/UI/database/format and when operators understand the criteria. Conditions typically combine using AND; multiple policies can overlap on the same repository. Inspect component/path lists, check active releases and dependencies, verify repository scope, and retain reports with timestamps.

Preview is a snapshot rather than an audit guarantee: uploads/downloads or policy edits before the task runs can alter actual results. After approval, the cleanup task usually soft-deletes metadata; unused asset cleanup and compact blob store are separate steps to process blobs and reclaim storage. For any production change, ensure verified backups/restores, narrow rollouts, task log monitoring, and stop/recovery procedures. When preview is unavailable or times out, document the limitation and test in lab/with support; never interpret no-result states as zero components affected.
