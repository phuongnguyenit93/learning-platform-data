# Rehearsal, Finalizing Cutover Timing, Validation, and Rollback Preparation

## 1. Lesson Objectives

Moving Bitbucket to a new platform does not end when the tool reports migration complete. Teams must prove data transferred accurately, access permissions did not expand, developers can clone/push, pull requests and code reviews function, CI/CD picks up the right repositories, and users know when to start working on the new system.

**Migration rehearsal** measures real timings and uncovers defects before production. **Cutover** is the period during which the authoritative data source shifts from Bitbucket Server/Data Center to Bitbucket Cloud. A **Rollback plan** defines stop triggers, how to return to the old source, and how to handle changes made after Cloud starts accepting new data.

This lesson belongs to the **Migration** chapter of the `COLLABORATION_BITBUCKET` module. The focus is moving from Bitbucket Server/Data Center to Bitbucket Cloud using Bitbucket Cloud Migration Assistant (BCMA), though the principles of rehearsal, freeze, verification, and rollback also apply when using the Git importer or mirror/push.

After this lesson, you will be able to:
- Distinguish rehearsal, production migration, cutover, hypercare, and rollback.
- Build a test matrix covering repositories, branches, tags, PRs, users, permissions, LFS, submodules, webhooks, and CI.
- Measure migration duration, determine downtime, and budget production buffers.
- Write a runbook with owners, durations, dependencies, evidence, and stop conditions.
- Define Go/No-Go criteria before opening Cloud to users.
- Schedule announcements, source freeze, backups, and write-permission cutover.
- Perform post-migration verification via Git, Bitbucket UI/API, pipelines, and UAT.
- Distinguish migration failures that can be retried from failures requiring restoration or contacting Atlassian Support.
- Prepare a fallback plan to Data Center when Cloud has not yet accepted new changes.
- Handle scenarios where Cloud already holds new commits, PRs, or configurations post-cutover.
- Maintain a single authoritative system, avoiding split-brain and dual-write.

> **Scope:** This lesson uses a classic migration scenario from Bitbucket Data Center to Bitbucket Cloud via BCMA. The two environments do not stay automatically synced once migration starts; ongoing changes in Data Center do not automatically appear in Cloud. There is no one-click rollback button to undo an entire migration. Clearly define the authoritative source, how changes are preserved, and who holds rollback authority prior to cutover day.

## 2. Concepts in a Platform Cutover

| Phase | Meaning | Required Output |
| --- | --- | --- |
| Rehearsal / test migration | Dry run on a Cloud test workspace or dedicated site | Timings, errors, test evidence, refined runbook |
| UAT | Representative users test daily tasks | Workflow confirmation and noted differences |
| Production migration | Run migration across approved production scope | Repositories and data moved to Cloud |
| Cutover | Freeze source, run final steps, verify, and transition users | Cloud becomes official system of record |
| Hypercare | Enhanced support period after opening Cloud | Rapid error triage, stable user operations |
| Rollback | Halt transition and revert to previous system per runbook | Old source restored as authoritative system |
| Roll-forward | Fix errors on Cloud and continue operating at target | Cloud retained as primary system |

Rehearsal is a pre-production verification activity; it does not replace backups. UAT is real-task testing with users; it is not merely an administrator seeing repositories in Cloud. Rollback is a conditional operational decision; it is not synonymous with clicking Stop in BCMA.

### 2.1. One Authoritative System at Any Point in Time

During cutover, teams must know where the official source is to create commits, open PRs, and modify settings.

```text
Before cutover:
  Bitbucket Data Center = primary write system
  Bitbucket Cloud       = test environment / writes closed

During freeze:
  Data Center            = read-only
  Cloud                  = migrating / validating

After Go-Live:
  Bitbucket Data Center = read-only / retained for reconciliation
  Bitbucket Cloud       = primary write system

If rolling back before Cloud accepts changes:
  Bitbucket Data Center = write permissions restored
  Bitbucket Cloud       = writes locked, kept for investigation
```

Never allow both environments to accept writes concurrently without a designed and controlled sync workflow. If developers push to both sides, the two histories can diverge and no single canonical source of data remains for reconciliation.

## 3. Plan the Rehearsal

### 3.1. Rehearsal Must Mirror Production on Key Aspects

A valuable rehearsal uses:
- Bitbucket Server/Data Center and BCMA versions compatible with production.
- Migration plan configuration, workspace type, and user/group options matching production.
- A representative repository set across size, activity, and structure.
- Network, bandwidth, and access permissions resembling cutover conditions.
- The exact verification, announcement, freeze, and CI/CD cutover procedures.
- The actual owners who will participate in the production migration.

If using a Cloud trial/sandbox, verify whether plans and features differ from the production destination. Do not use a sandbox carrying broader entitlements than production to conclude permission migration will work identically.

### 3.2. Select Representative Repositories

Do not rehearse solely with one small, clean repository. Pick samples with diverse traits:

| Sample Group | Example | Test Objective |
| --- | --- | --- |
| Small repository | Source code with few branches, no LFS | Verify basic migration flow |
| Large repository | Monorepo or deep history | Measure duration, size, timeouts |
| Multi-branch/tag repository | Long-lived release branches and tags | Verify refs and default branch |
| PR-heavy repository | Open, merged, declined PRs | Verify PR history, diffs, comments, tasks |
| Forked repository | Origin and personal/project forks | Verify fork scope, links, and PRs from forks |
| LFS repository | Assets, media, or binaries | Verify LFS objects outside Git data |
| Submodule repository | `.gitmodules` pointing to other repos | Verify URLs and credentials post-migration |
| Sensitive repository | Internal source, managed secrets | Verify visibility, groups, and permissions |
| CI-intensive repository | Many pipelines/builds/deploys | Verify runners, variables, webhooks, and statuses |

