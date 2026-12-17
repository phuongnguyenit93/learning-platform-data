# Using Draft Pull Requests and Transitioning to Ready for Review

When developing a large feature, a developer may want to share the implementation direction early without signaling to teammates that the code is ready to merge. A **draft pull request** clearly distinguishes **"in progress / seeking early feedback"** from **"ready for formal review"** in Bitbucket. This allows the team to collaborate on the same branch, inspect diffs and CI, and prevent accidental merges of an incomplete PR.

This lesson belongs to the **Pull request** chapter of the **COLLABORATION_BITBUCKET** module, connecting PR creation and review workflows with workspaces, Git repositories, permissions, branches, code review, merge checks, Bitbucket Pipelines, webhooks, runners, and security practices for team development and releases. The focus is on **Bitbucket Cloud**; a dedicated section explains differences in **Bitbucket Data Center**.

> **Core rule:** **Draft** indicates that a PR is *not ready to merge*. **Mark as ready** only switches the review-readiness state; it **does not automatically approve, pass all tests, or merge** the PR.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the meaning of **Draft** and **Ready for review** statuses, and distinguish them from PR lifecycle states such as **Open**, **Merged**, and **Declined**.
2. Create a **draft PR** from a feature branch on Bitbucket Cloud; verify source, destination, diff, and commits.
3. Continue pushing commits, collecting early feedback, and managing reviewers during the draft stage.
4. Evaluate a technical checklist before clicking **Mark as ready**.
5. Convert a regular PR back to **Draft** when incomplete work arises.
6. Recognize UI and reviewer notification differences in Bitbucket Data Center.
7. Monitor effects on merge checks, CI/CD, webhooks, and automation without treating draft as the sole code protection mechanism.

## 2. Understanding Pull Request Statuses Properly

In Bitbucket, a **pull request (PR)** proposes merging changes from a **source branch** into a **destination branch**. A PR can hold a description, diff, commit list, reviewers, comments, review tasks, and build results.

**There are two distinct status dimensions:**

| Dimension | Value / Concept | Meaning |
| --- | --- | --- |
| PR Lifecycle | **Open** | PR has not been merged or declined; still active |
| PR Lifecycle | **Merged** | Changes have been merged per workflow |
| PR Lifecycle | **Declined** | PR was rejected/closed without merging |
| Readiness Level | **Draft** | PR is still in progress; Bitbucket prevents merging while in draft |
| Readiness Level | **Ready for review** | PR is ready for standard review/merge workflow, though permissions and merge checks still apply |

A draft PR generally remains in the **Open** lifecycle state while carrying the property **draft = true**. When selecting **Mark as ready**, the draft property flips to **false**; the PR does not automatically become **Merged**.

### Lifecycle Diagram

~~~mermaid
flowchart TD
    A["Push feature branch"] --> B{"Open PR in which state?"}
    B -->|Incomplete| D["Open + Draft"]
    B -->|Ready| R["Open + Ready for review"]
    D --> C["Continue coding, commenting, testing"]
    C --> D
    D -->|Mark as ready| R
    R -->|Needs more work| D
    R --> G["Review + CI + merge checks"]
    G -->|Checks unmet| H["Fix code / changes requested"]
    H --> R
    G -->|Passed and authorized| M["Merged"]
    D -->|Stop work| X["Declined"]
    R -->|Cancel proposal| X
~~~

**Draft is not a new type of Git branch**: toggling draft/ready only updates Bitbucket PR metadata. It does not change the source branch, destination branch, commit SHAs, or Git history. Likewise, do not rely solely on a **`WIP:`** title prefix assuming it provides the same merge-blocking protection as a formal draft.

## 3. When Should You Create a Draft vs. a Regular PR?

