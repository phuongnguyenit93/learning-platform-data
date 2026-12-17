# Diagnosing Pull Requests That Cannot Be Merged Despite Being Approved

> **Module:** COLLABORATION_BITBUCKET — learn to organize collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code reviews. Learners apply merge checks, Bitbucket Pipelines, webhooks, runners, and security controls to manage code changes and team releases.  
> **Chapter:** Troubleshooting.  
> **Scope:** Bitbucket Cloud pull requests, branch restrictions, merge checks, build statuses, and Git conflicts. Branch names, users, commits, workspaces, and logs in this lesson are fictitious examples.  
> **Reference date:** December 15, 2026. UI and plan-based conditions may change; verify current Bitbucket Cloud documentation and actual workspace settings before modifying policies.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish reviewer approval status from merge eligibility conditions.
2. Read the Merge checklist to pinpoint exactly which check has failed.
3. Diagnose approval counts, default reviewers, self-approval, changes requested, and approval resets.
4. Inspect the build status of the latest commit, in-progress builds, and failed builds.
5. Handle unresolved pull request tasks and custom merge checks.
6. Check whether the source branch PR is in Draft or Ready for review state.
7. Distinguish merge conflicts, branches behind destination, and access permission errors.
8. Read branch restrictions and determine who is permitted to merge into the target branch.
9. Safely update the source branch using Sync now or Git CLI.
10. Investigate the UI error "Something went wrong" and know when to contact Atlassian Support.
11. Establish a triage workflow based on symptoms, evidence, and impact scope.
12. Complete a lab resolving a PR that is approved yet still cannot be merged.

## 1. Understanding "Approved" vs. "Mergeable" States

In Bitbucket, a reviewer clicking **Approve** means they accept the changes from a code review perspective. That does not automatically prove the pull request satisfies all merge conditions.

A PR may be approved yet still unable to merge because:

- Insufficient total approvals or insufficient approvals from default reviewers.
- The PR author is the only approver; the author's approval does not count toward the minimum approvals check.
- A reviewer still holds the Changes requested status.
- Unresolved tasks remain open.
- Builds on the latest commit have not succeeded, are still running, or have failed.
- The source branch changed after reviewer approval and policy reset approvals.
- The source branch is behind the destination branch by more than the allowed number of commits.
- Merge conflicts exist.
- The operator lacks permission to merge into the target branch.
- The PR is still a Draft.
- A custom merge check has not returned a result or returned a failed status.

```mermaid
flowchart TD
    A["PR approved by reviewer"] --> B{"Is PR Ready for review?"}
    B -- "No: Draft" --> D["Mark as Ready for review"]
    B -- "Yes" --> C{"Any failing checks in Merge checklist?"}
    C -- "Yes" --> E["Inspect each check: approvals, tasks, builds, changes, behind"]
    C -- "No" --> F{"Any conflicts?"}
    F -- "Yes" --> G["Resolve conflicts on source branch"]
    F -- "No" --> H{"Does operator have merge access?"}
    H -- "No" --> I["Check repository role and branch restrictions"]
    H -- "Yes" --> J{"Custom check or backend error?"}
    J -- "Yes" --> K["Check custom check result or contact Atlassian Support"]
    J -- "No" --> L["Select merge strategy and merge"]
    E --> C
    D --> C
    G --> C
    I --> C
    K --> C
```

**Diagnostic order:** start with the PR status and Merge checklist; then check conflicts, merge permissions, and execution errors. Do not ask reviewers to re-approve before determining whether approvals were actually reset or which condition failed.

## 2. Collecting Evidence Before Making Changes

Before modifying policies or updating branches, record:

| Evidence | Details to capture | Purpose |
| --- | --- | --- |
| PR URL / ID | Repository, PR number | Incident identification |
| Source branch | Branch name and latest commit hash | Identify reviewed code |
| Destination branch | Branch name and current commit hash | Identify target |
| PR status | Draft, Ready for review, Open, Merged, Declined | Identify lifecycle state |
| Approval state | Reviewers, statuses, timestamps | Verify whether approvals remain valid |
| Merge checklist | Which checks are warning/fail/pending | Isolate unmet conditions |
| Build status | Build UUID, commit hash, state | Verify build matches commit |
| Tasks | Open task count and assignees | Check unresolved tasks |
| Branch restrictions | Branch pattern, merge access, write access | Check policy |
| Workspace plan | Free/Standard/Premium or current plan | Determine whether checks warn or enforce |
| Error message | Text, timestamp, triggering action | Separate policy blocks from backend errors |