Pick at least one repository carrying each critical trait from the inventory. If a data type does not exist at the source, explicitly mark it not applicable rather than omitting it from the test report.

### 3.3. Capture a Pre-Rehearsal Baseline

Record source metrics at a specific point in time:
- Total projects and repositories in scope.
- Branch, tag, and default branch counts per repository.
- Commit SHAs of key releases or milestones.
- PR counts by open, merged, and declined status.
- Comment/task counts and sample PRs with reviewers.
- List of users/groups and effective permissions.
- Git LFS usage, list of LFS pointers, and required objects.
- Submodule paths and URLs.
- Webhooks, merge checks, default reviewers, branch restrictions.
- CI jobs, pipeline variables, deployment environments, and service accounts.
- Jira links, app integrations, and Marketplace apps.
- Repository visibility and project memberships.

The baseline is the before/after comparison anchor. Do not record merely "40 repositories present"; keep the list of slugs, SHAs, PR states, and the permission matrix so discrepancies can be investigated.

### 3.4. Define Rehearsal Objectives

Before starting, pose questions to answer:
1. Can migration finish given current scope and upload bandwidth?
2. How long does the tool run?
3. How long does validating repositories and PRs take?
4. How long does recreating webhooks, merge checks, reviewers, and CI take?
5. How long do users need to sign in and complete UAT?
6. Can the system be switched to read-only or have write permissions restored on schedule?
7. If BCMA fails mid-run, can the team identify partially transferred data?
8. If Cloud has already accepted new changes, how will the team handle it?

Rehearsal should run from preparation through UAT completion, not stop immediately when BCMA reports complete.

## 4. Execute End-to-End Migration Rehearsal

### 4.1. Prepare the Test Workspace

1. Create a dedicated Cloud test workspace; do not test inside the production workspace.
2. Confirm plan and user access matching the production scenario.
3. Prepare Atlassian Administration, domains, and SSO/SCIM if used by the organization.
4. Check user emails, group names, slugs, and project mappings.
5. Install a BCMA version compatible with the source.
6. Check network/outbound access from source to Atlassian.
7. Prepare test users representing admin, developer, reviewer, and read-only user.
8. Record date/time, BCMA version, source version, and migration plan name.

Do not use sensitive production data in a test environment without approval. Pick sanitized representative projects/repositories or apply appropriate masking procedures.

### 4.2. Run Pre-Migration Checks

In BCMA:
1. Connect the source instance to the Cloud workspace.
2. Select sample projects/repositories.
3. Select user/group/permission options per design.
4. Read all warnings and blockers.
5. Save the pre-migration report or record details of each error.
6. Fix blockers and refresh checks.
7. Run only once owners accept remaining warnings.

Do not treat green checkmarks across every item as proof that configurations outside BCMA scope will auto-migrate. Webhooks, merge checks, default reviewers, CI integrations, LFS, and app data require separate testing.

### 4.3. Run Migration and Record Timings

Record milestones:
- Start timestamp.
- Timestamp when BCMA moves each repository or data group.
- End timestamp.
- Wait time spent handling errors.
- Time spent recreating manual configurations.
- Time spent validating Git/PR/permissions.
- UAT duration and remediation time.

BCMA can complete a migration while still returning errors on certain items. Open the Cloud workspace, inspect each repository, and record outcomes. A `complete with errors` state is not a rehearsal passing all acceptance criteria.

### 4.4. Mid-Run Rehearsal Failure

If needing to Stop migration:
- Record the job, completed repositories, and incomplete repositories.
- Save errors, logs, timestamps, and support ZIPs if needed.
- Do not rerun immediately before understanding partial data at the destination.
- Check which repositories already exist in Cloud and whether they have been modified.
- Delete partial repositories only when the runbook confirms safe deletion and no new data needs keeping.
- If source/destination changed or state is unclear, stop and seek guidance from Atlassian Support.

BCMA explicitly notes Stop requires starting migration over in the future; partially migrated data may remain in the Cloud workspace. Repositories unchanged since the previous attempt can proceed without deletion; if modified, resolve conflicts before rerunning.

## 5. Verify Rehearsal Results

### 5.1. Verify Git Repositories

Use a clean machine to clone Cloud repositories:

```bash
git clone <cloud-repository-url>
cd <repository-folder>

# Branches and remote refs
git branch -a
git ls-remote origin

# Tags
git tag --list

# Commit history
git log --oneline --decorate -30

# Compare key commits
git rev-parse <release-tag-or-branch>
```

Compare source and Cloud:
- Correct default branch.
- Required branches exist.
- Tags and release refs carry expected SHAs.
- Commit history is reachable.
- Clone/fetch works via SSH and HTTPS per organizational usage.
- Users without write access cannot push.

If using mirror/import instead of BCMA, metadata scope differs. Do not apply BCMA's PR history criteria to a Git-only import.

### 5.2. Verify Pull Requests

Select representative PRs for:
- Unreviewed open PR.
- Open PR with many reviewers/comments/tasks.
- Merged PR linked to a release commit.
- Declined PR retained for reference.
- PR with large file diffs or generated files.
- PR from a fork if present.

Verify title, description, source/target branch, status, diff, author, reviewers, comments, and tasks according to migration method capabilities. Record display differences, outdated comments, or non-migrated attachments.

### 5.3. Verify Users and Permissions

Test using real accounts belonging to each role:
- Workspace/repository administrator.
- Project administrator.
- Developer with Write access.
- Reviewer with Read access only.
- User in a group synced via IdP/SCIM.
- Service account or bot.

Perform:
- Sign in and access authorized repositories.
- Access unauthorized repositories and confirm denial.
- Clone/pull under Read access.
- Test push in a test repository under Write access.
- Open PR, review, comment, and merge per rights.
- Inspect group memberships and effective permissions.