| Scenario | Recommended Choice | Why |
| --- | --- | --- |
| Have a preliminary solution, missing tests | **Draft** | Shares code direction without inviting accidental merges |
| Need an architect's early look at a new API | **Draft** | Enables feedback before implementation is finalized |
| Large change split across multiple commits | **Draft** | Preserves discussion context while adding commits |
| Changes meet review, test, and description standards | **Ready for review** | Enters the formal review workflow |
| Reviewer finds major missing requirements | **Mark as draft** if appropriate | Signals the PR is back in active development |
| Want to hide changes from all repo members | **Do not use Draft as security** | Users with repo permissions can still view the PR/branch |
| Do not want to continue the PR | **Decline** per workflow | Ends the proposal, unlike temporarily moving back to draft |

**Draft does not replace access permissions.** For private repositories, teams must still manage Read/Write/Admin permissions, branch restrictions, and project/workspace access. For public repositories, draft **does not make content private**.

## 4. Preparing Branches and Permissions Before Opening a Draft

Suppose the team uses private repository `team-commerce/checkout-api`, destination branch `main`, and feature branch `feature/APP-142-discount`. The developer has permission to push to the feature branch but cannot push directly to `main`.

**Before creating the PR:**

1. Confirm the correct **workspace**, **repository**, and destination branch. In fork workflows, source and destination can belong to **two different repositories**.
2. Ensure the code is on the **source branch** and at least the portion needing discussion has been pushed to Bitbucket.
3. Verify the diff contains no out-of-scope files, credentials, secrets, personal data, or unnecessary large generated files.
4. Write a title/summary describing *what has been done*, *what remains undone*, and *where feedback is wanted*.
5. Identify reviewers needed for early feedback; it is not necessary to invite the whole team immediately.

Example verification commands on a local clone:

~~~bash
# Confirm remotes and active working branch
git remote -v
git status --short --branch
git branch --show-current

# Update refs without auto-merging into the current local branch
git fetch origin

# View commits unique to the feature branch
git log --oneline origin/main..HEAD

# View feature changes from merge base relative to main
git diff --stat origin/main...HEAD
git diff origin/main...HEAD

# Publish feature branch if authorized and diff looks clean
git push -u origin feature/APP-142-discount
~~~

**Do not run `git push origin main` to create a draft PR.** A PR needs a distinct source branch from the destination branch with comparable changes. If the repository uses `develop` instead of `main`, substitute your team's actual destination branch. When working on a fork, remote configuration may differ; always check `git remote -v`.

## 5. Creating a Draft Pull Request on Bitbucket Cloud

### 5.1. UI Steps

According to official Atlassian documentation:

1. Open the `checkout-api` repository in the right workspace on **Bitbucket Cloud**.
2. Select **Create → Pull request** under **This repository**.
3. Under **Source**, choose the repository and branch containing your changes: `feature/APP-142-discount`.
4. Under **Destination**, choose the target repository/branch to merge into, e.g., `main`.
5. Enter **Title** and **Description**. The description should clarify that this is draft work, its completion level, and the type of feedback sought.
6. Under **Reviewers**, you can pick people for early input, or **leave it blank** and add reviewers later.
7. Inspect **Diff** and **Commits** to ensure the PR contains no unrelated edits.
8. Select **Create as draft**—**do not select Create pull request** if you intend to create a draft.
9. Reopen the PR and verify the **Draft** badge/status appears and merging is blocked.

After step 8, you have a draft PR with its own ID/URL to link in a Jira ticket or share manually with collaborators. Creating a draft does not modify the contents of the source branch.

### 5.2. Recommended Title and Description Template

~~~markdown
Title: APP-142: support order discount code calculation

## Purpose
Enable checkout to validate discount codes before calculating order total.

## Completed
- Added coupon validation function.
- Added unit tests for valid codes.
- Prepared API interface.

## Not Yet Completed
- Full handling for expired coupon edge cases.
- Integration tests with payment service.
- API documentation updates.

## Seeking Early Feedback On
- Discount rounding rules.
- Error response design for invalid coupons.

## Criteria to Mark as Ready
- Unit/integration tests passing.
- No remaining TODOs affecting core behavior.
- Risk description and rollback plan updated.
~~~

This template tells reviewers *what feedback is requested* and *what is not yet final*. Avoid writing only "WIP" in the title without a description; recipients will not know how to help.

