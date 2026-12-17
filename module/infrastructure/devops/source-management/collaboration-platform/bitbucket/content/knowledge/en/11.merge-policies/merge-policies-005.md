# Configuring Required Approvals, Unresolved Tasks, and Build Results

> **Module:** `COLLABORATION_BITBUCKET` — learn to organize collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code reviews; combine merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage code changes and team releases.  
> **Chapter:** Merge Policies  
> **Scope:** **Bitbucket Cloud**. The guide uses illustrative repository `checkout-api` in workspace `acme-engineering` with destination branch `main`. UI labels and mandatory enforcement capabilities depend on admin permissions and service plan; do not apply verbatim to Bitbucket Data Center.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **merge checks** are and distinguish warnings from **mandatory** conditions before merging a pull request (PR).
2. Configure **minimum number of approvals**, **no unresolved PR tasks**, and **minimum successful builds on the last commit** for a branch/branch group.
3. Understand how PR author self-approval, default reviewers, `Changes requested` status, and source branch updates affect the checklist.
4. Distinguish **tasks**, comments, and reviews; create, handle, and verify unresolved tasks.
5. Connect Bitbucket Pipelines or an approved CI system so Bitbucket records build statuses against the exact commit.
6. Test policies across scenarios with missing approvals, open tasks, failed/in-progress builds, and valid PRs.
7. Combine merge checks with **branch restrictions** to restrict direct pushes bypassing the review workflow.

## 1. Where Do Merge Checks Fit in the Collaboration Workflow?

Development teams generally do not want a change merged into `main` just because someone clicked **Merge**. Before integration, someone else must review the change, issues logged as tasks must be resolved, and automated tests must pass.

Bitbucket Cloud provides **merge checks**: conditions displayed in the PR's merge checklist. Conditions can be **advisory (recommended)** for the merger or **mandatory (enforced)** when the plan and configuration allow.

```mermaid
flowchart TD
    A["Developer pushes branch and opens PR"] --> B["Bitbucket displays Merge checklist"]
    B --> C{"Enough approvals?"}
    C -- "No" --> D["Reviewer inspects and approves"]
    D --> C
    C -- "Yes" --> E{"Any unresolved PR tasks?"}
    E -- "Yes" --> F["Author fixes, reviewer verifies and resolves"]
    F --> E
    E -- "No" --> G{"Latest commit build status passing?"}
    G -- "No" --> H["Fix code/CI, rerun and check status"]
    H --> G
    G -- "Yes" --> I{"Has permission and no merge conflicts?"}
    I -- "No" --> J["Resolve permissions/branch restriction/conflict"]
    J --> I
    I -- "Yes" --> K["Merge PR per policy"]
    K --> L["Post-merge CI / release / branch cleanup"]
```

This diagram shows the **desired workflow**. On plans/configurations with advisory-only merge checks, Bitbucket may still permit merging even with checklist warnings; in that case, you must not claim the product technically blocks merges.

### Three Core Conditions

| Condition | What Does It Check? | Example for `main` |
| --- | --- | --- |
| **Minimum number of approvals** | The PR has the minimum approvals from eligible reviewers | At least **2** approvals |
| **No unresolved pull request tasks** | Zero PR tasks remain open | **0** unresolved tasks |
| **Minimum number of successful builds for the last commit with no failed builds and no in progress builds** | The latest commit on the source branch has enough passing build statuses and zero failed/in-progress statuses | At least **1** successful build, **0** failed, **0** in progress |

These numbers are **suggested policies for learning**, not Bitbucket defaults. A small repository may require one approval; a payment or release repository may set higher thresholds and add more conditions. Always follow actual security policies and reviewer capacity.

## 2. Control Layers to Distinguish

| Control Layer | What Is It For? | What It Cannot Do Alone |
| --- | --- | --- |
| **Repository/project permissions** | Read, Write, Admin rights and access scope | Does not prove code was reviewed or builds passed |
| **Branch restrictions** | Defines who can push, merge via PR, or alter the destination branch | Does not replace approval/task/build counts |
| **Merge checks** | Recommends or requires conditions before merging a PR | Does not protect against a direct `git push` to the branch if direct push remains allowed |
| **Default reviewers / Code owners** | Automatically invites designated reviewers | Being added as a reviewer does not equal approving |
| **Bitbucket Pipelines / external CI** | Runs tests, lints, builds, and publishes build statuses | A green build does not prove design or security was reviewed |
| **Deployment controls** | Governs staging/production environments, approvals, rollbacks | PR MERGED does not mean production deployed successfully |