Do not verify permissions solely from a group list. Effective permissions can stem from workspace, project, repository, or other groups; test real actions using representative accounts.

### 5.4. Verify Integrations and Configuration

- Recreate webhooks and verify delivery responses.
- Configure default reviewers and branch restrictions.
- Configure merge checks; test a rule-violating PR to verify merge is blocked.
- Connect Jira and verify commit/branch/PR associations.
- Update CI credentials, SSH keys, and repository URLs.
- Run build/test/deploy pipelines on a test branch.
- Verify artifacts, caches, deployment environments, and environment permissions.
- Reinstall Marketplace apps with Cloud equivalents and verify app data.
- Verify Git LFS objects and recursive submodule clones.
- Verify audit logs, SSO, SCIM, and offboarding procedures.

### 5.5. Verify Daily Operations via UAT

Invite representatives from each team to execute real tasks:
1. Clone the new repository.
2. Create a branch and push commits.
3. Create a pull request.
4. Request reviewers and receive reviews.
5. Add comments/tasks and resolve tasks.
6. Run CI and read build results.
7. Update code after review and push new commits.
8. Merge per merge checks.
9. View commits/PRs linked to Jira issues.
10. Create a release tag or run a test deployment if in scope.

Record tester, steps taken, expected outcome, actual outcome, screenshot/log evidence, and severity. UAT should include both power users and infrequent users to catch issues with UI, URLs, permissions, and onboarding documentation.

## 6. Build a Test Matrix and Acceptance Criteria

### 6.1. Test Matrix

| ID | Category | Scenario | Expected Outcome | Evidence |
| --- | --- | --- | --- | --- |
| GIT-01 | Git | Clone sample repository | Clone finishes, checks out right default branch | Clone log, SHA |
| GIT-02 | Git | Compare branches/tags | Key refs match baseline | `git ls-remote`, tag list |
| GIT-03 | Git | Fetch old release commit | Historical commit readable | Commit SHA |
| GIT-04 | Git | Read user tries pushing | Push denied | Terminal output |
| PR-01 | PR | Open sample PR | Title, description, branches, and status accurate | PR URL |
| PR-02 | PR | Review/comment/task | Reviewers, comments, and tasks display per scope | PR screenshot |
| PR-03 | PR | Merge PR | Merge policy enforced | Merge result |
| IAM-01 | IAM | Developer signs in | Accesses right repositories | User/test record |
| IAM-02 | IAM | Out-of-scope user accesses repo | Denied | Access denied |
| IAM-03 | IAM | Read user tries pushing | Cannot write | Git error |
| LFS-01 | LFS | Clone LFS file | Real binary downloaded, not pointer only | File hash/size |
| SUB-01 | Submodule | Recursive clone | Submodule URL and credential work | Clone log |
| CI-01 | CI | Run build/test | Pipeline succeeds | Build URL |
| CI-02 | CI | Push branch/PR | Triggers expected event, no duplicate runs | Pipeline history |
| WEB-01 | Webhook | Send test event | Endpoint receives and responds cleanly | Delivery log |
| SEC-01 | Security | Check secrets | No tokens/keys leaked in logs/repos | Security scan |
| JIRA-01 | Integration | Open issue with commit key | Development panel shows accurate data | Jira issue URL |
| OPS-01 | Operations | Test source freeze | Regular users cannot push/merge | Permission diff, push denied |
| OPS-02 | Operations | Restore source permissions | Permissions revert to baseline | Permission diff |
| DR-01 | Recovery | Run tabletop rollback | Team knows triggers, owners, steps, and data handling | Exercise record |

### 6.2. Rehearsal Acceptance Criteria

Set concrete criteria before running. Example:
- 100% of repositories in test scope identified with clear status.
- 100% of default branches and key release refs match baseline.
- Zero data loss errors in repositories or PRs marked critical.
- Roles access exact intended scope; zero unintended write rights.
- Git LFS and submodules fetch real contents.
- Critical pipelines and webhooks function.
- Mandatory merge checks are enforced.
- UAT has zero unresolved P0/P1 defects.
- Rehearsal and cutover duration fit within approved downtime window.
- Backup and rollback rehearsal have completion evidence.

These are sample acceptance criteria. System owners must tailor them to RTO, RPO, repository count, and service criticality. Do not let a high overall pass rate mask one critical repository failing.

### 6.3. Defect Classification

| Severity | Example | Decision |
| --- | --- | --- |
| P0 – Critical | Data loss, sensitive access exposure, source and Cloud both receiving uncontrolled writes | No-Go, stop cutover |
| P1 – High | Cannot clone/push, critical PR inaccessible, release CI fails to run | No-Go until fixed or owner-approved mitigation exists |
| P2 – Medium | Non-critical webhook error, minor metadata display differences | Acceptable with owner, workaround, and deadline |
| P3 – Low | UI differences, bookmarks, or onboarding docs | Log and fix during hypercare |

A P2/P3 defect is not automatically waived. Business owners must confirm impact and accept risk in writing.

## 7. Measure Duration and Define the Cutover Window

### 7.1. Calculate Total Time, Not Just BCMA Runtime

Actual total downtime may comprise:

```text
Total cutover window =
  announcement and change lock
  + backup / backup verification
  + final source checks
  + production migration run
  + post-migration manual configuration
  + data and permission verification
  + quick UAT / smoke tests
  + updating remote URLs and CI
  + error troubleshooting buffer
  + Go/No-Go decision
```

If BCMA runs for 90 minutes, yet recreating webhooks, merge checks, and verifying CI adds 3 hours, the cutover window must reflect the full 4.5 hours plus buffer.

### 7.2. Use Rehearsal to Estimate