Record timestamps in the same timezone. If possible, capture screenshots of the Merge checklist and Builds panel before updating the source branch or changing reviewer statuses.

**Never include tokens, passwords, cookies, private keys, or secrets in screenshots/logs attached to tickets.**

## 3. Starting from the Merge Checklist

When a user opens the Merge dialog, Bitbucket can display a Merge checklist. Lines with warnings indicate unmet conditions. Reviewers or repository administrators can view merge checks in the right-hand panel of the PR.

| Checklist item | Meaning | What to inspect |
| --- | --- | --- |
| At least N approvals | Insufficient approval count | Count valid approvals, excluding PR author's approval |
| At least N approvals from default reviewers | Insufficient default reviewers have approved | Inspect default reviewers list and each person's status |
| No changes are requested | A reviewer is requesting changes | Address feedback and Changes requested status |
| Resolved pull request tasks | Open tasks remain | Resolve tasks after verifying fixes |
| At least N successful builds on last commit | Latest commit lacks required successful builds | Inspect Builds panel and commit hash |
| No failed builds on last commit | Latest commit has a failed build | Open build logs and fix root cause |
| Maximum number of commits behind destination | Source branch is behind beyond allowed threshold | Sync/rebase/merge destination into source branch |
| Custom merge check | App-based check failed or has no result | Inspect Forge app name, status, and check scope |

If every displayed condition passes yet merge still fails, inspect Draft state, branch permissions, conflicts, custom checks, and server errors.

## 4. Diagnosing Approvals and Reviewer Statuses

### 4.1. Counting Approvals Correctly

A merge check may require:

- Minimum number of approvals.
- Minimum number of approvals from default reviewers.

These are two distinct conditions. A PR may have two total approvals yet still miss an approval from the default reviewers group.

**The PR author's approval does not count** toward the approvals required for a merge check. Example:

| Person | Role | Status | Counts toward minimum approvals? |
| --- | --- | --- | --- |
| Alice | PR author | Approved | No |
| Bob | Default reviewer | Approved | Yes |
| Carol | Reviewer | Approved | Yes |
| David | Default reviewer | Pending | No |

If policy requires 2 approvals and 2 approvals from default reviewers, the example above still fails the default reviewers condition because only Bob among default reviewers has approved.

Check the exact reviewer list configured under Repository settings → Default reviewers. Someone with repository read access who is not in default reviewers cannot satisfy the "approvals from default reviewers" condition.

### 4.2. Reviewer Approved, Yet Another Status Remains

A PR can simultaneously have:

- Reviewer A: Approved.
- Reviewer B: Changes requested.
- Reviewer C: Pending.

If the merge check requires **No changes are requested**, A's approval does not clear B's Changes requested status.

Resolution:

1. Open PR Activity/Reviewers.
2. Identify the reviewer holding Changes requested status.
3. Read comments and change requests.
4. Update the source branch to address feedback.
5. Ask the reviewer to re-verify per team workflow.
6. Check the Merge checklist after the reviewer status updates.

Do not ask a reviewer to clear Changes requested just to unblock a merge if the feedback has not been addressed.

### 4.3. Approvals Reset After Source Branch Modification

On Bitbucket Premium, workspaces can enable **Reset approvals when the source branch is modified**. When the source branch changes, the PR loses approvals and reviewers must review/approve again.

A related option is **Keep approvals if there is no change to the diff in the pull request**. This option retains approvals if the branch changes without altering the diff, such as adding an empty commit or rebasing without changing diff contents.

Diagnostic workflow:

1. Record the commit hash at the time of reviewer approval (if available).
2. Compare against the current source branch HEAD.
3. Review Activity to check for pushes/rebases/force pushes after approval.
4. Check whether branch restrictions enable resetting approvals.
5. If approvals were reset, ask reviewers to re-review the new diff.
6. If the diff did not change yet approvals still reset, check the "Keep approvals…" setting and current plan.