## 6. During the Draft Stage: Continuing to Code and Receive Feedback

### 6.1. Pushing New Commits Updates the PR

A draft PR remains linked to its source branch. As you continue making edits and pushing commits to that branch, the **Commits/Diff** sections update just like a standard Bitbucket PR.

~~~bash
# Switch to the right feature branch
git switch feature/APP-142-discount

# Edit files in your editor, then inspect changes
git status --short
git add src/discount.ts tests/discount.test.ts
git diff --cached

git commit -m "test: cover expired discount codes"
git push origin feature/APP-142-discount
~~~

Replace example paths with actual files in your project. Avoid running `git add .` carelessly if temporary files exist in your workspace. A draft **does not automatically save uncommitted changes** from your local machine; only content pushed to Bitbucket appears in the PR.

### 6.2. Draft Reviews Are Still Supported

Bitbucket allows reviewers on a draft to **inspect code, comment, approve, or request changes** through the standard review mechanism. You can ask a reviewer to focus on architecture or error handling rather than signing off on everything yet.

Inside a draft:

- Attach comments to specific code lines or modified files.
- Create clear tasks for unfinished work.
- Address feedback and update the description checklist.
- Monitor CI and build status on each new commit.
- Review default reviewers/code owners before transitioning to ready.

**Important:** Approvals or request-changes statuses recorded on a draft **are preserved when transitioning to Ready**, per Atlassian documentation. However, if new commits arrive or the repository's reset-approvals policy applies, review status may be recalculated or require re-review. Never rely on an early approval to skip verifying the **final commit**.

### 6.3. Cloud Notification Behavior

According to **Draft pull requests – Bitbucket Cloud** documentation, reviewers added to a draft **do not receive review invitation emails immediately upon draft creation**; they are notified when the author selects **Mark as ready**. Therefore:

- If you truly want **early feedback**, do not merely add reviewers and wait for an automatic email: share the **draft link** through your team's agreed channel.
- Even though review invitation emails are deferred, draft **is not a completely silent mode**; notifications from comments, webhooks, connected apps, or repository watchers may follow different rules.
- Never use draft to hide a security change from users who already have repository access.

## 7. When Is a Draft Eligible for "Ready for Review"?

**Mark as ready** should represent a commitment to *review input quality*, not "end of workday" or "just send it to reviewers."

| Criterion | How to Verify | Expectation Before Mark as Ready |
| --- | --- | --- |
| Change scope | Read **Diff**, filenames, and commit list | Only task-related changes present |
| Core logic | Unit/integration tests or documented manual checks | Primary functional flows work |
| CI status | Pipelines/Jenkins/Bamboo and build status | Mandatory check steps pass |
| Code quality | Lint, formatting, error checks, code scan if any | No review-blocking errors |
| Security | Audit secrets, tokens, real data, permissions, dependencies | No secrets or prohibited data in the patch |
| Architecture/API | Documented decisions and trade-offs | Reviewers understand why choices were made |
| Docs and tests | README/API notes, test cases, migrations if needed | Sufficient evidence to evaluate |
| Rollout scope | Config/deployment/feature flags/rollback | Risks identified |
| Reviewers | Owners/code owners/default reviewers | Right people with sufficient context |
| Destination branch | Source and destination, behind/conflict status | Correct base selected, necessary conflicts resolved |

**Everything does not have to be perfect** to request review: this is an **engineering and process threshold set by the team**. For instance, a team might allow Ready when minor non-blocking doc tasks remain open, as long as mandatory checks are visible and resolved before merging.

### Author Checklist Before Clicking Ready

~~~text
[ ] Source branch is correct and final commits for review are pushed.
[ ] Destination branch matches the intended merge target.
[ ] No leftover debug logs, secrets, temp files, or out-of-scope edits.
[ ] Self-reviewed Diff and commit list.
[ ] Required unit/integration tests and CI pass or have approved justification.
[ ] Documented risks, API/DB changes, and rollback plan if needed.
[ ] PR description, docs, and ticket links updated.
[ ] Resolved or triaged tasks/comments from early feedback.
[ ] Reviewers/code owners are complete.
[ ] Recipients know which areas to review and acceptance criteria.
~~~

