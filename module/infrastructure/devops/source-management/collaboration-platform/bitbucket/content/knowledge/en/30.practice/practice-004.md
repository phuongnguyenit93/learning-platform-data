# Configuring Branch Protection and Proving Blocked Scenarios

## 1. Practice Lab Objectives

Branch protection helps teams control how code changes enter critical branches such as `main`, `develop`, and `release/*`. A well-designed configuration allows developers to work on personal branches while forcing important changes through pull requests, reviews, and automated checks.

In this lab, you will create a sandbox repository, configure branch restrictions/branch permissions, set up merge checks, and then test both permitted and blocked actions. You must collect evidence for each outcome, such as Git CLI messages, pull request statuses, the merge check panel, and restriction configurations.

This lesson belongs to the **Practice** chapter of the `COLLABORATION_BITBUCKET` module. The module teaches collaborative development using workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, and Bitbucket Pipelines. This exercise focuses on proving that branch protection policies are genuinely enforced.

After completing this lab, you will be able to:
- Distinguish repository permissions, branch restrictions/permissions, and merge checks.
- Create branch rules by branch name or pattern.
- Restrict direct writes and merge access on protected branches.
- Block force pushes, branch deletion, or direct changes according to policy.
- Require approvals, successful builds, and completed tasks before merging.
- Recognize enforcement differences between Bitbucket Cloud and Data Center.
- Test the behaviors of developers, reviewers, maintainers, and bots.
- Prove blocked scenarios using Git output and pull request evidence.
- Detect bypass paths when a target branch still permits direct pushes.
- Document configuration, test results, and recovery procedures.

> **Safety rule:** Perform rejected push, force push, and branch deletion operations only inside the sandbox repository you created for this lab. Do not test destructive commands on production repositories or branches actively used by your team.

## 2. Understanding the Three Layers of Protection

### 2.1. Repository Permissions

Repository permissions determine who can access a repository and read, write, or administer it. They form the foundational permission layer.

- **Read:** clone, fetch, and view permitted contents.
- **Write:** push commits, create branches, and perform permitted write operations.
- **Admin:** manage repository settings and access permissions.

A developer needs Write permission on the repository to push to feature branches. However, Write permission on the repository does not mean the developer should be allowed to push directly to the `main` branch.

### 2.2. Branch Restrictions or Branch Permissions

This layer restricts actions on specific branches or groups of branches matching a pattern.

| Action | Purpose of the Restriction |
| --- | --- |
| Direct push/write | Allow only designated groups to update the branch |
| Merge via pull request | Allow only designated groups to merge PRs into the branch |
| Branch deletion | Prevent deletion of critical branches |
| History rewrite | Prevent force pushes or rebases that alter published history |
| Changes without PR | Require changes to go through a pull request |
| Branch creation | Control creating branches matching a name/pattern, if supported by the platform |

Branch restrictions protect Git operations or merge permissions on the target branch. They do not themselves inspect code quality or approval counts.

### 2.3. Merge Checks

Merge checks verify pull request conditions before merging, for example:
- At least one or two approvals.
- No reviewers requesting changes.
- No incomplete tasks remaining.
- Build on the latest commit must succeed.
- PR is not too far behind the destination branch.
- Code Insights or custom checks must pass.

Merge checks answer the question: **Is the PR eligible to merge?** Branch restrictions answer the question: **Who is allowed to write to or merge into this branch, and can PRs be bypassed?**

The two layers must be designed together. If `main` still allows direct pushes, someone with Write permission can push a merge commit directly and bypass the pull request merge check workflow. Therefore, this lab tests both direct pushes and PR merges.

## 3. Differences Between Bitbucket Cloud and Data Center