Never reuse an old approval for a modified diff when policy requires re-review.

## 5. Diagnosing Build Status and Bitbucket Pipelines

Build merge checks typically inspect the **latest commit on the source branch**. A passing older commit does not qualify the latest HEAD for merging.

### 5.1. Common Statuses

| Build status | Meaning | Action |
| --- | --- | --- |
| Successful | Build for that commit passed | Check if count meets policy |
| In progress | Build is still running | Wait for completion; if policy forbids in-progress builds, cannot merge yet |
| Failed | A build failed | Open build logs, fix errors, and rerun |
| No status / missing | No build status reported for commit | Check pipeline trigger or CI status reporter |
| Status attached to older commit | Build does not belong to latest HEAD | Run build on current commit |

Bitbucket displays build statuses per commit in the Commits tab and Builds panel. Merge checks may require a number of successful builds on the last commit and no failed/in-progress builds.

### 5.2. Checking When Using Bitbucket Pipelines

1. Open PR → Builds panel.
2. Identify the current source branch commit hash.
3. Check whether a pipeline ran for that exact commit.
4. If not, inspect `bitbucket-pipelines.yml`, branch filters, and pull-request pipeline conditions.
5. Open pipeline logs to look for test, dependency, image, cache, artifact, or deployment failures.
6. If the pipeline succeeded yet the PR lacks the status, verify the status was attached to the right commit and repository.
7. Rerun the pipeline after fixing issues.
8. Confirm the Merge checklist updates.

### 5.3. Checking When Using External CI

Bitbucket can receive build statuses from build tool integrations or the Commit Status REST API. If Jenkins/Bamboo/another CI posts statuses only to an older commit, the merge check can still fail.

Check:

- Does the CI job check out the right source commit hash?
- Does the CI service identity have permission to update build statuses?
- Do status keys/names match the integration configuration?
- Is the status sent for the source branch commit SHA rather than a merge result or another branch?
- Is the build status overwritten by an older job or duplicate pipeline?
- Did a webhook/trigger miss a recent push?

Never fabricate a synthetic SUCCESS status to bypass a check. Build statuses must reflect actual results for the exact commit.

## 6. Checking Unresolved Tasks and Changes Requested

### 6.1. Pull Request Tasks

A task is an action item attached to a PR, created from an inline code comment or PR discussion. If a merge check requires **No unresolved pull request tasks**, even a single open task prevents the checklist from passing.

Procedure:

1. Open the PR Overview/Activity tab.
2. Filter for unresolved tasks.
3. Read the details and locate affected files/lines.
4. Verify the fix commit has been pushed.
5. Resolve the task after confirming the change addresses the issue.
6. Refresh the PR and inspect the checklist.

Do not resolve a task instead of fixing the code. Tasks may remain open to track required follow-ups per team agreement.

### 6.2. Changes Requested vs. Unresolved Tasks

- **Changes requested** is a reviewer's review status.
- **Unresolved task** is an open action item within the PR.

A PR may have zero remaining tasks while a reviewer still requests changes; or all reviewers may have approved while an unresolved task remains. Check both conditions separately.

## 7. Source Branch Behind Destination Branch

Bitbucket offers the **Maximum number of commits behind destination branch** merge check. If the source branch falls behind beyond the configured threshold, the PR may fail merge eligibility.

Example:

- Destination `main` received 12 new commits.
- Source `feature/payment-retry` has 2 commits after the common base.
- Branch restriction requires source to be behind by no more than 5 commits.

The PR may require syncing the source branch with the destination.

### 7.1. Using Sync Now

1. Open the PR.
2. Check the banner indicating the source branch is behind.
3. Click **Sync now** if permitted.
4. Confirm updating the source branch.
5. Inspect for conflicts if any arise.
6. Wait for the new build to run.
7. Check whether approvals reset per policy.

**Sync now requires write access on the relevant branches.** If branch restrictions block the operator from writing to the source or destination branch, Sync now may report "Unable to sync branch." Check branch restrictions and ask an administrator for appropriate access or sync via an approved organizational workflow.