**Risk example:** a team configured merge checks requiring two approvals, yet someone with Write access was still permitted to push directly to `main`. They can merge locally and push commits directly; PR checks do not run for that push. Therefore, to enforce consistent review workflows, combine merge checks with **restricting direct pushes** via branch restrictions. Atlassian has a dedicated article analyzing cases where a PR shows MERGED because commits were pushed directly despite failing merge checks.

## 3. Prerequisites and Roles

Before configuring:

- Have a **Bitbucket Cloud repository** using pull requests.
- The operator holds **repository admin permission** to edit branch restrictions and merge checks at the repository level. If configuring at the project level, project admin permission is required.
- Clearly identified the **destination branch** (`main`, `develop`, or a pattern like `release/*`) and each branch's risk level.
- Have at least enough reviewers to satisfy the policy (e.g., two independent reviewers if requiring two approvals); they need read access to the PR.
- If requiring builds: Pipelines or an external CI system is connected, runs on PRs/commits, and reports build status back to Bitbucket.
- Verified the **service plan**: advisory merge checks are widely available; **Prevent a merge with unresolved merge checks** to block merging when unmet requires **Bitbucket Cloud Premium**.
- Team agrees on what counts as passing, who handles failures, and how emergencies are handled under control.

Do not change policies on production repositories without administrative approval. Practice should start on a test repository or test branch per granted permissions.

### Practical Roles

- **Developer/author:** creates branches, opens PRs, fixes code and CI, resolves assigned items.
- **Reviewer:** reads diffs, comments, creates tasks, approves or requests changes.
- **Repository admin:** configures branch restrictions and merge checks on the repository.
- **Workspace/project admin:** administers broader policies and organization-level features.
- **CI maintainer:** ensures pipelines or build services report statuses on the exact commit with secure credentials.

Someone with merge permission **is not necessarily** allowed to edit merge checks. Conversely, holding admin access does not mean skipping reviews in daily work.

## 4. Configuring Merge Checks in Bitbucket Cloud

The steps below follow Atlassian's **Suggest or require checks before a merge** documentation. Exact button names may differ slightly in the current UI.

### Step 1 — Open Branch Restrictions

1. Sign in to Bitbucket Cloud and open the target repository, e.g., `checkout-api`.
2. Next to the repository name in the sidebar, select **More actions (…) → Settings**.
3. Under **Workflow**, open **Branch restrictions**.
4. Select **Add a branch restriction**.
5. Under **Branch or pattern**, enter the exact destination branch name, such as `main`. Do not use `feature/*` if the goal is protecting merges **into `main`**.

Patterns can match multiple branches, but match scope must be verified. `main` and `release/*` do not share the same risk profile or release cadence; configure per policy layer.

### Step 2 — Configure Branch Permissions

In **Branch permissions**:

- **Write access:** restrict who can push directly to `main` per company workflow; avoid letting all developers push directly if all changes must go through PRs.
- **Merge access via pull requests:** specify which users/groups can merge PRs into `main` under clear access policies.
- Do not grant extra admin rights or relax restrictions for unapproved users just to make a demo work.

**This is critical to prevent bypasses:** merge checks apply to PR merge actions; if direct push stays wide open, the policy has an operational gap.

### Step 3 — Select the Three Merge Checks

In **Add merge checks** or the **Merge settings** tab (depending on UI):

1. Enable **Minimum number of approvals** → select **2**.
2. Enable **No unresolved pull request tasks**.
3. Enable **Minimum number of successful builds for the last commit with no failed builds and no in progress builds** → select **1**.
4. Re-check branch/pattern, Write and Merge permissions, then select **Save**.

Target configuration summary example:

```text
Repository: checkout-api
Target branch/pattern: main

Branch permissions:
  Direct write: restricted to approved maintainers
  Merge via PR: approved merge group

Merge checks:
  Minimum number of approvals: 2
  No unresolved pull request tasks: enabled
  Minimum successful builds on last commit: 1
  No failed builds on last commit: required by build check
  No in-progress builds on last commit: required by build check

Enforcement:
  Prevent merge with unresolved checks: enable only if Premium is available
```

**This is a configuration summary for learning, not a YAML file Bitbucket reads automatically.** Built-in merge checks are configured under **Branch restrictions** via UI/admin API, not through `bitbucket-pipelines.yml` or `.bitbucket/CODEOWNERS`.

### Step 4 — Enforce Blocking if Using Premium

If your workspace uses **Bitbucket Cloud Premium**, an authorized admin can enable **Prevent a merge with unresolved merge checks**. Once enabled properly, mergers cannot merge the PR while any configured merge checks remain unmet.

Related Premium features:

- **Reset approvals when the source branch is modified:** requires reviewers to re-approve whenever the source branch changes.
- **Keep approvals if there is no change to the diff in the pull request:** can preserve approvals if source changes do not alter the reviewable diff, per Premium settings.
- **Prevent a merge with unresolved merge checks:** enforces the checklist as mandatory.

**Do not confuse** a checklist row showing a warning icon with a blocked merge. On plans lacking enforcement, many checks are **advisory only**; the team must rely on merge operators following the checklist and manual verification.

### Step 5 — Verify on an Actual PR

1. Create a test PR from a new branch into `main`.
2. Open the PR page and view the **Merge checklist**/right-hand panel; locate approvals, tasks, and builds.
3. Compare counts and statuses against your saved policy.
4. Use the test scenarios in Section 10 to confirm warnings or merge blocking behave as expected.
5. Record the destination branch, applied rule, service plan, and test results.

**Never conclude a configuration works simply because you clicked Save.** Verifying with intentionally unmet conditions on a PR is what confirms actual workspace behavior.

## 5. Check 1: Minimum Number of Approvals

Reviewers can comment, create tasks, **Approve**, or mark **Changes requested**. Only certain actions count toward **Minimum number of approvals**.

### 5.1. What Does "Two Approvals" Mean?

When set to **2**:

- The PR must receive at least two eligible approvals for this item to pass.
- **A PR author can approve their own PR, but per Atlassian documentation that approval does not count** toward the merge check's required approval count.
- Being added to the reviewers list **does not count** merely because they were invited.
- Text comments like "LGTM" or emoji reactions do not substitute for clicking **Approve** in Bitbucket.
- One person cannot produce two independent approvals by clicking approve multiple times.

Example:

| Review State | Counted Approvals | Result for `>= 2` Check |
| --- | ---: | --- |
| No reviewer has approved | 0 | Fails |
| Reviewer A approves | 1 | Fails |
| Reviewers A and B approve | 2 | Passes (assuming no other failing checks) |
| Author approves + Reviewer A approves | 1 | Fails |
| A and B approved, then source branch changes | Depends on approval reset policy | Re-check on new commit/diff |

### 5.2. Default Reviewers vs. Code Owners

Bitbucket offers mechanisms to automatically invite reviewers:

- **Default reviewers:** configures default reviewers for PRs.
- **Code owners:** selects reviewers based on changed file paths from `.bitbucket/CODEOWNERS`.
- **Manual reviewers:** added manually by the PR author or authorized users.

Reviewer-selection mechanisms do not replace the approval-count check. To require **a certain number of approvals from default reviewers**, Bitbucket Cloud provides a separate check: **Minimum number of approvals from default reviewers**. This differs from "any two approvals" and still does not inherently guarantee every Code owner has approved.

### 5.3. No Changes Are Requested

The **No changes are requested** check is separate from approvals and unresolved tasks:

- Reviewers choose **Changes requested** to indicate the change is not yet acceptable.
- A PR with enough approvals but an active request for changes must be addressed per policy.
- If enabled, Bitbucket reports the check as unmet while any reviewer still requests changes.
- You can use **Reset requested changes when the source branch is modified** if aligned with your workflow, but never assume a new commit automatically resolves every comment.

**Principle:** merge checks are a minimum guardrail; review quality still requires inspecting diffs, tests, operability, security posture, and real impact.

## 6. Check 2: No Unresolved Pull Request Tasks

A PR **task** is a trackable work item with completion status, typically created from a comment or the PR Tasks panel. A task is not the same as an ordinary comment.

| Object | Meaning | Affects `No unresolved pull request tasks`? |
| --- | --- | --- |
| Ordinary comment | Remarks, questions, discussion | **No**, unless converted into a task |
| Unresolved task | An item requiring action or confirmation | **Yes**: check fails |
| Resolved task | Task marked resolved in the PR | **No** longer counted as unresolved |
| Reviewer requests changes | Overall reviewer status | Evaluated by the separate `No changes are requested` check |
| Build failed | CI status | Evaluated by the build check, not tasks |

### 6.1. Creating Tasks During Review

On the PR page:

1. Open the diff/Files changed tab and select the problematic code.
2. Write a concrete comment: location, risk, completion criteria, and suggested fix if any.
3. Choose **Create task** on the comment or highlight text to create a task, depending on UI.
4. Clearly communicate who will handle it; the author fixes code on the source branch and pushes commits.
5. After verifying the fix, an authorized user clicks **Resolve** on the task.

Per Atlassian documentation, users with **Read** or higher can create tasks from comments; reviewers can create and resolve tasks, while authors/admins have broader task management capabilities. Exact permissions depend on role and UI.