| Topic | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Feature name | Branch restrictions / branch permissions | Branch permissions |
| Scope | Repository or project | Repository or project |
| Restrict direct writes | Select users/groups allowed to write to the branch | Restrictions such as Prevent changes without a pull request or Prevent all changes |
| Merge permissions | Configure users/groups with merge access via PR | Controlled via repository permissions and merge workflow |
| Block force push/branch deletion | Use corresponding branch restriction options if available in UI | Prevent rewriting history and Prevent deletion |
| Block branch creation | Check restriction options by version | Dedicated restriction Prevent branch creation |
| Merge checks | Recommended checks available; enforcement capability depends on plan | Default merge checks can block merges when unmet |
| Enforce checks | Bitbucket Premium has Prevent a merge with unresolved merge checks | Uses merge checks enabled at project/repository level per version |

**Important note for Cloud:** basic merge checks may only display warnings on plans without enforcement. Users can still merge even when checks fail. On Bitbucket Premium, administrators can enable **Prevent a merge with unresolved merge checks** to block merging until mandatory conditions pass.

**Important note for Data Center:** branch permissions are restrictions evaluated after project/repository permissions. They can block updates to existing branches/tags, but do not inherently block creating new branches. To block creating branches matching a pattern, you must separately enable the **Prevent branch creation** restriction.

Menu names may vary slightly by version and UI. Consult documentation for your exact instance version.

## 4. Preparing the Lab Environment

### 4.1. Creating the Sandbox Repository

Create a separate repository named `branch-guard-lab`.

Settings:
- Private repository.
- Default branch is `main`.
- Contains no production source code or real secrets.
- At least one project/workspace admin serves as lab administrator.
- Pipelines can be enabled or simulated build status connected to test merge checks.

Create the branches:

| Branch | Role |
| --- | --- |
| `main` | Primary release branch, strictly protected |
| `develop` | Integration branch, receives changes via PR |
| `release/1.0` | Release preparation branch |
| `feature/lab-change` | Developer test branch |

### 4.2. Preparing Test Roles

Use separate user accounts if possible. Do not use a single admin account for all tests because the results will not prove actual permissions.

| Role | Sample Group | Expected Permissions |
| --- | --- | --- |
| Repository admin | `branch-admins` | Manage settings and approved exceptions |
| Release maintainer | `release-maintainers` | Write or merge per release policy |
| Developer | `developers` | Repository Write, push feature branches, open PRs |
| Reviewer | `reviewers` | Review and approve PRs |
| CI service account | `ci-bot` | Send build status or run pipelines |
| Read-only auditor | `auditors` | Clone/fetch and view status, cannot push |

If only one person is performing the lab, create test users or ask an administrator for test accounts. Never simulate a negative test by using an admin account and assuming developers would also be blocked.

### 4.3. Preparing Git Data

On the lab machine:

```bash
git clone <sandbox-repository-url>
cd branch-guard-lab

git switch main
printf "Branch protection lab\n" > README.md
git add README.md
git commit -m "Initialize branch protection lab"
git push -u origin main

git switch -c feature/lab-change
printf "A controlled test change\n" > lab.txt
git add lab.txt
git commit -m "Add a lab change"
git push -u origin feature/lab-change

git switch -c develop origin/main
git push -u origin develop

git switch -c release/1.0 origin/main
git push -u origin release/1.0

git switch -c lab-protected origin/main
git push -u origin lab-protected
```

If the repository already has an initial commit, skip creating README or adjust commands accordingly. Verify branch names and remote URL before continuing.

### 4.4. Recording the Baseline

Before adding restrictions, record:
- Repository URL and workspace/project.
- Default branch.
- Branch names and commit SHAs.
- List of users/groups and repository permissions.
- Existing branch restrictions/permissions.
- Current merge checks.
- Active build status integration.

A baseline helps you distinguish new rules from pre-existing permissions or configurations.

## 5. Designing the Branch Protection Policy

Use the following matrix as the lab target:

| Branch | Direct Write | Merge via PR | Merge Checks |
| --- | --- | --- | --- |
| `main` | Authorized branch admins only for break-glass; developers have no direct write | Release maintainers | 2 approvals, successful build, no open tasks |
| `develop` | Branch admins only if emergency write needed | Developers can merge via PR when eligible | 1 approval and successful build |
| `release/*` | Authorized branch admins only for break-glass | Release maintainers and designated reviewers | 2 approvals, no changes requested |
| `feature/*` | Developers with repository Write | No strict protection policy applied | Not required |