## 8. Converting a Draft PR to Ready for Review on Cloud

### 8.1. Steps

1. Open the **draft PR** to transition.
2. Confirm **Draft** status, double-check source/destination branches and the latest commit.
3. Edit the **Description** to remove resolved "not yet completed" items, and record tests/CI and risks.
4. Check the **Reviewers** field; add appropriate reviewers or use quick-add buttons for **Default reviewers/Code owners** when configured.
5. Select **Mark as ready**.
6. Verify the Draft badge is gone, **Activity** records the **Ready for review** event, and email notifications go to added reviewers per Cloud rules.
7. Monitor review feedback, build status, and merge checks like a normal PR.

**Outcome:** The PR becomes *eligible to be evaluated for merge*; however, merging is still allowed only when **permissions**, **conflict status**, **approvals**, **builds**, and **merge checks** actually permit it. **Mark as ready does not merge** the PR automatically.

### 8.2. What Does Not Change When Clicking Mark as Ready?

- Does not create a new Git commit.
- Does not change source/destination branch names or contents.
- Does not automatically fix conflicts, failing tests, or review tasks.
- Does not alter repository permissions of reviewers or the author.
- Does not automatically deploy code to production.
- Does not wipe all comment/review history; prior reviewer statuses are preserved per Atlassian policy, subject to reset rules on new commits/merge checks.

## 9. Converting a Regular PR Back to Draft

Sometimes a PR marked Ready reveals architectural flaws, changing product requirements, or missing migrations. Rather than leaving the team with the impression the PR can still be merged, the author can move it back to draft.

On Bitbucket Cloud:

1. Open the Ready PR and confirm it has not been merged/declined.
2. Open the **PR actions menu (…)**.
3. Select **Mark as draft**.
4. Verify the **Draft** badge reappears and **Activity** logs the **Draft** change.
5. Update the description with **remaining work**; continue committing and testing.
6. When complete, click **Mark as ready** again.

Moving Ready → Draft **does not delete the PR** and does not erase existing comments. Once back in Draft, merging is blocked. Do not use **Decline** as a "temporary draft": Decline is a separate lifecycle state; reopening depends on platform policy and may require creating a new PR.

**Distinguish from reviewer Request changes:** a reviewer choosing **Request changes** does not automatically revert the PR to Draft. The team should agree on when to flip status back to Draft versus simply pushing fixes and continuing review.

## 10. Differences When Using Bitbucket Data Center

Atlassian introduced **draft PR support in Bitbucket Data Center 8.18 and later**. Older instances must check product capability or upgrade plans; putting "WIP" in the title does not replace draft's merge-blocking behavior.

### 10.1. Creating a Draft on Data Center

1. Open the right **instance → project → repository**.
2. Select **Create pull request** from the sidebar or **Pull requests** page.
3. Choose **source branch/tag** and **destination branch**, inspect **Diff/Commits**, and select **Continue** when prompted.
4. Enter title and description.
5. Add **individual reviewers or reviewer groups** if needed, or leave empty to invite later.
6. Select **Create as draft**; verify the **DRAFT** badge on the PR.
7. When ready, select **Mark as ready** on the PR page; to return to draft, use **menu (…) → Mark as draft**.

Buttons, placement, and permissions may vary across Data Center versions and installed instance plugins. In Data Center, destination branches and merge rights are also governed by project/repository configurations and enterprise governance policies.

### 10.2. Notification and Draft List Differences

| Situation | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Create draft | **Create → Pull request → Create as draft** | **Create pull request → Create as draft** |
| Reviewers added on draft creation | Per Cloud docs, review invitation emails **wait until Mark as ready** | Per Data Center docs, added reviewers **receive email about the draft** |
| Switch to ready | **Mark as ready** | **Mark as ready** |
| Switch regular PR to draft | **Menu (…) → Mark as draft** | **Menu (…) → Mark as draft** |
| Merge while Draft | **Not eligible to merge** | **Not eligible to merge** |
| Find drafts in list | **Pull requests → Status filter → Draft** | **Pull requests → Show drafts** |
| Feature availability | Provided in Cloud features | Available since **Data Center 8.18** |