### 6.2. Do Not Just Reply "Fixed"

Suppose a reviewer creates a task:

```text
File: src/payments/retry.ts

Task: Add a retry count limit and unit test for timeout errors.
Completion criteria: No infinite retries; timeout test passes in CI.
```

The author replying "Fixed" and pushing a commit is **the implementation step**, yet the task may remain unresolved. You must:

- Verify the commit/diff actually addressed the request.
- Check relevant tests if needed.
- Click **Resolve task** (or equivalent action) to close its status.
- Verify the Merge checklist updates **No unresolved pull request tasks** to passing.

**Never falsely resolve tasks** just to clear policy. If reviewer and author disagree on a requirement, record the decision and owner in the PR before resolving.

### 6.3. Checking Tasks Across Old and New PRs

Tasks belong to the discussion on a specific PR. When opening a new PR to replace a declined one, never assume tasks or approvals from the old PR automatically carry over. Reviewers must inspect the current changes.

## 7. Check 3: Successful Builds on the Latest Commit

This is the easiest part to misconfigure because **build** can mean different things:

- A **Bitbucket Pipelines pipeline** running when a PR is created or the source branch is pushed.
- A build from **Jenkins, GitHub Actions, CircleCI**, or another CI posting build status to Bitbucket.
- A job inside a pipeline; **multiple steps do not necessarily create multiple independent build statuses**.
- A build status tied to a specific **commit SHA**, not the "most recent result across the repository."

### 7.1. Which Commit Does the Check Inspect?

The official check is named:

**Minimum number of successful builds for the last commit with no failed builds and no in progress builds.**

The system inspects **the latest commit on the PR's source branch**. If configured to require one successful build:

1. The last commit must have **at least 1 SUCCESSFUL build status**.
2. There must be zero **FAILED** build statuses on that commit.
3. There must be zero **INPROGRESS** build statuses on that commit.

A green build on an older commit in the PR **is not enough** if the author just pushed a new commit whose CI hasn't finished. Conversely, a passing pipeline on `main` does not substitute for the build status of the source branch's last commit.

| Last Commit on Source Branch | Observed Build Statuses | Check `>= 1` successful + no failed/in-progress |
| --- | --- | --- |
| `a1b2c3` | 1 × SUCCESSFUL | Passes |
| `a1b2c3` | No status | Fails |
| `a1b2c3` | 1 × INPROGRESS | Fails |
| `a1b2c3` | 1 × FAILED | Fails |
| `a1b2c3` | 1 × SUCCESSFUL and 1 × FAILED | Fails |
| `a1b2c3` | 2 × SUCCESSFUL and 1 × INPROGRESS | Fails |
| `d4e5f6` (new commit) | Green status exists only on older commit `a1b2c3` | Fails for new commit |

**Do not confuse passing build count with step count in a pipeline.** If a pipeline runs 4 scripts—`npm ci`, `npm run lint`, `npm test`, `npm run build`—that does not mean Bitbucket records 4 successful build statuses. Inspect the PR's **Builds** panel in practice before setting thresholds.

### 7.2. Minimal Bitbucket Pipelines Configuration

For a Node.js app with `package.json`, a lockfile, and corresponding scripts, `bitbucket-pipelines.yml` at the repository root might look like:

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Validate pull request
          caches:
            - node
          script:
            - npm ci
            - npm run lint
            - npm test
            - npm run build
```

**This is a learning example, not a ready-to-run config for every project.** Keep only commands defined in `package.json`, match the project's runtime version, and protect secrets with proper CI mechanisms. Pipelines must be enabled and authorized to run; self-hosted runners must be configured separately if used.

After pushing the branch and opening the PR:

1. Open the PR and check **Builds** in the sidebar or the build status column in the **Commits** tab.
2. Open the latest build and verify the **commit SHA** it is attached to.
3. Confirm all required jobs pass and the last commit's status is recorded by Bitbucket.
4. If a build fails, inspect logs and fix the issue; never solve it by deleting tests or skipping checks.
5. Push the fix commit or rerun per workflow and **re-inspect all statuses** attached to the evaluated commit.

If the project has not enabled Pipelines or connected external CI, a build requirement check will cause PRs to fail for **missing status**, even if the code appears to work on the author's laptop.

### 7.3. External CI and the Build Status API

Bitbucket lets external CI systems publish build statuses via integrations or the **Commit Status REST API**. When a single commit has multiple build statuses, the merge check evaluates all relevant statuses—not just the newest row in the UI.

For example, an integration creates three statuses on commit `abc123`:

```text
key=unit-tests        state=SUCCESSFUL
key=integration-test  state=FAILED
key=lint              state=SUCCESSFUL