Adjust approval counts for real teams. In the lab, keep numbers small enough to demonstrate both blocked and permitted states.

### 5.1. Why Should main Disallow Direct Writes?

If developers can push directly to `main`, they can bypass:
- Reviewer approvals.
- Pull request tasks.
- Build checks running on PRs.
- Review discussion and audit trails.

A sound branch rule typically restricts direct writes to `main`, permits changes via PR, and limits which groups may merge.

### 5.2. Distinguishing PR Creation Permission from PR Merge Permission

Developers may be allowed to create PRs, update source branches, and respond to reviews without necessarily being allowed to merge into `main`.

Clearly define:
- Who may push feature branches?
- Who may create PRs?
- Who may approve?
- Who may merge?
- Who has permission to modify branch rules?
- Does the bot have permission to post build statuses without having permission to merge?

Never grant Admin to a CI bot solely so it can update build statuses.

## 6. Configuring on Bitbucket Cloud

### 6.1. Opening Branch Restrictions

1. Open repository `branch-guard-lab`.
2. Select **More actions (···) → Settings** next to the repository name.
3. Open **Workflow → Branch restrictions**.
4. Select **Add a branch restriction**.
5. Enter the branch name or pattern.
6. Configure write access, merge access, and any restrictions offered by the UI.
7. Save the rule and verify it appears in the list.

To apply rules uniformly across every repository in a project, project admins can configure project branch restrictions. Project-level rules are enforced across repositories in that project. For this lab, prefer repository-level rules to keep the test scope clear.

### 6.2. Protecting the main Branch

Create a rule for branch `main`:
- Branch or pattern: `main`.
- Write access: only `branch-admins` authorized for emergencies; if the UI allows specifying zero direct writers, prefer that configuration.
- Merge access via pull requests: only `release-maintainers`.
- Users without branch write access will not be able to update the branch; this also restricts their ability to delete it or rewrite its history.
- Require changes to go through a pull request.

Cloud branch restrictions focus on write access and merge access. Do not assume separate toggles equivalent to Data Center's Prevent rewriting history or Prevent deletion exist. If you also need to prohibit release maintainers from rewriting/deleting a branch, verify the capabilities of the current UI/plan and design operational permissions accordingly; do not treat a rule restricting developers as proof that all writers are blocked.

The goal is for regular developers and release maintainers to still work through PRs without having direct write access to `main`. The `branch-admins` group is a break-glass exception; every direct push by this group must have separate approval and auditing.

If the UI provides an option "Only specific people or groups have write access", select the right group. When configuring "Merge access via pull requests", select only authorized mergers. These two permissions are separate conditions.

### 6.3. Protecting develop and the release Pattern

Create a rule for `develop`:
- Write access reserved for branch admins if emergency writes are needed; regular developers have no direct write access.
- Merge access via PR for developer/reviewer groups per workflow.
- Enable the merge checks used in the next step.

Create a rule for pattern `release/*`:
- Restrict write access to authorized branch admins; release maintainers may only merge via PR.
- Restrict merge access via PR.
- Protect against branch deletion and history rewrites per policy.

Branch patterns apply consistent policies to branches following naming conventions. Test the pattern by creating a test branch like `release/lab-guard` and confirming the rule actually matches.

### 6.4. Configuring Merge Checks on Cloud

Inside Branch restrictions, add merge checks for `main`:
- Minimum number of approvals: `2`.
- Minimum number of approvals from default reviewers: choose an appropriate count if default reviewers are configured.
- No changes are requested.
- No unresolved pull request tasks.
- Minimum number of successful builds for the last commit with no failed builds: `1`.

For `develop`, you can set:
- Minimum number of approvals: `1`.
- No unresolved pull request tasks.
- Minimum number of successful builds: `1`.

Some checks only report unmet status. To prove merges are blocked on Cloud, the workspace needs a plan supporting enforcement and an admin must enable **Prevent a merge with unresolved merge checks**. If the plan lacks enforcement, record the check warning and do not claim merges are hard-blocked.