**Note:** Email delivery also depends on mail server configuration, recipient permissions, and notification preferences. The table describes standard documented behavior in Atlassian docs, not a guarantee that every environment delivers email successfully. Data Center may auto-add reviewers via **default reviewers/code owners**, so inspect the Reviewers field before creating a draft if you do not want the entire group notified prematurely.

## 11. Reviewers, Approvals, and Merge Checks: Three Separate Concepts

Before merging a Ready PR, the team must distinguish:

- **Ready for review**: author signals the PR is ready for reviewers to examine.
- **Approval / Request changes**: reviewer renders a review decision at the inspected point in time.
- **Merge checks**: technical/governance rules controlling merge eligibility, such as minimum approvals, passing builds, no blocking tasks, and branch freshness.

| PR State | Can Comment / Review? | Can Merge? | Satisfies Merge Checks Automatically? |
| --- | --- | --- | --- |
| Open + Draft | **Yes**, can approve/request changes | **No** while Draft | **No** |
| Open + Ready | **Yes** | Only if permissions/checks allow | **No** |
| Merged | Primarily history tracking | Already merged | No longer a merge candidate |
| Declined | History tracking | No | No longer a merge candidate |

**Interaction with approvals:**

1. Reviewers can approve a draft to indicate part of the solution looks sound.
2. When moving draft → ready, existing approvals are retained per draft PR documentation.
3. If the author pushes new commits, merge check settings may require re-approval or reset approvals; verify status on the **latest commit**.
4. A Ready PR with full approvals but a failing latest build still **must not be merged**, and may be blocked if merge checks are enforced.

In **Bitbucket Cloud**, basic merge checks may be configured at a **warning/suggestion** level depending on the plan; the ability to **prevent merging when checks are unmet** is a Premium feature per Atlassian docs. Do not treat **Mark as ready** as a way to bypass merge checks or `main` branch permissions.

## 12. Bitbucket Pipelines, Runners, and CI During the Draft Stage

### 12.1. Draft Does Not Mean "CI Will Not Run"

Creating a draft PR does not automatically disable all CI triggers. With **Bitbucket Pipelines**, jobs run according to `bitbucket-pipelines.yml` and the events/conditions supported by Pipelines; with **Jenkins/Bamboo**, behavior is governed by webhooks, polling, and job configurations. Atlassian Data Center explicitly notes that **Bamboo can build draft PRs just like regular PRs**.

Example pipeline for branches and PRs on Bitbucket Cloud:

~~~yaml
image: node:22

pipelines:
  branches:
    'feature/*':
      - step:
          name: Unit tests on feature branches
          script:
            - npm ci
            - npm test

  pull-requests:
    '**':
      - step:
          name: Pull request validation
          script:
            - npm ci
            - npm test
~~~

This sample only illustrates a Node.js project with `package-lock.json` and an `npm test` script; it is not guaranteed to run in every repository. The configuration **has no condition checking draft status**. If a PR is a Draft and its PR trigger matches, do not assume test steps will automatically be skipped.

### 12.2. Categorizing Jobs Appropriately by State

A well-designed setup typically separates:

| Job Type | Draft Stage | Ready Stage |
| --- | --- | --- |
| Lint, unit tests, static analysis | **Should run early** for fast feedback | **Continue checking** on the latest commit |
| Integration/contract tests | Run if resources and scope fit | Require results per policy before merge |
| Security scan | **Should not skip just for draft** | Must pass security requirements |
| Deploy preview/ephemeral environment | May run per policy in isolated environment | Useful for review |
| Deploy production | **Must never rely solely on Draft/Ready label** | Requires separate approvals, permissions, and deploy conditions |