Merge check result: FAILS because FAILED is still present.
```

When a job is retried, the system should update **the exact same job/check key** per integration design so the old failed status for that job is replaced once it actually succeeds. Never publish a brand-new key on every retry and leave old FAILED statuses behind; doing so can keep the PR blocked even after retries succeed. **Never post fake SUCCESSFUL statuses** or use overly broad API credentials to bypass merge checks.

Reference: [Atlassian KB — Merge check fails when commit build statuses are created via API](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-merge-check-functionality-doesnt-work-for-commit-build-status-updated-through-api/).

### 7.4. When Commits Contain `[skip ci]`

A commit containing `[skip ci]` or `[ci skip]` may not produce a new pipeline build status as expected. If `main` requires at least one successful build on **the PR's last commit**, skipping CI can leave the check unmet. Do not attempt to bypass testing using `[skip ci]` on sensitive PRs. Follow policy to produce a reliable build status or use an organization-approved verification path.

### 7.5. Should You Require Two Successful Builds?

Choose a threshold of **2** only when pipelines/integrations **genuinely publish two independent, meaningful statuses**—such as tests and security scans—and the team has verified both update on the right commit. If only one pipeline status exists, a threshold of two will stall every PR.

If you want to guarantee **one specific test** or **one specific security check** passed, counting two statuses alone does not prove which check ran. You may need CI design, custom merge checks, or additional controls to verify the exact required check name/status.

## 8. Advisory vs. Mandatory: Check Your Service Plan

Bitbucket Cloud provides **advisory** merge checklists broadly. With **Premium**, admins can enable **Prevent a merge with unresolved merge checks** to enforce all configured checks.

| Scenario | Advisory Checks Only | Premium with Enforcement Enabled |
| --- | --- | --- |
| PR missing 1 approval | Displays warning; authorized user can still merge | Blocks merge until approvals are met |
| PR has 1 unresolved task | Displays warning | Blocks merge until task is resolved |
| Last commit has failed build | Displays warning | Blocks merge until build check passes |
| No CI result exists | May warn about missing build | Blocks merge if build check is mandatory |
| User allowed to push directly to `main` | PR checks do not govern direct pushes | **Still** does not govern direct pushes; branch restriction required |

**Having Premium does not turn every check on automatically.** You must configure the checks, enable enforcement, and test. If your current plan does not support enforcement, some items remain warnings—the team must rely on review discipline, limiting who can merge, merge audits, and evaluating a plan/feature upgrade for technical enforcement.

### Can PRs Auto-Merge When Builds Pass?

Bitbucket Cloud offers **Allow automatic merge when builds pass** in supported cases. When other conditions already pass, an authorized user can trigger merge while builds are still running; the system executes the merge once builds pass, or cancels if a build fails. This is **not** a way to skip approvals/tasks. For tightly controlled repositories, verify this feature and its exact active conditions before enabling it.

## 9. Combining Branch Permissions with Merge Checks

Without restricting direct pushes, the following operations can update `main` without clicking Merge on the PR:

```bash
# Risk illustration only — DO NOT execute on real repositories
git switch main
git merge feature/example
git push origin main
```

These commands are **not bypass instructions**: the purpose is identifying configuration gaps. If a user can push directly, a locally merged commit can be pushed to the remote and Bitbucket may mark the related PR MERGED even though its PR checklist failed. **Prevent this** with branch restrictions limiting direct writes and requiring changes via PR on sensitive branches.

### Sample Control Matrix

| Role | Direct Push `main` | Merge PR into `main` | Notes |
| --- | --- | --- | --- |
| Regular developer | No | Per approved group, once checks pass | Creates feature branches and PRs |
| Reviewer | No by default | Only if granted Merge access | Approving does not grant Merge |
| Maintainer/release owner | Per policy, generally tightly restricted | Yes, after checks | Manages releases and incidents |
| Workspace/repository admin | May hold higher rights | Per permissions and policy | Not automatically exempt from security workflows |
| CI runner/automation | No by default | Only per approved task | Uses least-privilege credentials |

For `release/*` or `hotfix/*`, policies may differ: designated release owners and clear emergency workflows. **Never delete branch restrictions to work around ordinary build failures.**

## 10. Testing Configurations with a Scenario Matrix

Do not test a policy using only a passing PR. Intentionally create **failing scenarios** in a test repository to verify warnings or enforcement.

Suppose `main` is configured with:

- `Minimum approvals = 2` (author self-approval excluded).
- `No unresolved PR tasks`.
- `Minimum successful builds on last commit = 1`, no FAILED or INPROGRESS.
- `Prevent merge with unresolved checks` if Premium is available and enabled.
- Direct pushes to `main` restricted.

| Scenario | Counted Approvals | Unresolved Tasks | Last Commit Build Statuses | Outcome |
| --- | ---: | ---: | --- | --- |
| A. New PR, unreviewed | 0 | 0 | 1 SUCCESSFUL | Fails: missing approvals |
| B. One reviewer approves | 1 | 0 | 1 SUCCESSFUL | Fails: short 1 approval |
| C. Author + one reviewer approve | 1 | 0 | 1 SUCCESSFUL | Fails: author approval not counted |
| D. Two reviewers approve, task open | 2 | 1 | 1 SUCCESSFUL | Fails: unresolved task |
| E. Two reviewers approve, task resolved | 2 | 0 | 1 FAILED | Fails: build failed |
| F. Two reviewers approve, task resolved | 2 | 0 | 1 INPROGRESS | Fails: build running |
| G. Two reviewers approve, task resolved | 2 | 0 | No build status | Fails: missing successful build |
| H. Two reviewers approve, task resolved | 2 | 0 | 1 SUCCESSFUL + 1 FAILED | Fails: failed build present |
| I. Two reviewers approve, task resolved | 2 | 0 | 1 SUCCESSFUL | **Passes all three checks** |
| J. Author pushes new commit after I passed | Check reset policy | 0 | New commit has no status yet | Build check fails for new commit |

Scenario I **only proves these three checks pass**; the PR can still be blocked by merge conflicts, branch restrictions, other conditions, or insufficient merge permission. On non-enforced plans, "fails" states may display a **warning** without blocking Merge.

### Detailed Test Procedure

1. Create branch `feature/TRAIN-301-merge-checks`, push a small change, open a PR into `main`.
2. Ensure builds produce at least one valid status on the last commit.
3. With zero approvals, open the Merge checklist and screenshot/log the missing-approval check.
4. Have reviewer A approve; verify the check still fails if the threshold is 2.
5. Create a task from a comment; after reviewer B approves, verify the open task keeps the checklist failing.
6. Address the task in a new commit, observe the build rerun and any approval reset if configured.
7. Confirm the task is resolved, approvals are met, and the latest commit build is SUCCESSFUL.
8. Inspect the Merge button or test merging in the sandbox per permissions; record whether **technical blocking** or only warnings occur.
9. Never merge into production during exercises; use only authorized branches and repositories.
10. Compile evidence: branch/pattern, approval count, task count, commit SHA, build statuses, plan/enforcement, and outcome.

## 11. Operational Runbook: When the Checklist Fails

### Missing Approvals

- Confirm reviewers were requested, have repository access, and possess domain expertise.
- Inspect Approve/Changes requested states; ask appropriate reviewers to inspect the latest commit/diff.
- Never create a second account to self-approve or ask the author to approve to hit a quota.
- If policy requires **default reviewer** approvals, ensure that group is configured and has approved.
- When the source branch changes after review, check approval reset settings and invite re-review if needed.

### Open Unresolved Tasks

- Open the task list; locate which file/comment each task belongs to.
- Author fixes code or explains the approach, pushes commits, and runs tests.
- Reviewer/author with permissions verifies and resolves the task.
- Confirm the task switched to **Resolved**; replying in text does not change task status automatically.
- If a task is no longer relevant, document the decision and responsible owner before closing.

### Build Not Passing

- Open PR → **Builds** and identify the last commit.
- Read logs for the exact pipeline/step; distinguish test failure, environment, dependency, secret, or timeout errors.
- Verify the pipeline triggers on PRs and uses appropriate runners/credentials.
- For external CI: verify commit SHA, state, key, and API connectivity.
- Never "fix" checks by setting thresholds to 0 or suppressing error statuses; fix the root cause and rerun.
- If a pipeline has no status, check for `[skip ci]`, missing permissions, or disabled Pipelines.

## 12. Common Misconfigurations and Misconceptions

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Checks do not appear on PR | Branch restriction targets wrong name/pattern or wasn't saved | Check PR destination and Branch restrictions; verify with a new PR |
| PR missing 2 approvals can still merge | Advisory checks only; Premium enforcement missing or off | Check plan and **Prevent a merge with unresolved merge checks** |
| Author approves yet count stays unchanged | Self-approval excluded from minimum approvals | Request review from an independent reviewer |
| One reviewer clicks Approve twice | Each person counts as at most one reviewer | Need a second reviewer, not repeated clicks |
| Enough approvals exist yet PR still fails | Open tasks, failed build, Changes requested, or other merge checks | Inspect every item in the Merge checklist |
| Unanswered comment yet task check is green | Ordinary comment is not a task | Create an explicit task if completion is mandatory |
| Author says "fixed" yet task stays unresolved | Task wasn't Resolved | Verify diff and resolve per workflow |
| One reviewer requests changes while two approve | `No changes are requested` is an independent check | Inspect and address the change request |
| Old build succeeded yet PR stays blocked | New commit pushed to source | Run CI on the current commit |
| Pipeline has 3 steps; check requiring 2 builds fails | Steps do not equal 2 independent build statuses | Inspect `Builds` and match threshold to actual status count |
| Same commit has both FAILED and SUCCESSFUL builds | Check requires zero failed statuses | Fix failure/CI integration; reuse the exact status key on rerun |
| CI reports success yet Bitbucket shows nothing | Build status not posted to right commit/repo or missing permission | Check CI/API integration and SHA |
| CI runs continuously yet PR gets no status | Wrong YAML PR trigger, Pipelines off, wrong branch, runner down | Inspect triggers and pipeline logs |
| `[skip ci]` leaves build missing | Last commit skipped creating a build status | Rerun or adjust workflow per approved policy |
| Merge checklist is green yet merge fails | Merge conflict, missing merge access, or another restriction | Read Merge error message and branch permissions |
| PR marked MERGED despite failing checklist | Direct push/local merge or advisory check | Restrict direct push to destination branch; audit activity |
| Reviewer approves, author pushes new commit, approval disappears | Premium reset approvals on source change is active | Re-review new commit/diff; inspect settings |
| Need exact Code owner approval, only set approval count | Approval count does not enforce a specific owner | Review default reviewers, custom checks, and supplemental rules |
| Set minimum builds = 2 when only one pipeline status exists | Threshold exceeds actual published statuses | Set to 1 or design two purposeful independent checks |

## 13. Designing Policies by Branch Type

A sound policy is **risk-based**, rather than setting maximum thresholds everywhere.

| Branch/Pattern | Min Approvals (Example) | No Open Tasks | Passing Builds on Last Commit (Example) | Additional Controls |
| --- | ---: | --- | ---: | --- |
| `main` | 2 | On | 1 | Restrict direct pushes; enforce builds & reviews on Premium |
| `develop` | 1 | On | 1 | Faster review while still running tests |
| `release/*` | 2 | On | 1 | Release owner, smoke tests, rollback plan |
| `hotfix/*` | 1–2 depending on urgency | On | 1 | Logged emergency approval, never drop security controls |
| `feature/*` | Usually no merge checks *into* feature unless PRs target it | Per workflow | Per workflow | Checks belong on the **destination branch** PRs merge into |

These numbers are **discussion templates**, not mandatory standards or recommendations to alter production policies immediately. When placing checks at repository/project scope, inspect all rules matching destination branches to avoid unintended broad scopes or assuming one rule covers another branch.

### Special Case: Emergency Changes

During severe production outages, an incident process may define emergency approval authority and deployment steps. This must be designed, permission-scoped, logged, and post-incident reviewed **in advance**. Do not temporarily disable all merge checks or open direct pushes just to save a few minutes, as risks to code and data may outweigh the delay.

### Branch Policies Still Require Secure CI/CD

- Use variables/secret managers for credentials; never place tokens in `bitbucket-pipelines.yml`, PR comments, or build logs.
- Self-hosted runners must be patched and permission-scoped; never execute untrusted PRs on runners with production privileges without proper security isolation.
- Webhooks or external CI must verify origins and post build statuses to exact commits; avoid using a personal admin account as an automation credential.
- Post-merge deployment pipelines and production environment approvals can operate independently of pre-merge checks.

## 14. Comprehensive Hands-On Lab

**Scenario:** Commerce team has test repository `checkout-api-training`, branch `main`. Team policy:

- At least **2 valid approvals**.
- **0 unresolved PR tasks**.
- At least **1 successful build status on the last commit**, zero failed or in-progress statuses.
- On Premium, enable **Prevent a merge with unresolved merge checks**.
- Regular developers cannot push directly to `main`.

### Tasks

1. Read the policy matrix above and explain each check; distinguish them from branch permissions.
2. In the test repo, open **Settings → Branch restrictions** and create a rule for `main`.
3. Configure allowed Write/Merge groups and the three merge checks per policy.
4. If on Premium, enable enforcement; if not, explicitly note the checklist is advisory.
5. Enable/verify Pipelines or external CI to produce a build status on PRs using a small testable change.
6. Open PR `feature/TRAIN-401-merge-check-demo`; verify missing checks appear upon opening.
7. Have Reviewers A and B approve; have one reviewer create a task from a comment; confirm the task check fails.
8. Author fixes, reviewer verifies and resolves the task; wait for the latest commit build to pass, and observe approval counts after pushing.
9. Using Section 10's matrix, reproduce at least three failing scenarios; record actual warnings/blocks.
10. Document results and lessons: what happens if reviewers don't approve, tasks remain unresolved, builds fail, or an authorized user pushes directly?

### Lab Report Template

```text
Repository: acme-engineering/checkout-api-training
Target branch: main
Branch permissions: direct push restricted
Plan: [Standard/Premium - verify actual]
Enforcement: [advisory/required - verify actual]

Policy:
  min approvals: 2
  unresolved tasks: 0
  min successful builds on latest source commit: 1
  failed/in-progress build statuses: 0

Test PR: #<PR-ID>
Source commit SHA: <SHA>
Reviewer A: <approved/not approved>
Reviewer B: <approved/not approved>
Unresolved task count: <number>
Build statuses: <SUCCESSFUL/FAILED/INPROGRESS>
Merge checklist: <pass/warning/block>
Next action: <who does what and when>
```

**Never submit tokens, private keys, logs containing secrets, customer data, or private source code where unauthorized.** If you only have developer access, ask an administrator to configure the lab environment instead of requesting Admin on a real repository.

### Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Exact destination branch | Rule matches `main` and PR genuinely targets `main` |
| Approvals | Understands author self-approval is excluded; reaches actual reviewer count |
| Tasks | Distinguishes comments from tasks; unresolved count is 0 |
| Builds | Checks status on last commit; zero failed/in-progress |
| Enforcement | Distinguishes warnings from blocking by plan, configuration, and test |
| Branch permissions | Understands direct push can bypass PR merge checks |
| CI/CD | Statuses attached to exact SHA with logs for diagnosis |
| Failure handling | Never deletes conditions to hide failing builds/reviews |
| Security | Does not expose credentials or use uncontrolled high-privilege runners |

### Self-Check Questions

1. Why cannot `minimum approvals = 2` be satisfied by the author approving their own PR?
2. Does a reviewer commenting "needs more tests" always cause `No unresolved pull request tasks` to fail?
3. Who should click Resolve task, and when?
4. If two reviewers approved yet one task remains unresolved, what is the result?
5. If the last commit has 1 SUCCESSFUL and 1 FAILED status, does the build condition pass?
6. Why do two steps in one pipeline not necessarily count as two successful builds?
7. Can a build from an earlier commit substitute for the build on a newly pushed commit?
8. What differs between an advisory merge check and **Prevent a merge with unresolved merge checks**?
9. If you have Premium without enabling enforcement, can every check be considered mandatory?
10. Why are branch restrictions blocking direct pushes to `main` needed?
11. When the source branch changes, how can approvals be affected?
12. If external CI posts statuses under a brand-new key on each retry, what is the risk?
13. Why does PR MERGED status not prove production was deployed?
14. If checks are green yet merge still fails, which permission/condition layers should you inspect?

## 15. Official References

- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): checks for approvals, tasks, builds, request-changes status, Premium enforcement, and branch examples.
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/): Merge checklist, merge conditions, required permissions, and merge strategies.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): where to open Branch restrictions, Default reviewers, and PR settings.
- [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/): viewing build status on commits and PRs.
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): comments, tasks, create/resolve operations, and reviewer responsibilities.
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): configuring branch policies across multiple project repositories.
- [Atlassian — Why a pull request is merged despite failing merge checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/): risk of direct pushes bypassing the PR workflow and using branch restrictions.
- [Atlassian — Merge check fails when commit build statuses are created via API](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-merge-check-functionality-doesnt-work-for-commit-build-status-updated-through-api/): multiple build statuses on one commit and updating the right key on retry.
- [Atlassian — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/): custom checks via Forge apps, scopes, and enforcement.
- [Atlassian — Allow merge checks to succeed when skip CI build is present](https://support.atlassian.com/bitbucket-cloud/kb/allow-merge-checks-to-succeed-when-skip-ci-build-is-present/): handling when the last commit skips CI.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): pipeline syntax, triggers, and structuring test steps.

> **Remember:** Set the **right number of approvals**, **zero unresolved PR tasks**, and require **passing build statuses on the last commit**. For those conditions to actually block merges on Bitbucket Cloud, **Premium enforcement** must be properly enabled, while **direct pushes** to protected branches must be restricted so nobody bypasses pull request review.