### 7.2. Syncing via Git CLI

If the team uses merge rather than rebase, update the source branch as follows:

```bash
git fetch origin
git switch feature/payment-retry
git merge origin/main

# Resolve conflicts in the editor, then:
git add <resolved-file>
git commit

# Push the updated source branch
git push origin feature/payment-retry
```

If the team uses rebase, replace `git merge origin/main` with the agreed rebase workflow. Rebasing changes commit IDs; check branch policies and approval resets before pushing.

After syncing:

- Confirm the source branch contains updates from destination.
- Resolve any conflicts.
- Rerun tests/builds.
- Check reviewer statuses.
- Check the Merge checklist.

## 8. Diagnosing Merge Conflicts

When the destination branch modifies the same code areas as the source branch, Bitbucket may report conflicts. When a PR has merge conflicts, the Merge button cannot merge it.

### 8.1. Identification

- PR displays a conflicts banner.
- Merge button is disabled or cannot complete.
- Bitbucket lists conflicting files if UI display is supported.
- Local test merge reports `CONFLICT`.

### 8.2. Resolving Conflicts Locally

Example merging destination `main` into source `feature/payment-retry`:

```bash
git fetch origin
git switch feature/payment-retry
git merge origin/main

# Open conflicted files and resolve conflict markers.
# Then stage and commit the resolution.
git add src/payment/retry.ts
git commit -m "Resolve conflicts with main"

# Update the pull request source branch
git push origin feature/payment-retry
```

After pushing:

1. Reopen the PR.
2. Confirm the conflict banner disappears.
3. Confirm the diff remains accurate without losing source branch changes.
4. Wait for builds to run on the new commit.
5. Check approvals; if policy resets approvals, reviewers must re-approve.
6. Check the entire Merge checklist.

### 8.3. Avoiding Improper Conflict Resolution

- Do not blindly run `git checkout --theirs` or `--ours` across files without understanding each one.
- Do not force push without approval and a plan.
- Do not delete files or drop commits merely to remove conflict markers.
- Verify tests/integrations after resolving.
- If multiple contributors share the source branch, notify them before rebasing/force pushing.

## 9. Checking Branch Permissions and Merge Access

Distinguish two permission layers:

1. **Repository permission:** whether the user has read, write, or admin access on the repository.
2. **Branch restriction:** the target branch can restrict who may push or merge via pull requests.

Having repository write access does not guarantee merge access to every branch.

### 9.1. When the Merge Button Is Missing

Atlassian confirms that when the target branch has branch restrictions, users not listed under **Merge via Pull Requests** may not see the Merge button.

Administrators should inspect:

1. Open Repository settings → Branch restrictions.
2. Locate rules matching the target branch, e.g., `main`, `release/*`, or another branch pattern.
3. Open the Branch permissions tab.
4. Inspect **Merge access via pull requests**.
5. Confirm the user or user's group is on the allowed merge list.
6. Confirm the user has write/admin permission at the repository level.
7. Save policy after confirming with the repository owner.
8. User refreshes the PR and checks for the Merge button.

### 9.2. When Sync Now Does Not Work

Sync now performs a branch update operation, so it requires appropriate write access on the involved branches. If branch restrictions forbid the operator from pushing to source/destination branches, the action can fail.

Do not disable branch restrictions more broadly than needed. If a temporary adjustment is required:

- Obtain administrator approval.
- Record the current policy.
- Change only the exact rule/branch needed.
- Perform the sync.
- Restore the policy immediately afterward.
- Verify no unintended permissions were granted to other users.

### 9.3. Checking Rules Match the Right Branch Pattern

A rule for `main` does not necessarily apply to `release/1.2`; a rule for `release/*` can match multiple branches. Inspect the exact PR target branch and all rules that can match that branch.

Do not edit a `main` rule when the PR targets `release/2.4` unless proven relevant.

## 10. Checking Draft PRs and Lifecycle Status

Bitbucket Cloud supports Draft pull requests. Drafts can be approved or receive review comments, yet **cannot be merged until transitioned to Ready for review**.

Check:

1. Does the PR carry a Draft label?
2. Does Activity show Ready for review?
3. The PR author or an authorized user can click Mark as ready for review.
4. After changing status, inspect the Merge checklist again.

If the PR is already Ready for review yet still cannot merge, proceed to check merge checks and branch permissions. Do not confuse Draft status with reviewer approval.

## 11. Diagnosing Custom Merge Checks

Besides built-in merge checks, Bitbucket Cloud supports **custom merge checks** provided by Forge apps.

Custom checks can enforce specialized rules such as:

- Security scan must pass.
- License/compliance policy must pass.
- Issue key or release metadata must be valid.
- Required approval from a specific group.
- Artifact or test report must exist.
- Internal workflows requiring extra pre-merge checks.

### 11.1. When a Check Is Missing or Has No Result

- Verify whether the PR target branch matches the custom check's branch pattern.
- Confirm the Forge app is installed in the workspace.
- Confirm the custom merge checks feature is enabled.
- Check whether the check is enabled at workspace, project, or repository level.
- Check whether the check is marked required or informational only.
- Identify whether the check runs pre-merge or on-merge.
- Open check details and inspect result/error.

Atlassian notes that PRs created before a custom check is enabled may not show a result immediately. When attempting to merge, missing checks may be queued and executed; merging stays blocked until required checks pass.

### 11.2. Distinguishing Custom and Built-In Checks

| Built-in merge checks | Custom merge checks |
| --- | --- |
| Built into branch restrictions | Require a Forge app providing the check |
| E.g., approvals, tasks, builds, commits behind | E.g., security scan or custom policy |
| Workspace admins configure custom built-in settings per docs | Workspace admins enable app/check; repository/project admins configure per permissions |
| Enforcement of unresolved built-in checks depends on Premium | Required/enforcement of custom checks also depends on current plan and configuration scope |

If a custom check fails due to an app error, do not disable the check just to merge. Record check name, result, and timestamp, and contact the app owner/workspace admin.

## 12. "Something Went Wrong" Error When Clicking Merge

If the Merge checklist passes, no conflicts exist, and the user has merge permission, yet Bitbucket reports **"Something went wrong"**, check whether it is a known backend failure.

Atlassian has a KB documenting one cause as a `.lock` file on the repository's target branch causing merges to fail.

Procedure:

1. Record PR URL, target branch, error timestamp, and error text.
2. Confirm whether the error repeats on the same PR or across multiple PRs.
3. Capture the Merge checklist confirming all conditions pass.
4. Check the Atlassian status page if multiple repositories/workspaces are impacted.
5. Open an Atlassian Support ticket providing PR URL, repository, target branch, and timestamp.
6. Note the possibility of a lock file on the target branch for Support investigation.
7. Never attempt direct filesystem manipulation or searching/deleting lock files in Bitbucket Cloud.

This requires Atlassian Support backend intervention. Do not force push or repeatedly retry merging across multiple accounts to work around the error.

## 13. PR Automatically Marked Merged Despite Unmet Checklist

An opposite confusing scenario: a PR is marked **Merged** even though merge checks had not passed.

Atlassian describes scenarios where Bitbucket Cloud automatically marks a PR as merged when:

- Another PR was merged that already included all commits of the open PR.
- The source branch was force pushed/rewritten, leaving the PR diff empty.
- A merge commit was created locally and pushed directly to the destination branch, putting the PR's changes onto the target.

With local merge/direct push, merge checks can be bypassed even when the workspace uses Premium enforced merge checks.

To protect critical branches:

- Restrict direct writes to `main` and production branches.
- Use **Merge via Pull Requests** permissions so only designated principals can merge PRs.
- Do not grant CI/service accounts direct push permission to protected branches if workflows require merge checks.
- Inspect the source branch and commit graph when a PR auto-transitions to Merged.
- Use `git merge-base` and commit OIDs to verify whether PR commits already exist in destination.

Do not assume an auto-merged PR proves merge checks were enforced.

## 14. Triage Workflow by Symptom