A self-hosted **Runner** is strictly a job execution environment. A runner does not treat draft as a security boundary and does not grant merge permissions. For PRs from forks or untrusted sources, protect tokens, secrets, deployment variables, and infrastructure access via dedicated mechanisms; never supply production credentials to steps running untrusted code.

## 13. Webhooks, Bots, and REST API When Draft Status Changes

If an organization runs bots for Slack notifications, PR dashboards, or external orchestration pipelines, it must clearly separate **PR created/updated** from **PR eligible to merge**.

Per Bitbucket Cloud event documentation:

- Webhook `pullrequest:created` indicates a PR was created.
- Webhook `pullrequest:updated` indicates a PR was updated.
- The `pullrequest` object includes boolean **`draft`** and **`state`** fields.
- `draft: true` means the PR is a draft; `draft: false` means it is not a draft. The `state` field reflects lifecycle states such as `OPEN`, `MERGED`, `DECLINED`.

Illustrative **abbreviated structure** of data a bot might parse (not a complete real webhook payload):

~~~json
{
  "event_key": "pullrequest:updated",
  "pullrequest": {
    "id": 42,
    "title": "APP-142: support discount codes",
    "state": "OPEN",
    "draft": false,
    "source": {"branch": {"name": "feature/APP-142-discount"}},
    "destination": {"branch": {"name": "main"}}
  }
}
~~~

**Schema note:** On Bitbucket Cloud, the event key is typically sent in a webhook header (e.g., `X-Event-Key`), not necessarily as an `event_key` field in the body; the example only highlights fields of interest. Do not build a webhook parser solely from an abbreviated snippet without checking the official schema.

### Status-Checking Logic for a Bot

~~~text
Receive pullrequest:created / pullrequest:updated event
  -> Verify webhook signature/authentication per integration mechanism
  -> Identify repository, PR id, and current status
  -> If PR state != OPEN: do not start a new review
  -> If draft == true: record WIP, do not mark ready
  -> If draft == false: consider enqueuing review/checks per policy
  -> Before critical actions: re-fetch PR state via API
  -> Only merge systems with proper permissions and valid checks may merge
~~~

**Do not rely blindly on single-delivery events**: webhooks can be retried, delayed, dropped, or update events may not reflect a draft toggle at all. Bots should operate **idempotently**, verify the PR's current state, and use proper APIs/authentication paths.

For **Data Center**, Atlassian documents updated webhooks reflecting draft/ready transitions and audit events for draft creation/conversion. **Do not assume Data Center event keys/schemas match Cloud**; consult documentation specific to your instance version.

## 14. Full Sprint Workflow Example

**Context:** The Checkout team in workspace `team-commerce` develops `feature/APP-142-discount` on `checkout-api`. Team rules:

- Destination branch is `main`, protected by branch restrictions.
- PRs require **two reviewers** and a passing final build before merge.
- Pipeline runs unit tests, integration tests, and security checks.
- Only release maintainers can deploy to production.

### Day 1: Start Feature and Open Draft

The developer creates a branch from `main` and pushes initial logic:

~~~bash
git fetch origin
git switch -c feature/APP-142-discount origin/main

# Edit files in editor; commit only relevant files
git add src/discount.ts
git commit -m "feat: introduce discount calculation"
git push -u origin feature/APP-142-discount
~~~

In Bitbucket, the developer selects **Create → Pull request**, source = `feature/APP-142-discount`, destination = `main`, lists "not yet completed" items, and chooses **Create as draft**. The API owner receives a **direct link** for early feedback; the team does not treat this PR as ready to merge.

### Day 2: Receive Feedback and Finish Tests

A reviewer points out a price rounding bug; the author updates code and adds tests:

~~~bash
git switch feature/APP-142-discount
git add src/discount.ts tests/discount.test.ts
git diff --cached
git commit -m "fix: handle discount rounding and expiry"
git push origin feature/APP-142-discount
~~~

The developer verifies **Diff**, **Commits**, pipeline, resolves technical tasks, and updates the risk description. Even though one reviewer approved the concept in draft, the team requires checking the **final commit**.

### Day 3: Mark as Ready and Complete Review