### 6.5. Enabling Default Reviewers and Build Status

Merge checks can only verify conditions if the corresponding data exists:
- Configure default reviewers if approvals from default reviewers are required.
- Connect Bitbucket Pipelines or a CI tool to publish build status.
- Ensure build status is attached to the PR's latest commit.
- Create a pull request task to test the no-unresolved-tasks condition.

A pipeline that has not run or failed to post status can leave a PR permanently missing a build. That matches policy behavior, but does not prove the pipeline integration works. Test the status reporting path as well.

## 7. Configuring on Bitbucket Data Center

### 7.1. Opening Branch Permissions

1. Open the sandbox repository.
2. Select **Repository settings → Branch permissions**.
3. Select **Add permission**.
4. Select Branch name, Branch pattern, or Branching model.
5. Choose the restriction to apply.
6. Add user/group exemptions if approved exceptions exist.
7. Select **Create**.

To apply across all repositories in a project, project admins can configure them at **Project settings → Branch permissions**. Repository-level rules can add to project restrictions.

### 7.2. Creating Restrictions for main

Create the following rules:

| Restriction | Purpose |
| --- | --- |
| Prevent changes without a pull request | Block direct pushes, require changes via PR |
| Prevent rewriting history | Block force pushes or history-rewriting operations |
| Prevent deletion | Block deleting protected branches/tags |
| Prevent branch creation | Block creating new branches matching a pattern if policy requires |

Exemptions can be added for the release maintainer group. Adding no exemptions means the restriction applies to all users subject to the rule.

**Note:** Data Center branch permissions do not automatically block branch creation simply because you protected a branch name/pattern. If you must prevent creating new branches matching a pattern, you must configure **Prevent branch creation** separately.

To test force pushes and deletion independently, create a dedicated rule for the sandbox branch `lab-protected`: enable **Prevent rewriting history** and **Prevent deletion**, while keeping normal push permission for the test actor. Do not enable **Prevent changes without a pull request** on this test branch, or normal direct pushes will be blocked before the test can isolate history rewriting.

### 7.3. Configuring Merge Checks on Data Center

Open **Repository settings → Merge checks** or configure at the project level:
- All reviewers approve.
- Minimum approvals.
- Minimum successful builds.
- No changes requested.
- No incomplete tasks.

If the project already enabled merge checks, repositories may inherit or override depending on configuration. Check the **Inherit from project** status before concluding a rule has no effect.

Some Data Center versions allow project admins to prevent repository-level customization. In that case, the repository must inherit the applied project policy.

### 7.4. Distinguishing Branch Permissions and Merge Checks in Data Center

- Branch permissions prevent unauthorized Git operations or branch updates.
- Merge checks prevent PR merges if conditions are unmet.
- Repository permissions define the user's baseline access.
- Branch permissions apply after project/repository permissions to narrow access on specific branches.

For example: a user has repository Write access but no commit access to `main` due to branch permissions. The user can still push to feature branches and create PRs if other permissions allow.

## 8. Verification Practice: Scenarios That Must Be Blocked

Run each test with the appropriate user. Save terminal output, PR URLs, or screenshots as evidence.

### 8.1. Test 1 — Developer Pushes Directly to main

Sign in or use credentials of a user in `developers` who is not in any exemption group.

```bash
git switch main
printf "Direct write attempt\n" >> lab.txt
git add lab.txt
git commit -m "Try direct push to protected main"
git push origin main
```

**Expected result:** Bitbucket rejects the push due to the branch restriction/permission. The local commit may still exist; what must be proven is that remote `main` was not updated.

Re-check the remote:

```bash
git fetch origin
git log origin/main --oneline -5
```

Record:
- Acting user.
- Timestamp.
- Target branch.
- Git error message.
- SHA of `origin/main` before and after the test.

### 8.2. Test 2 — Developer Cannot Merge PR into main

1. Create a PR from `feature/lab-change` to `main`.
2. Ensure the developer is not in a group with merge access.
3. Open the PR with the developer account.
4. Attempt to click Merge if the UI shows the button.
5. Record the permission denied message or disabled merge state.