| Symptom | First check | Resolution direction |
| --- | --- | --- |
| PR shows Approved, yet checklist warns | Merge checklist | Address exact unmet check |
| Enough approvals, yet approval check fails | Author approval/default reviewer/approval reset | Count valid approvals and check policy |
| Reviewer approved, yet Changes requested remains | Reviewer statuses | Address feedback and confirm status |
| Green build, yet build check fails | Build commit hash | Run build for latest source HEAD |
| Unfinished task | PR tasks | Resolve after verifying fix |
| Source branch behind | Commits behind check | Sync/rebase/merge destination into source |
| Merge button missing | Branch restrictions | Check Merge via Pull Requests permission |
| Sync now says Unable to sync | Write restriction on branch | Check source/destination write permissions |
| Merge button disabled with conflicts | Git merge conflicts | Resolve locally then push source |
| Draft PR is approved | PR status | Mark as Ready for review |
| Custom check pending/missing | Forge app and check scope | Wait/verify custom check execution |
| "Something went wrong" despite passing checklist | Backend error/target branch lock | Gather evidence and open Support ticket |
| PR auto-marked Merged | Commits already in target or empty diff | Inspect merge base and direct push policy |

## 15. Runbook: Resolving an Approved PR That Cannot Merge

### 15.1. Intake

Collect PR URL, source/target branches, source HEAD SHA, merging user, timestamp, workspace plan, and Merge checklist screenshot.

### 15.2. Ordered Checks

1. Is the PR in Draft state?
2. Is the Merge button visible?
3. Which warnings/pending checks remain in the Merge checklist?
4. Does the approval count exclude the author's approval?
5. Are there enough approvals from default reviewers?
6. Does any reviewer hold Changes requested?
7. Did the source branch change after approval?
8. Are there unresolved tasks?
9. Is there a successful build status on source HEAD?
10. Are there failed/in-progress builds on source HEAD?
11. Is the source branch behind destination beyond the threshold?
12. Are there merge conflicts?
13. Does the current user have repository write/admin permission and Merge via Pull Requests permission?
14. Is a required custom merge check unmet?
15. If all conditions pass, is the merge failure a backend error?

### 15.3. Apply Remediation

- Missing approvals: request approval from eligible reviewers.
- Changes requested: address code feedback and reviewer status.
- Build fail/missing: fix pipeline or CI status reporting.
- Open tasks: verify and resolve tasks.
- Branch behind: sync source branch, resolve conflicts, and rerun builds.
- Conflicts: resolve locally, commit, and push.
- Permissions: administrator updates the exact user/group and branch pattern.
- Draft: switch to Ready for review.
- Custom check: fix error or wait for check pass.
- Backend error: open an Atlassian Support ticket.

### 15.4. Post-Fix Verification

- PR still targets the right branch.
- Diff neither drops nor adds unintended changes.
- Source HEAD has passing builds.
- Reviewer statuses remain valid per policy.
- Merge checklist has no unresolved required checks.
- Operator holds merge permission.
- Merge strategy matches workflow.
- After merge, destination branch holds expected commits and CI/release automation runs cleanly.

## 16. Case Study: Payment PR Approved Yet Blocked from Merging into `main`

### 16.1. Fictitious Scenario

PR `feature/payment-retry` → `main` has:

- 2 approving reviewers.
- 1 default reviewer who has not approved.
- 1 other reviewer still holding Changes requested.
- Build succeeded on an older commit; source branch just received a new commit.
- 1 task still open.
- `main` requires 2 approvals, 1 approval from a default reviewer, 2 successful builds on the last commit, and zero unresolved tasks.
- Premium workspace enables Prevent a merge with unresolved merge checks and Reset approvals when source branch is modified.

The PR author sees 2 approvals, yet the Merge checklist still displays warnings.

### 16.2. Analysis

1. Approval count may show 2, yet the default reviewer condition is unmet.
2. Changes requested persists, failing "No changes are requested."
3. Builds belong only to the older commit, not the new source HEAD.
4. One task remains unresolved.
5. Because the source branch changed, Premium policy resets approvals; reviewers must re-review the new diff.
6. If the source branch is behind `main`, sync per branch policy.

### 16.3. Remediation