1. Review the checklist in Section 7.
2. Add two formal reviewers; verify code owners/default reviewers.
3. Click **Mark as ready**.
4. Reviewers receive notifications per Cloud rules, inspect the code, and request fixes if defects remain.
5. Final build passes; required approvals are met and no blocking tasks remain per policy.
6. An authorized merger clicks **Merge**; CI/CD deploys only via the approved release pipeline.

**If integration tests fail after Ready:** the author can select **Mark as draft** if major changes are needed, or keep it Ready while pushing fixes per team convention. Either way, never bypass merge checks to land broken code on `main`.

## 15. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot find draft on the Pull requests page | List filter hides drafts by default | Cloud: **Status → Draft**; Data Center: **Show drafts** |
| Only see Create pull request, no Create as draft button | Wrong screen, unsupported version/platform, or different permissions/UI | Check PR creation screen, Data Center version, and current docs |
| Added reviewer did not receive email immediately | **Cloud** delays review invitation email until **Mark as ready** | If early feedback is needed, intentionally share the draft link |
| Data Center reviewer gets email immediately even on draft | Documented behavior in Data Center | Inspect reviewers/default reviewers list before creating draft |
| Draft already has comments and approvals | Draft **does not prohibit** early review | Retain feedback, but re-check the final commit and merge checks |
| Draft has no Merge button or merge is blocked | Expected behavior for a draft | Complete work, click **Mark as ready**, then verify merge conditions |
| Marked as ready, yet still cannot merge | Missing permissions, approvals, build, unresolved tasks, or conflicts | Check merge checklist/branch permissions; do not escalate permissions carelessly |
| Marked as ready, yet reviewer cannot see the PR | Wrong repository, reviewer not added, filter, or notification issue | Check URL, Reviewers, activity, and access permissions |
| Pipeline still runs even though PR is Draft | CI triggers follow branch/PR events, not necessarily checking draft | Check `bitbucket-pipelines.yml`, webhook/CI rules; avoid assuming auto-skip |
| Bot announces "ready" for a draft PR | Bot only checks `state = OPEN` and ignores `draft` | Add condition on draft status and re-verify via API |
| PR suddenly needs re-approval after new commit | Reset approvals merge check or changed diff | Request review of latest commit and check repo policy |
| Created PR, but Diff is wrong | Reversed source/destination, wrong branch, or unpushed branch | Inspect source/destination, `git remote -v`, `git log`, and diff |
| Cannot convert a merged PR back to draft | PR lifecycle has ended | Create a new branch/PR for follow-up changes |

## 16. Practice Exercise and Suggested Answers

**Scenario:** Repository `sales-api` has a protected `main` branch and `feature/SALES-281-export`. The team needs CSV report export; data processing exists, but permission checks and integration tests are missing. Bitbucket Cloud has Pipelines enabled and two default reviewers.

### Tasks

1. Choose **Draft or Ready** when creating the PR right now? Why?
2. List the UI steps to create the PR with the right branches and status.
3. If the author wants to ask an architect about CSV export **before** it is ready, should they just add the architect to Reviewers and wait for an automatic email on Cloud?
4. If a reviewer approves the draft and the author later pushes a commit fixing permissions, is the old approval guaranteed to suffice for merging?
5. List at least five conditions to check before clicking **Mark as ready**.
6. After switching to Ready, a critical security bug surfaces. Can it be switched back to draft? How?
7. A webhook bot sees `state: OPEN` and `draft: true`. Should it treat this PR as "ready"?
8. On Bitbucket Data Center 8.17, can you assume the **Create as draft** button is available?

### Suggested Answers