**Expected result:** the developer cannot merge into `main`. The developer can still create PRs and participate in reviews.

If the Merge button still works, check:
- Does the rule apply to the right branch `main`?
- Is the user in an exemption group?
- Does the user have Admin or special privileges?
- Does another rule permit merging?
- Are project-level and repository-level rules conflicting?

### 8.3. Test 3 — Force Push to a Protected Branch

Run only on the sandbox branch configured with the anti-history-rewrite rule. Create a non-fast-forward local commit using the test branch and prepare a recovery point.

```bash
git switch lab-protected
git log --oneline -3

# Create a new commit and push normally so the actor has write access.
git commit --allow-empty -m "Prepare history rewrite test"
git push origin lab-protected

# Replace the SHA of the pushed commit with a different commit.
git commit --amend --no-edit --allow-empty

# Run only on the confirmed sandbox branch:
git push --force-with-lease origin lab-protected
```

**Expected result:** Data Center with the `Prevent rewriting history` restriction rejects the force push. The actor must have normal push permission so the test isolates the history rewrite rule.

Cloud branch restrictions primarily restrict write access; if the actor lacks write access, the force push will be rejected due to missing write permission rather than an independent anti-history-rewrite restriction. If the workspace has no separate control, document this as a limitation of the current Cloud policy.

### 8.4. Test 4 — Deleting a Protected Branch

Use only a recreatable lab branch, never production `main`:

```bash
git push origin --delete lab-protected
```

**Expected result:** Data Center with the `Prevent deletion` restriction rejects the operation. On Cloud, an actor without branch write access is blocked; an actor permitted to write to the branch may be able to delete or rewrite history depending on Cloud permissions. Confirm the branch still exists with:

```bash
git ls-remote --heads origin lab-protected
```

If the branch is deleted successfully, check whether the restriction applies to that branch name/tag pattern and whether the user is exempted.

### 8.5. Test 5 — PR Missing Approvals

1. Create a PR into `main`.
2. Do not have reviewers approve.
3. Attempt to merge using a user with merge access.
4. Observe merge checks.

**Expected result:**
- Data Center: the `Minimum approvals` merge check blocks the merge.
- Cloud Premium: the merge check blocks the merge if enforcement is enabled.
- Non-enforced Cloud plan: the UI may only warn; record this as a warning, not a hard block.

### 8.6. Test 6 — PR with Failed or Missing Build

1. Create a PR into a branch requiring a build.
2. Cause the pipeline test to fail or leave it unrun.
3. Ensure the latest commit has no successful build status.
4. Attempt to merge using an authorized merger.

**Expected result:** the merge check requiring a successful build fails. Data Center or Cloud Premium enforcement must block the merge; unenforced Cloud plans only warn.

Then run the pipeline to success and verify the build status attaches to the exact latest commit. If an old status remains attached to an earlier commit, the check must remain unmet.

### 8.7. Test 7 — PR with Unresolved Tasks

1. Add a task to the PR.
2. Leave the task unresolved.
3. Attempt to merge.
4. Record the merge check state.
5. Resolve the task and re-check.

**Expected result:** the PR is blocked if the no-unresolved-tasks policy is enforced. On non-enforced Cloud plans, the check may only warn.

### 8.8. Test 8 — Reviewer Requested Changes

1. Reviewer opens the PR and selects `Changes requested`.
2. PR author attempts to merge.
3. Observe the `No changes requested` merge check.
4. Author updates code and reviewer re-reviews.
5. Reviewer approves or clears `Changes requested` per workflow.

**Expected result:** the PR fails eligibility while `Changes requested` remains active. Depending on Cloud configuration, this status may be a warning or a hard block.

## 9. Proving the Valid Path

Once negative tests are recorded, execute the positive path:

1. Developer creates or updates `feature/lab-change`.
2. Pushes the feature branch successfully.
3. Opens a PR targeting `develop` or `main`.
4. Assigned reviewers read the diff and approve.
5. Resolves all PR tasks.
6. Runs the pipeline and confirms the build for the latest commit succeeds.
7. Ensures no `Changes requested` remain.
8. Uses an authorized maintainer to perform the merge.
9. Verifies the destination branch contains the merge commit or commit per chosen merge strategy.
10. Saves the PR URL, commit SHA, and build URL.

The positive path matters because an overly strict policy can block legitimate changes too. The goal is to block only wrong actions while keeping normal workflows running smoothly.

## 10. Test and Evidence Matrix

| ID | Actor | Action | Expected Result | Evidence |
| --- | --- | --- | --- | --- |
| BR-01 | Developer | Push directly to main | Rejected | Git error, main SHA |
| BR-02 | Developer | Merge PR into main | Rejected if lacking merge access | PR URL, permission message |
| BR-03 | Branch writer | Force push protected branch | DC: blocked by Prevent rewriting history; Cloud: lacking branch write blocked by write permission, not a separate anti-rewrite control | Git error, restriction screenshot |
| BR-04 | Developer | Delete protected branch | DC: blocked by Prevent deletion; Cloud: developer without branch write is blocked | Git error, branch still exists |
| MC-01 | Merge-capable user | Merge PR without approvals | Blocked if check enforced | Merge check panel |
| MC-02 | Merge-capable user | Merge PR with failed build | Blocked if check enforced | Build status, merge panel |
| MC-03 | Merge-capable user | Merge PR with open task | Blocked if check enforced | PR task, merge panel |
| MC-04 | Merge-capable user | Merge PR with Changes requested | Blocked if check enforced | Reviewer state |
| POS-01 | Developer | Push feature branch | Succeeds | Git push output |
| POS-02 | Reviewer | Approve PR | Succeeds | PR activity |
| POS-03 | Maintainer | Merge eligible PR | Succeeds | Merge result, commit SHA |
| IAM-01 | Auditor | Push to feature branch | Rejected | Git error |
| ADM-01 | Branch admin | View/edit branch rules | Permitted | Settings screenshot |

For each test, record both the policy configuration and the acting user. If a test is blocked for a reason other than the intended control, mark it **INCONCLUSIVE** and re-run with the right actor.

## 11. Diagnosing Unexpected Test Results

### 11.1. Developer Can Still Push to main

Check:
- Does the rule target the exact repository and branch name?
- Is the branch named `main`, `master`, or another pattern?
- Is the developer in an exception group?
- Is a project-level rule interfering?
- Does another branch rule permit writes?
- Does the user have Admin permission or an exempted access key?
- On Data Center, did you enable `Prevent changes without a pull request` or only configure `Prevent branch creation`?

If direct pushes are still permitted, PR merge checks can be bypassed. Lock down direct writes before signing off on the PR policy.

### 11.2. PR Lacks Approvals but Still Merges

Check:
- Is the merge check enabled?
- Does the check apply to the destination branch or the source branch?
- Are default reviewers configured properly?
- Did the PR author self-approve and did the system count that approval?
- Does the Cloud plan support enforcement?
- Is `Prevent a merge with unresolved merge checks` enabled on Cloud?
- Is a Data Center repository overriding project-level merge checks?

On Cloud, approvals by the PR author do not count toward required approvals according to merge check documentation. Ensure the tester is an independent reviewer.

### 11.3. Build Check Does Not Receive Status

Check:
- Did the pipeline run on the latest commit?
- Was the build status published to the exact commit SHA?
- Is the integration sending status to the right workspace/repository?
- Is an old failed build still attached to the current commit?
- How many successful builds does the check require?
- Did the PR source branch just change so the previous status no longer applies?

Do not disable the merge check to bypass a pipeline error before determining why the status was not recorded.

### 11.4. Data Center Branch Rule Does Not Block Branch Creation

This may be expected behavior. Data Center branch permissions focus on updating existing branches/tags. To block creating new branches matching a pattern, add the `Prevent branch creation` restriction. Test branch creation and updates separately to prove each rule.

### 11.5. Project and Repository Rules Differ