Record timings per repository class:
- Small repositories.
- Medium repositories.
- Large repositories.
- Repositories with LFS.
- Fork hierarchies.
- PR-heavy repositories.

Do not extrapolate linearly by multiplying one repository's duration by repository count. Migration can be impacted by upload bandwidth, API throttling, concurrency, PR count, and source workload. BCMA may need to run sequentially, and Atlassian recommends running only one migration at a time.

### 7.3. Select Timing

Choose a window with:
- Minimal developer and CI job activity.
- Full availability of admin, network, identity, CI/CD, and business owners.
- Time for post-migration UAT.
- Sustained support/on-call coverage during hypercare.
- No overlap with major releases, financial freezes, or business peak periods.

If the window lacks time to run migration, verify, and decide, reschedule. Never trim validation just to meet an announced timestamp.

### 7.4. Buffers and Stop Points

The runbook should specify:
- Expected duration per step.
- Maximum allowed duration per step.
- Milestone requiring a Go/No-Go decision.
- Troubleshooting buffer.
- Latest point where rollback remains feasible within RTO.
- Authority empowered to extend freeze or abort cutover.

Set explicit deadlines per step to prevent leaving the source frozen indefinitely while nobody decides.

## 8. Prepare the Production Runbook

The runbook is the primary operational document during cutover. Every step must list an owner, verifier, duration, dependencies, actions, expected outcome, and failure fallback.

### 8.1. Roles

| Role | Responsibilities |
| --- | --- |
| Migration lead | Coordinates timeline, chairs Go/No-Go, makes stop decisions within authority |
| Bitbucket DC admin | Backups, freeze, BCMA, source permissions, and logs |
| Cloud admin | Workspace, users/groups, repository permissions, merge checks |
| Git owner | Reconciles branches/tags/commits, LFS, and submodules |
| CI/CD owner | Credentials, webhooks, pipelines, runners, and deployments |
| Identity/security owner | SSO/SCIM, group mappings, secrets, and audits |
| Business owner | Business risk acceptance, UAT, and cutover approval |
| Communications lead | Freeze notices, new URLs, status updates, and instructions |
| Incident commander | Coordinates rollback/roll-forward if incidents occur |

One person may wear multiple hats in smaller organizations, but each task needs one clear owner.

### 8.2. Required Runbook Contents

- Migration scope and source/destination URLs.
- Project/repository list and owners.
- Bitbucket/BCMA versions.
- Baseline and pre-migration report.
- Backup locations, timestamps, and verifiers.
- Start/end timestamps per step.
- Commands and actions to execute.
- Freeze/unfreeze procedures.
- Go/No-Go criteria.
- List of tests and evidence to collect.
- Sequence to enable integrations, CI, and webhooks.
- Rollback triggers, owners, and steps.
- Support contacts and escalation paths.
- User communications and hypercare roster.

### 8.3. Sample Runbook Rows

| Order | Step | Owner | Dependency | Estimated Duration | Evidence |
| ---: | --- | --- | --- | --- | --- |
| 1 | Send maintenance notice | Communications | Approved schedule | 10 min | Announcement URL |
| 2 | Confirm source backup | DC admin | Backup completed | 15 min | Backup ID/checksum |
| 3 | Freeze source writes | DC admin | Users notified | 20 min | Permission diff, push denied |
| 4 | Run BCMA production plan | Migration lead/DC admin | Preflight pass | Per rehearsal | BCMA job report |
| 5 | Verify Git and PRs | Git owner | Migration complete | Per test matrix | SHA/PR evidence |
| 6 | Configure permissions/integrations | Cloud/CI/security | Data available | Per rehearsal | Access/pipeline logs |
| 7 | Smoke tests and quick UAT | Test owners | Config complete | Per rehearsal | Test results |
| 8 | Go/No-Go | Business owner/lead | All evidence | 15 min | Decision record |
| 9 | Publish Cloud URLs | Communications | Go decision | 10 min | Announcement |
| 10 | Begin hypercare | All owners | Cloud live | Per schedule | Incident channel |

Durations above are examples for populating a runbook. Replace them with measurements from rehearsal rather than using this table as a universal commitment.

## 9. Prepare Freeze and Backups Before Cutover

### 9.1. Announce Freeze

Notify in advance:
- Developers and reviewers.
- Repository/project admins.
- CI/CD owners and service accounts.
- Security/identity teams.
- Jira/Confluence admins if integrated.
- Product owners and release managers.
- Helpdesk/on-call.

Specify:
- Freeze start and end date/time.
- Locked actions: pushes, merges, repo creation, permission edits, webhook/config changes.
- How to handle unpushed commits.
- Status page/URL during migration.
- Incident reporting channel.
- When work is permitted to resume on Cloud.

### 9.2. Freeze Changes and Back Up

Before production migration:
1. Ask developers to push remaining work.
2. Record active branches/PRs.
3. Pause CI jobs that can push tags, update branches, or modify repositories.
4. Pause bots/automation writing to source.
5. Take consistent backups of Bitbucket home/shared home and database per documentation for your running version.
6. If using Mesh, include each Mesh node's home per backup strategy.
7. Verify backup job success, size, and restorability.
8. Save snapshot metadata, logs, and permission inventory.
9. Confirm who holds authority to restore backups and estimated restore duration.

Do not merely save backup files and assume they can restore. Have integrity-check evidence and a prior restore test in staging.

### 9.3. Set Bitbucket Data Center to Read-Only

Bitbucket Data Center manages permissions across multiple layers: global, project, and repository. Project permissions can inherit down to repositories; repository permissions can add or adjust rights. For cutover, inspect both direct grants and group grants.

A controlled freeze procedure:

1. Export or record the current global/project/repository permission matrix.
2. Retain a small group of operational admins capable of running migration.
3. Remove Write/Admin rights from regular users/groups at project and repository levels per approved list.
4. Check permissions inherited from projects and groups synced from LDAP/IdP.
5. Pause service accounts, bots, CI jobs, and automation able to push/merge.
6. Check SSH/HTTP credentials and write paths from external systems.
7. Use a regular developer account to test push and merge; confirm writes are denied.
8. Use a Read account to confirm clone/fetch still works if workflows require user lookups.
9. Record the freeze timestamp and verifier.

Read permission in Bitbucket Data Center permits browse/clone/pull and reading/commenting on PRs; it does not allow pushing or merging. Write and Admin grant push/merge, so inspect both permission levels. Do not assume changing one repository permission removes Write inherited from the project.

Do not edit the database or repository filesystem directly to force read-only. If using maintenance mode, reverse proxy, or firewall rules to block writes, test beforehand and preserve necessary admin access.

### 9.4. Verify Freeze Effectiveness

Run at least three tests:
- A developer user cannot push commits.
- A developer user cannot merge PRs.
- A service account/CI cannot write to source.

Also check repository creation, tag pushes, and release-creating automation. A "under maintenance" banner does not stop Git clients or bots from writing data; verify actual enforcement.

### 9.5. Preserve Pre-Freeze Evidence

Record:
- Timestamp of last accepted commit at source.
- Default branch SHAs per repository.
- Branch/tag refs.
- Open PRs.
- Permission export.
- Webhook endpoints and states.
- Running or queued CI pipeline runs.
- LFS usage and key object lists.

This data supports comparison upon migration completion or during fallback.

## 10. Finalize Go/No-Go Before Production Run

### 10.1. Go Conditions

Authorize production run only when:
- End-to-end rehearsal is complete with documentation.
- Representative team UAT passed.
- BCMA version and source version are compatible.
- Pre-migration blockers are resolved.
- Remaining warnings have accepting owners and workarounds.
- Repository inventory and migration scope are approved.
- Cloud workspace/plan/users/groups are ready.
- Source backups are verified.
- Freeze plan and rollback plan have been rehearsed.
- Cutover window holds enough time per rehearsal plus buffer.
- All required owners/on-call personnel are present.
- No major releases or conflicting changes clash with the schedule.

### 10.2. No-Go Conditions

Halt before production migration if:
- Backups failed or restorability is unproven.
- A critical repository failed to migrate in rehearsal.
- Permissions risk granting unintended access.
- Critical LFS objects or submodules lack a plan.
- CI/CD cannot reach target repositories.
- UAT still has P0/P1 defects.
- Insufficient time remains for post-migration checks.
- No rollback decision owner is designated.
- No verified way exists to lock source writes and confirm freeze.
- Destination contains conflicting data or lacks partial-migration handling.

### 10.3. Record the Decision

The Go/No-Go decision must capture:
- Date and time.
- Attendees.
- Migration scope.
- Remaining blockers/warnings.
- Backup reference.
- Rollback owner.
- Next decision checkpoint.
- Signatures/approvals of business owner and migration lead.

Do not proceed to production merely because it was scheduled. If a critical dependency fails, reschedule cutover and keep source operating normally.

## 11. Execute Production Cutover

### 11.1. Before Freeze Hour

- Re-announce maintenance timing.
- Confirm all developers pushed changes.
- Check source and Cloud workspace.
- Confirm latest backups.
- Confirm saved BCMA plan matches workspace and scope.
- Prepare owner roster and incident channel.
- Confirm no other migration job is running.

### 11.2. Start Cutover

1. Send freeze announcement.
2. Stop or drain CI jobs capable of writing.
3. Apply permission freeze in Data Center.
4. Test push/merge with regular and service accounts.
5. Record final commit SHAs at source.
6. Confirm backups and rollback owner.
7. Re-verify migration plan, project/repository scope, and warnings.
8. Run BCMA production migration.
9. Monitor each repository, status, logs, and error details.
10. Do not run a second BCMA migration concurrently.
11. Once the job finishes, open the Cloud workspace and verify data.
12. Configure missing permissions, branch rules, webhooks, merge checks, Jira, CI/CD, and integrations.
13. Run smoke tests and quick UAT.
14. Hold final Go/No-Go before opening Cloud to all users.

### 11.3. Migration Statuses

| Outcome | Action |
| --- | --- |
| Success | Still must verify Git, PRs, permissions, and integrations |
| Success with errors | Open Cloud workspace, inspect each item, log errors, and resolve/contact Support before opening |
| Failed | Keep source frozen or revert per rollback decision; save report/ZIP and contact Support as needed |
| Stopped | Identify partial repositories, inspect destination before rerunning |

Do not use job status as the sole acceptance criterion. A repository may migrate cleanly while lacking out-of-scope data or un-recreated integration settings.

### 11.4. Go-Live

Only after a Go decision:
- Allow users to sign in to Cloud.
- Grant permissions by group and repository.
- Update remote URLs and publish new clone instructions.
- Enable pipelines/webhooks in the tested sequence.
- Monitor first pushes, PRs, builds, and deployments.
- Announce Cloud as the official write system.
- Keep Data Center read-only during the defined rollback window.
- Never reopen write access in Data Center while Cloud is the primary source.

## 12. Post-Migration Verification and Hypercare

### 12.1. Smoke Tests

Run immediately after configuration completes:
- Clone a critical repository.
- Fetch branches/tags.
- Push a test branch per permissions.
- Open a PR and run reviewer flow.
- Verify merge checks.
- Run a CI pipeline.
- Verify webhook delivery.
- Verify Jira links.
- Clone an LFS repository.
- Clone a submodule repository.
- Verify a Read user cannot push.
- Verify an admin can manage repositories and permissions.

### 12.2. Monitor Signals