1. **Draft**, because the feature lacks permission checks and integration tests and should not be eligible to merge yet.
2. **Create → Pull request → Source feature/SALES-281-export → Destination main → Title/Description → Diff/Commits → Create as draft**.
3. **Do not just wait for email.** On Cloud, draft reviewer invitations are deferred until Ready per documentation; send the **draft link** and specific questions if early feedback is needed.
4. **Not guaranteed.** Draft approvals carry over on Ready, but reset-approvals policies and new commits may require re-approval; merge checks must be re-evaluated.
5. Verify correct source/destination, diff, tests/CI, data access permissions, docs/rollback, appropriate reviewers, resolved tasks, and no secrets.
6. **Yes**, while the PR is still open: open **menu (…) → Mark as draft**; update description with missing items, fix, and then Mark as ready again.
7. **No.** `state = OPEN` only means the PR has not ended; `draft = true` means it is still a draft.
8. **No.** Atlassian documents draft PRs in **Data Center starting from 8.18**; check version before relying on the feature.

## 17. Team Adoption Checklist

**When creating a draft:**

- [ ] Feature branch is pushed to the right repository/workspace.
- [ ] Source and destination are accurate.
- [ ] Title/description state purpose, unfinished items, and where feedback is wanted.
- [ ] Diff contains no secrets or out-of-scope files.
- [ ] Selected **Create as draft**, verified Draft badge and blocked merge.
- [ ] Shared draft only with appropriate people; understood Cloud/Data Center notification behavior.

**Before Mark as ready:**

- [ ] Checked diff, commits, and latest commit.
- [ ] Required build/test/security checks pass or have approved justification per process.
- [ ] Early code review comments and critical tasks resolved.
- [ ] PR description, ticket, docs, and risks updated.
- [ ] Reviewers/default reviewers/code owners verified.
- [ ] Destination branch accurate; conflicts and merge restrictions checked.

**After Mark as ready:**

- [ ] Activity shows **Ready for review** and reviewers notified per platform behavior.
- [ ] Do not equate **Ready** with **Approved/Merged**.
- [ ] Monitor approvals, changes requested, merge checks, and builds on the latest commit.
- [ ] If major rework is needed, use **Mark as draft** and update remaining items.
- [ ] Merge/deploy only when authorized people and release conditions are satisfied.

## 18. Summary and References

- **Draft** signals "work in progress" and acts as a **direct merge block on the PR**, yet it does not stop pushes to an unprotected branch, automatically disable CI, or make a repository private.
- On **Bitbucket Cloud**, create via **Create → Pull request → Create as draft**, transition via **Mark as ready**, and revert to draft via **menu (…) → Mark as draft**.
- Reviewers can still comment on or approve a draft. Those review statuses persist when moving to Ready, though **merge checks/reset approvals** may still apply upon code changes.
- **Data Center supports draft PRs starting in 8.18**, with potential differences from Cloud in reviewer notifications and list filters.
- For webhooks/APIs, distinguish **`state`** (PR lifecycle) from **`draft`** (readiness level). Bots/CI must never assume every Open PR is ready.
- **Mark as ready** initiates the normal review/merge workflow; **it does not replace testing, approvals, branch restrictions, or deployment security**.

Official Atlassian references for practice:

1. [Draft pull requests — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/) — creating drafts, Mark as ready, Mark as draft, reviewer notifications, and Draft filter.
2. [Create a pull request for review — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/) — source/destination, title, description, reviewers, diff, and commits.
3. [Review code in a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/) — comments, review, tasks, and approval statuses.
4. [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — approvals, build status, tasks, and enforcing merge checks.
5. [Merge a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — merge permissions, merge checklist, and merge strategies.
6. [Event payloads — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/) — `pullrequest:created`, `pullrequest:updated` webhooks, `draft` and `state` attributes.
7. [Draft pull requests — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/draft-pull-requests-1354498120.html) — draft UI, reviewer notifications, Show drafts, webhooks, and Bamboo integration.
8. [Pull requests — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/pull-requests-776639997.html) — draft PR availability since version 8.18.
9. [Git — git-push](https://git-scm.com/docs/git-push) and [git-diff](https://git-scm.com/docs/git-diff) — preparing branches and inspecting changes before creating a PR.

*Version note:* Content was compiled and verified against Atlassian/Git documentation in **December 2026**. UI details, plan capabilities, notification rules, and Data Center versions may differ across organizations; verify on your actual workspace/instance before production rollout.