If the project has rules applying to all repositories, a repository may inherit them or add extra restrictions. Inspect all levels:
- Global/project permissions.
- Project branch permissions.
- Repository permissions.
- Repository branch permissions.
- Group memberships and exceptions.

Do not delete a project-level rule just to make a lab repository pass. Determine the intended scope and modify rules at the proper level.

### 11.6. Overlapping Branch Patterns

A rule for `main` and a rule for `*` can both apply to `main`. Specific rules and wildcard rules may yield unexpected outcomes if users/groups appear in both. Check all patterns matching a branch and test with each actor; avoid creating broad wildcard rules without understanding rule precedence/interactions.

## 12. Restoring the Environment After the Lab

After saving evidence:

1. Verify `main` still holds the baseline commit SHA or the recorded positive-path commit.
2. Verify no test branches remain with unintended changes.
3. Delete test PRs if required by lab policy.
4. Delete test branches using an admin account once evidence is no longer needed.
5. Keep or remove branch restrictions depending on the sandbox repository's purpose.
6. Revoke temporary tokens and test account credentials if created separately.
7. Document enabled rules and responsible owners.
8. Do not delete the sandbox repository before submitting evidence or completing review.

If the lab serves as a training template, the repository and restrictions can be kept for future learners. Reset test data using a separate checklist before each class.

## 13. Extended Exercises

### 13.1. Pattern-Based Branch Protection

Create rules for:
- `release/*`
- `hotfix/*`
- `feature/*`

Verify branches `release/2.0` and `hotfix/security-fix` receive the right rules. Check a branch that does not match the patterns to prove rules do not apply out of scope.

### 13.2. Bot Permissions

Create a CI service account:
- Has repository Read permission.
- Can publish build status per the integration used.
- Has no permission to merge into `main`.
- Cannot modify branch restrictions.

Prove the bot can report successful builds but cannot merge or push directly to `main`.

### 13.3. Comparing Project-Level and Repository-Level Rules

Create two sandbox repositories in the same project:
- Repository A inherits project branch restrictions.
- Repository B adds repository-level rules.

Verify how project-level changes affect A and B. If repository-level overrides are permitted, document the differences. On Data Center, check inherit/override states for merge checks.

### 13.4. Writing a Branch Protection Policy

Write a one-page policy for your team covering:
- Which branches are protected.
- Who has direct write access.
- Who can merge via PR.
- Number of approvals.
- Mandatory build checks.
- Tasks and changes requested.
- How emergency hotfixes are handled.
- Who can grant exemptions.
- How exceptions are reviewed/audited.

## 14. Lab Report Template

```text
Lab: Branch protection and blocked-operation proof
Repository: [workspace/repository]
Platform: [Bitbucket Cloud / Data Center]
Plan/version: [plan or version]
Date: [date]
Operator: [name]

Actors:
  Branch admin: [user/group]
  Release maintainer: [user/group]
  Developer: [user/group]
  Reviewer: [user/group]
  CI bot: [identity]
  Auditor: [user/group]

Branch policy:
  main:
    direct_write: [restricted to]
    merge_via_pr: [allowed actors]
    approvals: [number]
    successful_builds: [number]
    unresolved_tasks: [blocked / warning]
  develop:
    direct_write: [policy]
    merge_via_pr: [allowed actors]
  release_pattern:
    pattern: [pattern]
    restrictions: [list]

Evidence:
  BR-01 direct push: [blocked / passed unexpectedly / inconclusive]
  BR-02 unauthorized merge: [blocked / passed unexpectedly / inconclusive]
  BR-03 force push: [blocked / passed unexpectedly / inconclusive / not supported]
  BR-04 branch deletion: [blocked / passed unexpectedly / inconclusive]
  MC-01 missing approval: [blocked / warning / passed]
  MC-02 failed build: [blocked / warning / passed]
  MC-03 unresolved task: [blocked / warning / passed]
  MC-04 changes requested: [blocked / warning / passed]
  POS-01 feature push: [passed / failed]
  POS-02 review approval: [passed / failed]
  POS-03 authorized merge: [passed / failed]

Evidence links:
  Git output: [path or URL]
  Pull requests: [URLs]
  Build runs: [URLs]
  Settings screenshots: [paths]

Exceptions:
  [actor, scope, reason, approver, expiry]

Result:
  [PASS / FAIL / INCONCLUSIVE]
  Gaps: [list]
  Remediation owner: [name]
  Due date: [date]
```