During hypercare, monitor:
- Clone/fetch/push latency and failure rates.
- PR creation, review, and merge errors.
- Permission denied or unauthorized access events.
- Pipeline failures, runner availability, and artifact uploads.
- Webhook delivery errors.
- LFS download/upload failures.
- Jira integration failures.
- User logins, SSO/SCIM provisioning.
- Support tickets and feedback across teams.
- Any unexpected changes on the old source.

### 12.3. Hypercare Roster

| Role | Support Coverage | Scope |
| --- | --- | --- |
| Bitbucket admin | Migration window + day 1 | Repos, permissions, PRs |
| CI/CD owner | Migration window + day 1 | Pipelines, runners, webhooks |
| Identity/security | Per on-call schedule | SSO, SCIM, access, audit |
| Developer representative | Per UAT schedule | Clone, branch, push, review |
| Business owner | Decision points | Go/No-Go and issue triage priority |

Define error reporting channels and response SLAs. Bugs blocking releases or granting users unintended permissions must take higher priority than minor UI issues.

## 13. Design the Rollback Plan

### 13.1. Rollback Is Not Automated Reverse Migration

BCMA transfers data from source to Cloud. In classic migration, the two systems do not remain automatically synced once the process starts. If users continue creating commits/PRs in Data Center after migration, those changes do not automatically appear in Cloud.

Therefore, rollback must specify:
- Which source is the primary write system at decision time.
- Whether Cloud has received new changes yet.
- Whether source Data Center remains intact and recoverable.
- Which commits/PRs/configs must be preserved.
- Who holds authority to call rollback.
- How much time is needed to restore service.
- Which data may need manual reconciliation.

### 13.2. Three Rollback Windows

| Timing | Data State | Approach |
| --- | --- | --- |
| Before production migration | Source unfrozen, Cloud test isolated | Cancel schedule, keep source running; fix bugs and rehearse again |
| During cutover, Cloud writes closed | Source read-only, Cloud has zero new commits/PRs | Halt go-live, lock Cloud, restore source writes after verifying state |
| After Cloud accepted writes | Cloud and source may have diverged | Freeze both, reconcile delta, decide roll-forward or reconcile changes before reverting |

The rollback window must be measured from when Cloud opened writes, not merely when BCMA reported complete.

### 13.3. Rollback Before Cloud Accepts Writes

If Cloud has not opened to users and holds no new data requiring retention:
1. Halt the go-live step.
2. Lock write access in Cloud and keep workspace controlled.
3. Save migration reports, logs, and repository state.
4. Confirm source Data Center remains intact.
5. Restore Write/Admin permissions per permission baseline.
6. Test push/merge on source using a developer account.
7. Repoint CI jobs and automation back to source.
8. Send announcement returning to the old system.
9. Document incident, root cause, and conditions for next rehearsal.

Do not delete the Cloud workspace or partial repositories until evidence is saved and owners approve. Partial data may be needed for investigation or retries.

### 13.4. Rollback After Cloud Accepted Writes

This case is harder because Cloud may hold data absent from source.

Sequence:
1. Stop accepting new changes on Cloud and Data Center.
2. Keep both systems read-only.
3. Record final commit SHAs in each repository.
4. List commits, branches, tags, and PRs created post-cutover.
5. Identify configuration changes: permissions, branch restrictions, webhooks, merge checks, and CI variables.
6. Decide path: roll-forward on Cloud or reconcile changes back to Data Center.
7. Back up both sides before executing reconciliation.
8. Perform merges/cherry-picks or data imports per reviewed plan.
9. Verify commit ancestry, branch divergence, PR history, and access permissions.
10. Open writes on only one system after owners confirm the delta is preserved.
11. Explicitly document metadata that cannot be auto-recreated and obtain written sign-off if applicable.

Never run force push or mirror push to force two systems identical without analyzing ancestry and refs. A mirror command can delete target refs; cherry-pick can produce new SHAs; PR comments, tasks, and activity feeds are not recreated by Git alone.

### 13.5. Roll-Forward or Rollback?

| Scenario | Typically Appropriate Path | Reason |
| --- | --- | --- |
| One misconfigured webhook or merge check | Roll-forward | Fixing config in Cloud is usually lower risk than reverting the entire platform |
| One team lacks access permissions | Roll-forward | Fix group/repository permissions and verify |
| One repo missing critical commit before Cloud opens writes | Rollback or controlled rerun | No Cloud delta yet, so reverting is easier |
| Multiple repos lost critical data | Rollback or re-migrate with Support | Impacts data integrity |
| Cloud already has many new commits and CI releases | Roll-forward usually loses less data | Rollback requires reconciling all new changes |
| Access exposure or sensitive data leak | Incident response first, then decide | Must lock access, revoke tokens, and assess exposure scope |

This table is a decision guide, not an automated rule. Business owners and incident commanders must evaluate RTO/RPO, blast radius, and data preservation feasibility.

## 14. Handle BCMA Errors and Partial Migrations

### 14.1. Stop Is Not Rollback

BCMA lets you Stop a running migration. However:
- You must start migration over in a future attempt.
- Partially migrated data may remain in Cloud.
- If a repository was created and altered after the attempt, the next migration may report `Invalid repository`.
- Delete partial repositories only per guidance and after confirming no new data needs keeping.

### 14.2. Success with Errors

When BCMA reports `success with errors`:
1. Open the Cloud workspace.
2. Check which repositories migrated.
3. Cross-check each error against the migration report.
4. Inspect actual repositories/PRs.
5. Save a source ZIP backup if Support is needed.
6. Decide whether to create a new migration, handle manually, or contact Atlassian Support.
7. Do not open Cloud to all users if errors affect critical data or permissions.

### 14.3. Failed Migration