1. Read Changes requested feedback and update code.
2. Resolve the task after verifying the fix commit.
3. Sync source branch with `main` if beyond the behind threshold.
4. Rerun pipelines on the new commit.
5. Request re-approval from the default reviewer and eligible reviewers.
6. Confirm no Changes requested remain.
7. Confirm the Merge checklist shows all required checks passing.
8. A user with Merge via Pull Requests permission performs the merge.

### 16.4. Completion Criteria

- Sufficient valid approvals and default reviewer approval.
- Zero Changes requested remaining.
- Zero unresolved tasks remaining.
- Sufficient successful builds on source HEAD.
- No failed/in-progress builds per policy.
- Source branch within behind threshold.
- Zero conflicts.
- Merge button visible to operator.
- PR merges cleanly and `main` receives the intended commit.

This is a fictitious practice scenario; approval/build counts are sample policies, not Bitbucket defaults.

## 17. Hands-On Lab: Finding the Cause of a Merge Block

### 17.1. Objective

Diagnose a PR that is approved yet cannot merge by reading the checklist, reviewer states, build statuses, and branch restrictions.

### 17.2. Lab Data

```text
Repository: commerce/payment-api
Workspace plan: Premium
Source branch: feature/payment-retry
Destination branch: main
PR status: OPEN
Source HEAD: a81f3c9
Reviewers:
  - alice (author): APPROVED
  - bob (default reviewer): APPROVED
  - carol (reviewer): CHANGES_REQUESTED
  - david (default reviewer): PENDING

Merge checks:
  - Minimum approvals: 2
  - Minimum default reviewer approvals: 2
  - No changes requested
  - No unresolved pull request tasks
  - 2 successful builds on last commit, no failed/in-progress builds
  - Maximum commits behind destination: 3
  - Reset approvals when source branch is modified
  - Prevent a merge with unresolved merge checks

Builds:
  - commit 6d12b88: SUCCESS
  - commit a81f3c9: IN PROGRESS

Tasks:
  - 1 unresolved task

Branch permissions:
  - Merge via pull requests: payments-maintainers
  - Current user: developer-junior
```

### 17.3. Tasks

1. List all unmet merge checks.
2. Explain why Alice does not count toward minimum approvals.
3. Identify which default reviewer has not approved.
4. Explain the impact of Changes requested.
5. Explain why the SUCCESS build on the old commit is insufficient.
6. Identify the task needing resolution.
7. Check whether the current user has merge access.
8. Order remediation steps to avoid unnecessary repeated builds/reviews.
9. Identify when approvals reset.
10. Write a pre- and post-remediation verification report.

### 17.4. Rubric

| Criterion | Passing evidence |
| --- | --- |
| Approval logic | Excludes self-approval, verifies default reviewers |
| Reviewer status | Recognizes active Changes requested |
| Build status | Checks exact source HEAD and in-progress builds |
| Tasks | Does not overlook unresolved tasks |
| Permissions | Checks Merge via Pull Requests |
| Branch state | Checks commits behind and conflicts |
| Plan/policy | Understands Premium enforcement and approval resets |
| Remediation | Fixes actual root causes without bypassing checks |
| Verification | Checklist passes, PR merges cleanly |

## 18. Operational Checklist for Repository Administrators

Before asking the developer to retry merging:

- [ ] Confirmed PR is not in Draft status.
- [ ] Identified target branch and applicable rules.
- [ ] Checked Minimum approvals.
- [ ] Checked approvals from default reviewers.
- [ ] Verified author self-approval is excluded.
- [ ] Checked Changes requested.
- [ ] Checked approval resets after source branch modification.
- [ ] Checked unresolved tasks.
- [ ] Checked successful builds on source HEAD.
- [ ] Checked failed/in-progress builds.
- [ ] Checked maximum commits behind destination.
- [ ] Checked merge conflicts.
- [ ] Checked user/group in Merge via Pull Requests.
- [ ] Checked custom merge checks and Forge apps.
- [ ] Confirmed plan supports required enforcement.
- [ ] Recorded error and timestamp if backend failure.
- [ ] Preserved branch protections without bypassing policies.
- [ ] Verified merge result after completion.

## 19. Self-Check Questions