## 15. Self-Check Questions

1. How do repository permissions differ from branch restrictions?
2. Why should developers with repository Write still not have direct write access to `main`?
3. Which two stages do branch permissions and merge checks control?
4. Why can direct pushes bypass pull request merge checks?
5. When should you use a branch name versus a branch pattern?
6. How do project-level branch restrictions affect repositories in a project?
7. Who should have permission to merge into `main`?
8. Why might an author's approval not count toward minimum approvals?
9. How do merge checks on a non-enforced Cloud plan differ from Premium?
10. How can you prove a merge check actually hard-blocks?
11. Do Data Center branch permissions automatically block branch creation?
12. Which Data Center restriction blocks direct pushes and enforces PR usage?
13. How do you prevent force pushes and branch deletion?
14. Why must tests be run with a developer account instead of an admin account?
15. Why should a CI bot not be given Admin permission?
16. If a PR lacks a build status, what should you inspect?
17. When project-level and repository-level rules differ, what must be examined?
18. What evidence suffices to prove direct pushes are blocked?
19. Why is a positive-path test necessary after negative tests?
20. When should you mark a test INCONCLUSIVE instead of PASS?

## 16. Completion Checklist

- [ ] Created sandbox repository and recorded baseline.
- [ ] Prepared actors with distinct roles.
- [ ] Distinguished repository permissions, branch restrictions, and merge checks.
- [ ] Protected `main` with a direct-write restriction.
- [ ] Restricted merge access via pull requests.
- [ ] Applied branch patterns to release branches.
- [ ] Configured approvals, build status, unresolved tasks, and changes requested.
- [ ] Understood that Cloud plans without enforcement may only show warnings.
- [ ] Enabled `Prevent a merge with unresolved merge checks` if using Cloud Premium and hard-blocking is needed.
- [ ] Understood Data Center `Prevent changes without a pull request`, `Prevent rewriting history`, and `Prevent deletion`.
- [ ] Tested `Prevent branch creation` separately on Data Center.
- [ ] Proved direct pushes to `main` are rejected.
- [ ] Proved actors without merge access cannot merge PRs.
- [ ] Proved force push and deletion are blocked in the sandbox or documented platform differences.
- [ ] Tested PRs missing approvals/builds/tasks and recorded block vs. warning.
- [ ] Proved the positive path still works.
- [ ] Saved Git output, PR URLs, build results, and settings screenshots.
- [ ] Checked exceptions and inherited permissions.
- [ ] Restored or retained the lab as intended and recorded the final state.

**Conclusion:** Effective branch protection requires combining repository permissions, branch restrictions/permissions, and merge checks. Direct writes to critical branches must be controlled so pull request policies cannot be bypassed. After configuration, test with real actors: developer pushing, maintainer merging, reviewer approving, and CI publishing build status. Conclude a policy passes only when evidence covers both blocked scenarios and valid workflows. On Bitbucket Cloud, distinguish merge check warnings from hard enforcement by plan; on Data Center, verify both the `Prevent branch creation` restriction and project-inherited merge checks.

## Official References

- [Use branch permissions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Configure a project's branch restrictions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Suggest or require checks before a merge — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Pull request and merge settings — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Merge a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Why a pull request is merged despite failing the merge checks? — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/)
- [Merge checks comparison between Bitbucket Server vs Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/merge-checks-comparison-between-bitbucket-server-vs-bitbucket-cloud/)
- [Using branch permissions — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/using-branch-permissions-1904480508.html)
- [Checks for merging pull requests — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/checks-for-merging-pull-requests-1904480398.html)
- [Branches — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/branches-1904480067.html)