- Save reports, logs, and error timestamps.
- Check storage, networking, source health, and destination partial data.
- Do not reinstall BCMA or delete data without reading troubleshooting docs for the exact error.
- If unresolvable via preflight/runbook, generate a support ZIP and contact Atlassian Support.
- Keep source in a safe state and record who holds unfreeze authority.

## 15. Common Errors in Rehearsal and Cutover

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Rehearsal much shorter than production | Selected only small repositories | Add large, PR-heavy, LFS, and fork hierarchy repos |
| Production exceeds downtime | Measured only BCMA duration | Include backups, config, UAT, CI, and buffers |
| Source continues receiving pushes | Freeze relied only on announcement | Remove Write/Admin, stop bots/CI, and test push denied |
| Users still merge PRs during freeze | Write permission still inherited | Inspect project/repo permissions and test merge |
| Cloud has partial repos after Stop | BCMA does not auto-roll back transferred data | Reconcile partial state before rerunning |
| Migration reports complete but repo lacks data | Didn't inspect individual repositories | Compare SHAs, refs, and baseline |
| PR lacks attachments/comments | Out-of-scope data or rendering differences | Verify BCMA-supported data types and archive separately |
| Developers push to old source post-go-live | Old remote URL or source not read-only | Freeze source, check divergence, and guide remote updates |
| CI pushes tags to old source | Service account not frozen | Stop automation and verify all write credentials |
| Cloud pipeline fails to run | Tokens, SSH keys, webhooks, or runners unconfigured | Test each integration with a canary pipeline |
| Users receive excessive permissions | Group collision or permission inheritance | Audit effective permissions and fix group mapping |
| LFS checks out pointers only | LFS objects not transferred | Migrate LFS separately and test download |
| Submodule clone fails | URLs or credentials still point to source | Update `.gitmodules` and test recursive clone |
| Cloud webhooks send duplicate events | Source webhooks not disabled | Disable old endpoints and verify event flow |
| Rollback loses Cloud commits | Did not inspect post-cutover delta | Freeze both, export/compare commits before switching |
| Force push deletes refs | Unreviewed mirror/force push | Restore from backup, halt writes, and verify refs |
| Source reopened too early | Missing Go/No-Go or Cloud still accepting writes | Keep only one authoritative system writable |
| Cannot decide rollback | Missing owner and trigger | Document decision authority, deadline, and RTO before cutover |

## 16. Hands-On Exercise: Rehearsing and Rolling Back a Migration

### 16.1. Context

An organization has Bitbucket Data Center with 80 repositories, 12 critical repositories, many open PRs, Git LFS, and several webhooks connected to CI. They are migrating to Bitbucket Cloud via BCMA.

Fictional rehearsal metrics:

| Metric | Result |
| --- | ---: |
| Selected repositories | 12 |
| Successfully migrated repositories | 12 |
| Inspected PRs | 30 |
| LFS repositories | 3 |
| Submodule repositories | 2 |
| CI integrations | 4 |
| BCMA duration | 95 min |
| Reconfiguration | 55 min |
| Smoke tests/UAT | 45 min |
| Total time before buffer | 195 min |

### 16.2. Part A — Write the Test Plan

Select:
- Two critical repositories with many branches/tags.
- One large monorepo.
- One LFS repository.
- One submodule repository.
- One repository with forks and open PRs.
- One repository with sensitive access permissions.

Build a test matrix, capture baseline SHAs/refs/PRs/permissions, and assign representative users per role.

### 16.3. Part B — Rehearse

Execute in a test workspace:
1. Create a migration plan.
2. Run pre-migration checks.
3. Save warnings and blockers.
4. Run BCMA.
5. Measure duration.
6. Reconcile Git and PR data.
7. Reconfigure webhooks/merge checks.
8. Run CI and LFS tests.
9. Invite developers/reviewers for UAT.
10. Log issues, owners, severity, and due dates.

Repeat rehearsal after fixing major bugs. Do not just edit docs; rerun tests proving the bug is gone.

### 16.4. Part C — Lock the Production Window

From the fictional metrics:
- Migration: 95 minutes.
- Reconfiguration: 55 minutes.
- Smoke tests/UAT: 45 minutes.
- Total before buffer: 195 minutes.

The team must add time for backups, freeze, final checks, notices, and buffer. If the maintenance window is only 3 hours, reduce scope, optimize steps, or reschedule; never skip smoke tests to squeeze into the schedule.

### 16.5. Part D — Simulate No-Go

Suppose post-migration:
- One critical repository is missing a release tag.
- Two users have unintended Write permissions.
- One release pipeline cannot fetch LFS objects.
- Source Data Center remains read-only.
- Cloud has not opened writes to all developers.

Decide:
1. Can we Go-Live?
2. Which repositories are blockers?
3. Can the tag/permission/LFS be fixed directly on Cloud?
4. When is rollback required?
5. Who holds decision authority?
6. How do you confirm source stayed unchanged?

### 16.6. Part E — Simulate Rollback After Cloud Received Commits

Suppose Cloud opened writes and developers created 15 commits, 3 PRs, and one new release tag. Then a severe defect forces reverting to Data Center.

Plan:
1. Freeze Cloud and Data Center.
2. Export commit refs from both systems.
3. Compare SHAs and ancestry per repository.
4. List PRs/commits/comments/tasks created post-cutover.
5. Decide roll-forward or reconcile back to source.
6. Back up both sides.
7. Reconcile commits/refs using a reviewed procedure.
8. Explicitly list metadata that cannot auto-sync.
9. Open writes on only one system after acceptance.

### 16.7. Rehearsal Report