1. Why does reviewer approval not mean a PR is mergeable?
2. Does the PR author's approval count toward the minimum approvals check?
3. How do minimum approvals differ from minimum approvals from default reviewers?
4. Why can Changes requested block a merge even when other reviewers approved?
5. What is an unresolved pull request task?
6. Which commit must a build status attach to in order to satisfy the last commit check?
7. Is a SUCCESS build on an older commit sufficient?
8. Why can an In progress build keep a PR unmergeable?
9. Why check for failed builds on the latest commit?
10. What is the Maximum commits behind destination branch check used for?
11. What Git operation does Sync now perform?
12. Why might Sync now report Unable to sync branch?
13. How do merge conflicts affect the Merge button?
14. Can conflicts be resolved simply by deleting conflict markers without running tests?
15. How does repository write permission differ from Merge via Pull Requests permission?
16. When might the Merge button not appear?
17. Which branches can a branch restriction pattern match?
18. Why can't an approved Draft PR be merged?
19. When does Premium reset approvals after source branch modification?
20. What is Keep approvals if there is no change to the diff used for?
21. How does Reset requested changes when the source branch is modified differ from resetting approvals?
22. Do built-in merge checks enforce identically across all plans?
23. What does Prevent a merge with unresolved merge checks mean?
24. Which components does a custom merge check need in order to run?
25. Why might older PRs not immediately show custom check results after enabling?
26. How does a required custom check differ from an informational custom check?
27. If a custom merge check fails due to a Forge app error, who should handle it?
28. Which lock file can cause the "Something went wrong" error during merge?
29. Why must you never attempt to manually delete lock files on Bitbucket Cloud?
30. How can a PR automatically transition to Merged even when merge checks fail?
31. How do you protect `main` from direct pushes bypassing PR merge checks?
32. When a source branch is force pushed leaving an empty diff, how can PR state change?
33. When should reviewers be asked to re-approve?
34. What evidence should be collected before modifying branch restrictions?
35. Why verify the diff after resolving conflicts?
36. Which conditions verify that a PR is truly complete?

## 20. Official References

### Merge Checks, Approvals, and Build Status

- [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): built-in merge checks, approvals, default reviewers, tasks, builds, commits behind, and Premium enforcement.
- [Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/): Merge checklist, warnings, merge permissions, and merge strategies.
- [Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/): commit build statuses and Premium build restrictions.
- [Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/): approve, comment, and decline.
- [Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): review workflow and reviewer statuses.
- [Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/): Drafts and Ready for review requirement before merging.

### Branch Permissions and Conflicts

- [Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): branch restrictions, merge access, and merge settings.
- [Merge button is not visible on Bitbucket Cloud pull request](https://support.atlassian.com/bitbucket-cloud/kb/merge-button-is-not-visible-on-bitbucket-cloud-pull-request/): merge button hidden due to missing Merge via Pull Requests permission.
- [Resolve merge conflicts](https://support.atlassian.com/bitbucket-cloud/docs/resolve-merge-conflicts/): resolving conflicts with local Git and pushing the source branch.
- [Bitbucket Cloud pull request “Unable to sync branch”](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-unable-to-sync-branch/): branch restrictions and write permissions during Sync now.
- [Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): branch restrictions, merge strategies, and default reviewers.

### Custom Checks and Special Errors

- [Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/): Forge apps, required checks, inheritance, and check execution.
- [Something went wrong error when merging a Pull Request](https://support.atlassian.com/bitbucket-cloud/kb/something-went-wrong-error-when-merging-a-pull-request/): target branch lock file and Support escalation process.
- [Why a pull request is merged despite failing the merge checks?](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/): local merge/push, direct push, and protecting the target branch.
- [Pull Request merged automatically. Why?](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-merged-automatically-why/): PR marked merged when commits already exist in destination or diff becomes empty.

> **Key takeaway:** An approved PR can still be blocked by merge checks, build status, unresolved tasks, Draft state, merge conflicts, or branch permissions. Read the Merge checklist and check source HEAD before asking for re-approvals. Keep branch restrictions to protect `main`, and never bypass checks via direct push. If the checklist passes yet Bitbucket reports a backend error, save evidence and contact Atlassian Support.