```text
Migration: [project name]
Source: [Bitbucket Data Center URL]
Destination: [Bitbucket Cloud workspace]
Source version: [version]
BCMA version: [version]

Rehearsal:
  Date: [date]
  Scope: [projects/repositories]
  Baseline captured: [yes/no]
  Preflight blockers: [count/details]
  Warnings: [count/details]
  BCMA duration: [minutes]
  Manual configuration: [minutes]
  Smoke test/UAT: [minutes]
  Total observed downtime: [minutes]

Validation:
  Branch/tag/commit checks: [pass/fail]
  Pull request checks: [pass/fail]
  User/group/permission audit: [pass/fail]
  Git LFS/submodules: [pass/fail]
  Webhooks/CI/CD/Jira: [pass/fail]
  UAT owners: [names/roles]
  Open P0/P1 issues: [count]

Cutover:
  Planned freeze: [date/time]
  Planned Go/No-Go: [date/time]
  Backup reference: [ID/location]
  Freeze verification: [owner/evidence]
  Rollback decision owner: [role]
  Rollback deadline: [date/time]
  RTO/RPO: [targets]

Decision:
  [GO / NO-GO]
  Approver: [name/role]
  Outstanding risks: [list]
  Next action: [action/owner/date]
```

## 17. Self-Check Questions

1. How does rehearsal differ from production migration?
2. Why is end-to-end rehearsal necessary?
3. Which repositories belong in a rehearsal sample?
4. Why must baseline branches, tags, and commit SHAs be recorded?
5. Which user roles must participate in UAT?
6. How should the test matrix cover Git LFS and submodules?
7. Why is BCMA runtime not total downtime?
8. What information must a migration runbook contain?
9. How does Go/No-Go differ from BCMA's Success status?
10. Why must push-denied be tested during source freeze?
11. How does Read permission differ from Write/Admin in Bitbucket Data Center?
12. Why check permissions inherited from projects?
13. Does stopping BCMA delete partially migrated data?
14. When might partial repositories need deletion before rerunning?
15. Why does classic migration not auto-sync Data Center and Cloud?
16. How does rollback before Cloud opens writes differ from rollback after Cloud receives new commits?
17. Why can a single force push not roll back an entire platform?
18. When can roll-forward be lower risk than rollback?
19. Which checks must finish before opening Cloud to developers?
20. Why keep Data Center read-only during the rollback window?
21. Who holds rollback authority and where must the decision deadline be recorded?
22. When is it permissible to reopen write access at the source?

## 18. Completion Checklist

- [ ] I distinguish rehearsal, UAT, cutover, hypercare, rollback, and roll-forward.
- [ ] I know classic migration does not auto-sync source and destination once started.
- [ ] I pick sample repositories with diverse sizes, PRs, forks, LFS, submodules, and permissions.
- [ ] I capture baseline branches, tags, SHAs, PRs, users, groups, and integrations.
- [ ] I run pre-migration checks and save warnings/blockers.
- [ ] I measure total downtime covering migration, reconfiguration, smoke tests, and UAT.
- [ ] I have a test matrix with owners and evidence.
- [ ] I invite developers, reviewers, admins, CI/CD, and business owners to UAT.
- [ ] I have a runbook with steps, owners, dependencies, durations, and expected results.
- [ ] I have Go/No-Go criteria and decision authority.
- [ ] I back up source and verify restorability before production.
- [ ] I freeze Data Center via permissions and inspect project/repository inheritance.
- [ ] I stop CI/bots/service accounts capable of writing.
- [ ] I test push/merge with a regular user to confirm source is read-only.
- [ ] I execute production migration in a controlled manner.
- [ ] I verify Git, PRs, users, permissions, LFS, submodules, webhooks, and CI.
- [ ] I keep source read-only after Go-Live during the rollback window.
- [ ] I have separate rollback plans for before and after Cloud accepts new changes.
- [ ] I know Stop BCMA is not rollback and may leave partial data.
- [ ] I open writes on only one authoritative system at a time.
- [ ] I have a hypercare roster and incident channel.
- [ ] I have an acceptance record and approval ending the rollback window.

**Conclusion:** A successful Bitbucket move requires representative rehearsal, realistic UAT, a runbook with owners and timings, verified backups, a verifiable source freeze, and clear Go/No-Go criteria. During cutover, Data Center must stop accepting writes before Cloud becomes the primary system. If Cloud has not received new changes, teams can lock Cloud and restore source per runbook. If Cloud already holds new commits or PRs, freeze both sides and reconcile data before reverting. Maintaining a single primary write system prevents diverging histories and lost changes during the most critical phase.

## Official References

- [Test your migration to cloud — Atlassian Support](https://support.atlassian.com/migration/docs/test-your-server-to-cloud-migration)
- [Bitbucket pre-migration checklist — Atlassian Support](https://support.atlassian.com/migration/docs/plan-your-bitbucket-server-to-cloud-migration/)
- [Use the Bitbucket Cloud Migration Assistant to migrate — Atlassian Support](https://support.atlassian.com/migration/docs/use-the-bitbucket-cloud-migration-assistant-to-migrate/)
- [After migrating to Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/)
- [Reduce your migration downtime — Atlassian Support](https://support.atlassian.com/migration/docs/reduce-your-migration-downtime)
- [Cloud Transformation Guide — Atlassian](https://www.atlassian.com/migration/plan/cloud-guide)
- [Migrate using a lift and shift method — Atlassian Support](https://support.atlassian.com/migration/docs/migrate-using-a-lift-and-shift-method/)
- [Using repository permissions — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/using-repository-permissions-776639771.html)
- [Using project permissions — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/using-project-permissions-776639801.html)
- [Using branch permissions — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/using-branch-permissions-776639777.html)
- [Migrating Bitbucket Data Center to another server — Atlassian Documentation](https://confluence.atlassian.com/bitbucketserverm0930/migrating-bitbucket-data-center-to-another-server-1431541664.html)
