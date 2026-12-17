# Role of Pull Requests in Proposing and Tracing Changes

A team member has just completed the shopping cart validation feature and pushed the `feature/PAY-184-cart-validation` branch to Bitbucket. The branch already has commits, but the team still needs to answer: **What changes are being proposed? Why are these changes needed? Who has reviewed them? Which tests were run? When and how was the code brought into the main branch?** A pull request (PR) is the place where evidence and discussions are gathered to answer those questions before the team decides to merge the code.

In the **COLLABORATION_BITBUCKET** module, the team uses workspaces and Git repositories to collaborate through branches, permissions, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, and runners. This lesson focuses on **the role of a PR as a reviewable change proposal and a decision traceability hub** in **Bitbucket Cloud**. The UI steps are illustrative only: Bitbucket Data Center has similar features, though capabilities and menu names may differ.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why a PR adds collaboration and verification information that Git commits alone do not fully represent.
2. Identify **source repository/branch**, **destination repository/branch**, author, reviewers, diff, commits, and the status of a PR.
3. Describe the lifecycle from business requirement → branch/commit → PR → review/CI → merge or decline decision.
4. Use a PR to trace **the rationale, content, feedback, check results, and decision**; while also recognizing the limits of this traceability.
5. Connect a PR with Jira work items, Bitbucket Pipelines, merge checks, branch restrictions, and releases.
6. Build a small PR with a description and test evidence sufficient for teammates to evaluate.

## 2. What Is a Pull Request and What Is It Not?

A **pull request** is a **proposal to merge changes from a source branch into a destination branch** through the collaboration workflow on the Bitbucket platform. A PR displays commits, source code differences, participants, comments, tasks, approvals, build results, and the final decision. The PR author is **proposing** that the team review the changes rather than automatically putting the code into the destination branch.

| Object | Nature | Answers the Question |
| --- | --- | --- |
| **Git Commit** | A state and change stored in Git history, identified by a hash. | "How was the code recorded?" |
| **Git Branch** | A reference that moves along the commits of a development stream. | "Where is this change being developed?" |
| **Bitbucket Pull Request** | A collaboration proposal with source, destination, diff, discussion, and status. | "Should the team merge this change, and based on what evidence?" |
| **Code Review** | The human activity of reading, giving feedback on, and evaluating changes. | "Have logic, maintainability, tests, and risks been examined?" |
| **Merge** | The operation of updating the destination branch's history/reference according to the selected strategy. | "How was the proposal brought into the destination branch?" |
| **Deploy/Release** | The process of building and delivering the software version to a target environment. | "Which version was released/deployed?" |

A PR **is not a native Git command**. Git provides `commit`, `branch`, `push`, `fetch`, and `merge`, whereas Bitbucket provides the PR object, reviewers, tasks, approvals, activity, and merge checks. Therefore, `git clone` downloads Git objects but **does not copy all PR comments and statuses**.

A PR is also **not automatic proof that a change has been approved, has passed all tests, or has been deployed**. An Open PR is only a proposal; a Merged PR indicates that the changes have been merged into the destination branch, while actual release must be verified against the build/deploy system.

### 2.1. Change Flow Model

```mermaid
flowchart TD
    I["Requirement PAY-184<br/>Reject invalid cart quantities"]
    F["Branch feature/PAY-184-cart-validation"]
    C["Commit code and tests"]
    P["Pull request<br/>source feature → destination main"]
    R["Review, discussion, and tasks"]
    B["CI/build status<br/>Pipelines or integrated CI"]
    D{"Eligible and approved?"}
    M["Merge into main"]
    X["Revise further or decline"]
    L["Pipeline/release<br/>verify deployed build"]
    I --> F --> C --> P
    P --> R --> D
    P --> B --> D
    D -->|"Yes"| M --> L
    D -->|"Not yet"| X
    X -->|"Fix in the same PR"| C
```

The diagram illustrates a common lifecycle and does not imply that every team enables Pipelines or that every review leads to a merge. Repository permissions and conditions may require additional reviewers or result in the PR being declined.

## 3. Why Does a Team Need PRs?

### 3.1. Proposing Changes Before Integration

Developers can push multiple commits to a feature branch without affecting the `main` branch. A PR presents the **merge source and target**, the scope of differences, and the implementation purpose. As a result, reviewers have a clear unit to evaluate the change instead of having to ask, "where should I look for the commits you just pushed?"

**Example:** The feature "prevent checkout when `quantity <= 0`" modifies a data validation function and adds tests. A PR focused on this change helps reviewers verify business conditions and edge cases. Mixing checkout UI changes, library updates, and unrelated refactoring into the same PR makes it difficult to identify risks.

### 3.2. Creating a Shared Place to Discuss and Record Decisions

Inside a PR, team members can leave comments at the PR, file, or code line level, assign specific tasks, suggest code snippets, and express review status. When the author pushes new commits to the same source branch, the PR updates the diff and commit list to continue the feedback loop.

Unlike scattered chat discussions, a PR links remarks to the **context of the changed code**. When a line of code is edited or deleted in a later revision, an older comment may become **outdated** but can still be traced in the appropriate comments section if it has not been deleted. This is a major advantage for tracing "why approach A was chosen instead of B."

### 3.3. Bringing Automated Checks to the Exact Decision Point

If the repository has Bitbucket Pipelines or an integrated external CI configured, Bitbucket can display build statuses tied to commits in the PR. Reviewers can see at which commit the code passed unit tests, linting, security checks, or other steps configured by the team.

CI results **supplement** technical evidence and do not replace human review judgment. A "green build" may only mean that the configured jobs succeeded, not that all business, security, or operational requirements are met.

### 3.4. Creating a Future Investigation Entry Point

When an issue occurs in production, the team can use the Jira issue, commit hash, PR ID, and merge commit to look up the description, diff, rationale for the chosen solution, reviewers, and merge timestamp. PRs support investigation, but **do not automatically replace an enterprise's audit system, release records, or data retention policy**.

## 4. Structure of a PR on Bitbucket Cloud

| Component | Role in the Proposal | Traceability Value |
| --- | --- | --- |
| **PR ID and URL** | Identifies the PR within the repository scope. | A stable reference point for work communication. |
| **Title / Description** | States the change, motivation, scope, and verification method. | Records **why** the change was made and its **expected outcome**. |
| **Author** | Person who created the PR and is responsible for coordinating updates. | Identifies the point of contact for explaining decisions and fixing defects. |
| **Source repository + branch** | Location containing the proposed commits. | Identifies the origin of the reviewed changes. |
| **Destination repository + branch** | Target expected to receive the changes after merge. | Defines the integration target, e.g., `main`. |
| **Files changed / Diff** | Compares content within the PR context. | Shows files and added/deleted/modified lines. |
| **Commits** | List of commits associated with the PR. | Connects the PR to Git history and specific hashes. |
| **Reviewers / Approvals / Changes requested** | People invited to inspect and evaluate. | Records feedback and approval status. |
| **Comments / Tasks / Activity** | Discussions, required fixes, and events. | Records how unclear or unsatisfactory points were resolved. |
| **Build statuses / merge checks** | Reflects CI results and merge conditions. | Supports evaluating checks at merge time. |
| **PR status / merge strategy** | Open, Merged, Declined, and how post-merge history is created. | Shows how the proposal was ultimately handled. |

### 4.1. Source and Destination Always Need Verification

Suppose repository `acme-eng/checkout-api` has:

```text
Source:      feature/PAY-184-cart-validation
Destination: main
```

This is a proposal to bring changes from `feature/PAY-184-cart-validation` into `main`. If `main` is mistakenly chosen as the source, the PR will have a completely different meaning and the diff may not reflect the business requirement. In Bitbucket Cloud, when creating a PR you choose both **source repository/branch** and **destination repository/branch**, which becomes even more important when working across different repositories if the model and permissions support it.

### 4.2. Diff Is an Object That Changes Over Time

A PR typically displays the **current diff** between the source and destination branches in the platform's context. If the author pushes additional commits, teammates may see different files and lines compared to the previous review pass. Bitbucket Cloud provides the ability to view **Files changed** and filter changes since the last review or by a selected commit.

Therefore, when exact point-in-time evidence is needed, record the **reviewed commit SHA**, timestamp, and build/approval status. Sharing only a link to the source branch may not be enough, because the branch can advance with new commits.

## 5. What Roles Participate in a PR?

| Role | Typical Responsibilities | Do Not Automatically Infer |
| --- | --- | --- |
| **Author** | Describes changes, links issues, updates commits, and resolves feedback. | Permission to self-merge or skip review. |
| **Reviewer** | Reads diff, checks logic/tests, leaves comments/tasks, approves or requests changes. | Permission to push to `main` or administer the repository. |
| **Maintainer / Merger** | Verifies conditions, permissions, and merge strategy, then performs the merge. | Permission to bypass all policies or absolute code safety. |
| **Repository/Project Admin** | Configures branch restrictions, merge checks, default reviewers, and scoped permissions. | That every configuration change should be made without approval. |
| **CI System / Pipelines** | Runs tests/builds and publishes status per commit. | Ability to perform business approval on behalf of humans. |
| **Work / Jira Manager** | Confirms requirements and work status according to organizational workflow. | Automatic access to all private repositories on Bitbucket. |

**Access permissions:** According to Bitbucket Cloud documentation, users with **Read** permission on a repository can view and comment on, and can also approve PRs. **Write** permission allows contributing code to permitted branches; merge permission is further governed by **branch restrictions**. Thus, "has reviewer approval" and "is allowed to merge" are two separate conditions.

## 6. Lifecycle of a Change Proposal

### 6.1. Preparing the Requirement and Branch

The team has a hypothetical Jira work item `PAY-184`: reject carts with invalid quantities. The developer creates a branch from `main` following team convention:

```bash
git clone https://bitbucket.org/acme-eng/checkout-api.git
cd checkout-api
git switch main
git pull --ff-only origin main
git switch -c feature/PAY-184-cart-validation
```

These commands assume the repository exists, the account has access, and the working tree is clean. Example URLs and content use fictitious names and do not point to real company data. Branch creation and commits can be done in local Git; a PR can only be created once the source branch has been pushed to the service or exists on the remote.

### 6.2. Committing and Pushing Changes

After editing and testing the in-scope files:

```bash
git status
git diff
git add src/checkout/validate-cart.ts test/checkout.spec.ts
git diff --cached
git commit -m "PAY-184 Reject invalid cart quantities"
git push -u origin feature/PAY-184-cart-validation
```

`git diff --cached` shows the exact changes about to be committed. `git push` sends the branch to the remote, but **does not automatically create a PR** unless the team has custom automation. Including the Jira key in the branch name or commit message supports traceability if the Bitbucket–Jira integration is configured.

### 6.3. Creating a PR in Bitbucket Cloud

1. Open the `checkout-api` repository and select **Create → Pull request**.
2. Verify that **Source** is `feature/PAY-184-cart-validation` and **Destination** is `main`.
3. Set a **Title** that clearly states the task and issue key, e.g., `PAY-184: Reject invalid cart quantities`.
4. Write a **Description** covering context, before/after behavior, key changes, testing method, and risks.
5. Select **Reviewers**, and check the **Diff** and **Commits** tabs to make sure no out-of-scope changes are included.
6. If offered by the UI, consider the **Close branch** after merge option according to the team's branch cleanup rules.
7. Select **Create pull request** to submit the proposal for review.

**You do not need to wait until the feature is perfect to open a PR:** a draft PR (when supported by the UI/team) can enable early discussion, though draft status does not replace resolving tasks and tests before merging.

### 6.4. Reviewing and Updating the PR

Reviewers read the changes in **Files changed**, inspect history in **Commits**, and use **Overview / Activity** to discuss. They can:

- Comment on the overall PR when asking about design.
- Attach comments to files/lines of code to highlight specific issues.
- Create a **task** from a comment to specify work that must be completed.
- Check build status and verify against the latest commit.
- Indicate review status such as **Approve** or **Changes requested** depending on the UI workflow.

If a reviewer spots that the `quantity = 0` case lacks a test, the author fixes it on **the same feature branch**:

```bash
git switch feature/PAY-184-cart-validation
# Add tests and update code based on feedback
git add src/checkout/validate-cart.ts test/checkout.spec.ts
git commit -m "PAY-184 Cover zero quantity edge case"
git push
```

The PR updates with the new commit. A task is marked resolved once the team confirms the requirement is met. **Previous approvals may be reset when the branch changes** if the workspace/repository enables the corresponding policy; always check the review status and test results **for the current revision**.

### 6.5. Final Decision: Merge or Decline

When conditions are satisfied, an authorized user performs **Merge** using an allowed merge strategy. If the team decides not to accept the proposal in its current state, the PR can be **Declined**.

Per Bitbucket Cloud behavior, **Decline does not automatically delete or modify the source/destination branch**. PR comments/tasks remain stored on the declined PR; a declined PR **cannot be reopened**, so proposing the same branch again requires creating a new PR. Likewise, merging a PR and cleaning up the source branch does not mean all traces of the PR vanish: commits, PR metadata, and integrated systems each have their own retention mechanisms.

## 7. Writing a PR Description So Others Understand the Decision

A title like "Fix bug" is not enough for someone taking over to know what the bug was or whether it was properly evaluated. A good description should show:

- **Why:** the business requirement, incident, or risk being addressed.
- **What changed:** code scope, before/after behavior, API/data impact.
- **How it was verified:** tests, linting, manual checks, test data.
- **What reviewers should focus on:** edge cases, performance, security, migrations, backward compatibility.
- **Traceability links:** issues/tickets, decision docs, and dependencies.

### 7.1. Reusable PR Description Example

```markdown
## Context
PAY-184: Checkout API currently accepts product quantities <= 0.

## Expected Behavior
Reject carts with invalid quantities and return a clear error.

## Changes
- Added quantity validation before calculating cart total.
- Added unit tests for negative, zero, and valid quantities.

## Verification
- Ran local unit tests.
- Confirmed CI on the latest commit after creating the PR.

## Risks and Impact
- Clients need to handle the new error code; asking API reviewers to confirm the contract.

## Links
- Jira: PAY-184 (hypothetical example).
```

**Note:** Only write "tested/ran" when tests were actually executed. For PRs involving data migrations or sensitive changes, clearly document the rollback plan, transition steps, or deployment conditions so reviewers can evaluate thoroughly.

### 7.2. Why Small PRs Are Usually Easier to Trace

A PR addressing a single objective makes the **requirement → commit → review → merge** relationship clear. PRs combining multiple unrelated goals introduce risk: one reviewer may approve the part they understand while missing another part, and operators struggle to identify which commit relates to an incident.

There is no single "correct" line limit for every project. Split changes by **independently testable behavior**: a coordinated change across multiple files that serves one cohesive goal can still be a reasonable PR.

## 8. Tracing Changes: Connecting Information Across Systems

A PR is a **linking hub**, not the sole repository of all evidence. A typical traceability chain:

```mermaid
flowchart LR
    A["Jira PAY-184<br/>Why the fix is needed"]
    B["Branch feature/PAY-184-...<br/>Where work is done"]
    C["Git commits<br/>What was changed"]
    D["PR #42<br/>Who reviewed, what was discussed"]
    E["CI/build per commit<br/>Which tests ran"]
    F["Merge into main<br/>Integration decision"]
    G["Release/deployment record<br/>Which version runs where"]
    A --> B --> C --> D --> F --> G
    E --> D
```

`#42` is only a hypothetical ID. The diagram intentionally separates **review/CI evidence** from **deployment evidence**.

| Investigation Question | Source to Query | Data to Record |
| --- | --- | --- |
| Which requirement drove the change? | Jira or work management system | Issue key, acceptance criteria, business decision. |
| Who submitted the code for review? | PR and commit list | PR ID/URL, author, source/destination. |
| What exact code was proposed? | Git commit, PR Commits/Files changed | Commit SHA, diff, file names. |
| What did reviewers object to or approve? | PR Activity, comments, tasks, review status | Discussions, responses, timestamps, task statuses. |
| Which CI ran? | PR build status, Bitbucket Pipelines, or external CI | Tested SHA, job, result, log link. |
| Who merged and when? | PR Activity/merge details and Git history | Merge timestamp, destination branch, merge strategy, commit on destination. |
| Was it actually released? | Release tag, build artifact, deployment log | Version number, artifact/digest, environment, deploy timestamp. |

### 8.1. Linking Bitbucket with Jira Work Items

When Bitbucket Cloud and Jira are properly integrated, the team can include an issue key such as `PAY-184` in the **branch name**, **commit message**, or **PR title** so Jira displays related development activity. To ensure reliable PR linking, put the issue key **directly in the title when creating the PR**, or in the associated commits; do not place it only in comments or the description expecting all links to be generated automatically.

Example:

```text
Jira issue:     PAY-184
Branch:         feature/PAY-184-cart-validation
Commit message: PAY-184 Reject invalid cart quantities
PR title:       PAY-184: Reject invalid cart quantities
```

Jira traceability depends on integration configuration, user permissions, issue key recognition rules, and sync status. In particular, permission to view a Jira work item **does not automatically grant permission to view private repositories/PRs** in Bitbucket. If a link returns 404/403, check permissions in both systems rather than assuming the source code has disappeared.

### 8.2. Why Commit SHA Matters

A branch name like `feature/PAY-184-cart-validation` can advance to new commits after each push; tags can also be moved if policy allows. A **Commit SHA** identifies a specific commit. When you need to prove the exact revision that was reviewed/tested/merged, record the corresponding SHA at the time of evaluation.

Example record learners can keep:

```text
Issue: PAY-184
PR: https://bitbucket.org/acme-eng/checkout-api/pull-requests/42
Source: feature/PAY-184-cart-validation
Destination: main
Reviewed source commit: <full SHA at review time>
CI run: <link to run tied to SHA>
Merge strategy: <actual strategy used>
Destination commit after merge: <full SHA on main>
Release/deploy reference: <release version or deployment ID if any>
```

The address and values in angle brackets are illustrative templates only; never fabricate SHAs, pipeline IDs, or test results when writing actual reports.

## 9. How Review, Approval, Tasks, and Merge Checks Differ

A PR with an "OK" comment does not necessarily have an approval; a PR with an approval has not necessarily completed tasks or CI. These statuses must be distinguished:

| Component | Meaning | Pitfall to Avoid |
| --- | --- | --- |
| **Comment** | Remark or question about the PR/file/line of code. | Treating a comment as equivalent to approval or assuming requested fixes are done. |
| **Task** | Specific action item required to address feedback. | Marking as resolved without verifying the change. |
| **Approval** | Reviewer expresses acceptance of the PR revision in its current state. | Ignoring new commits pushed after approval or approval reset policies. |
| **Changes requested** | Reviewer requests fixes before accepting. | Treating it as a Git error or ignoring it without discussion. |
| **Build status** | Test/build execution result on a commit. | Assuming a green build guarantees all requirements are met. |
| **Merge checks** | Suggested/required conditions before merging. | Assuming checks always block merges on every Bitbucket Cloud plan. |
| **Branch restrictions** | Restricts who can push/merge on specific branches/patterns. | Assuming Write permission allows actions on all branches. |

In **Bitbucket Cloud**, standard merge checks may only **warn** on plans without enforcement features. The **Prevent a merge with unresolved merge checks** option to block merging when conditions are unmet belongs to **Bitbucket Premium** and must be configured. Branch restrictions need to work alongside them to prevent direct pushes that bypass PRs. Additionally, a PR author can approve their own PR, but the author's own approval **does not count toward the minimum number of approvals** in the corresponding merge check.

### 9.1. Checking CI on the Right Commit

A common scenario:

1. Commit `C1` ran tests and had a green result.
2. A reviewer asks for additional error handling; the author pushes commit `C2`.
3. The PR still shows the green build history from `C1`, while `C2` is pending or has failed.

The merge decision must verify test results for the **latest commit applicable to the PR** and the conditions required by the team. Bitbucket displays build status on the PR and in the Commits list when Pipelines or an integrated CI reports status. When using a self-hosted runner, the runner is strictly a **job execution environment**, not a PR approver.

### 9.2. Using Comments and Tasks to Record Quality Decisions

**Example of a poor comment:**

> Wrong, fix this.

**Example of a traceable comment:**

> Why does the function accept quantity = 0? Per PAY-184, this value must be rejected. Please add tests for 0 and -1, then update API error handling.

The author should reply with "fixed in commit SHA X, added tests Y" and ask the reviewer to verify the task. Avoid commenting only "done" if readers cannot tell what changed.

## 10. PR Statuses and Their Traceability Meaning

| Status | Meaning | What Else to Check |
| --- | --- | --- |
| **Open** | PR is still awaiting evaluation or merge conditions. | Diff, new commits, reviewers, tasks, CI. |
| **Merged** | Proposal has been merged into the destination branch using the chosen strategy. | Post-merge destination commit, history, and actual deployment. |
| **Declined** | Current proposal was rejected/closed without merging via that PR. | Decline reason, comments/tasks, and whether a replacement PR exists. |

**Declined is not the same as "deleting code"**: branches/commits may still exist depending on branch cleanup practices. Merged also does not guarantee the source branch still exists; during merge, you may choose to close/delete the source branch if workflow allows.

### 10.1. Merge Strategy Affects Commit Traceability

| Merge Strategy | General Result | History Lookup Notes |
| --- | --- | --- |
| **Merge commit** | Preserves feature commits and creates a merge commit when needed. | Usually easy to trace the branch and source commits. |
| **Squash** | Combines changes into a new commit on the destination branch. | Feature commit SHAs do not appear as individual commits on `main`; preserve the PR URL and source SHAs. |
| **Fast-forward** | Advances destination branch to the new commit if history permits. | May not produce a separate merge commit; check PR metadata. |
| **Rebase + merge/fast-forward** | Replays commits according to Bitbucket's strategy. | SHAs can change because commits are recreated; check the actual SHA on the destination branch. |

Running `git merge` or `git push` directly from a local machine can also put code onto the destination branch if permissions allow, but **does not guarantee PR metadata/status will be recorded the same way as a UI merge**. In particular, certain manual squash operations can leave the PR Open even though changes have been applied to the destination branch. If the organization needs decision traceability through PRs, standardize the merge workflow and avoid out-of-band shortcuts.

### 10.2. Revert Differs from Deleting History

When a bug is discovered after merging, the team can create a **revert** change via Git/Bitbucket and open a new PR for review. A revert creates new history to reverse behavior; it does not mean old commits or review history are erased. Bitbucket Cloud supports a **Revert** action from a merged PR through a workflow that creates a branch and reverse PR.

Link the revert PR to the original PR, bug issue, rationale, and test results so the traceability chain remains intact.

## 11. Limitations: PRs Support Traceability, Not Immutable Logs

Events and comments in Bitbucket can be edited or deleted depending on capabilities and permissions; administrators can modify repository settings; some branches/tags can be moved or deleted. Therefore, **a PR is a traceability hub in the development workflow**, but it does not by itself guarantee immutable retention for legal/audit purposes.

Pay special attention to the following:

- **Comments can be deleted or become outdated** after code changes; use Activity/commit-scoped diffs to read the right context.
- **Approvals can change** when new commits arrive or per reset settings; do not use a screenshot of an old approval to prove later revisions were reviewed.
- **A PR ID does not itself contain all build artifacts**. Proving deployment requires build IDs, artifact digests, releases, and deployment logs.
- **Author name/email in Git commits can be configured by the author**; do not rely on them alone as identity verification. If higher assurance is needed, use appropriate identity policies, authentication, and commit signing.
- **A Git SHA identifies a Git object, not the business rationale**. Read the commit and linked PR/Jira to understand why the change occurred.
- **PR viewing permissions depend on the repository**: Jira access does not automatically grant read access to a Bitbucket private repo; avoid copying sensitive diffs into public channels.
- **Webhooks only emit events** and do not replace long-term audit storage; receiving systems must verify the source and handle idempotency/retries by design.
- **CI/CD data and comments have different retention policies** depending on product, plan, and configuration; if long-term auditing is needed, design dedicated compliant storage.

Clearly separate the **change verification workflow** (PR) from **long-term compliance assurance** (audit logs, retention, evidence archive). When formal evidence is required, administrators must verify the actual source, timestamp, permissions, and retention policies.

## 12. Scenario Practice: From PAY-184 to a Merged PR

### 12.1. Context

Team `PAYMENTS` owns the `checkout-api` repository. Direct pushes to `main` are restricted. **An** develops the change, **Binh** is the API reviewer, and **Chi** holds merge authority under the workflow. Issue `PAY-184` requires rejecting invalid quantities before calculating checkout totals.

Practice inputs:

- Hypothetical repository `acme-eng/checkout-api`, destination branch `main`.
- Source branch `feature/PAY-184-cart-validation`.
- Source file `src/checkout/validate-cart.ts` and test `test/checkout.spec.ts`.
- A CI unit test job, if the team has Bitbucket Pipelines or an external tool enabled.

### 12.2. Suggested Execution

**Step 1 — An prepares the PR.** An records real test results, pushes the branch, and opens a PR titled `PAY-184: Reject invalid cart quantities`, describes before/after behavior, and requests Binh to review.

**Step 2 — Binh inspects.** Binh opens **Files changed** to read the logic, **Commits** to check the SHA, then creates a task "add test for quantity = 0." Binh marks **Changes requested** if the team's review mechanism supports it.

**Step 3 — An addresses feedback.** An adds the test, pushes a commit to the same branch, replies to the task with the relevant SHA, and asks Binh to re-review. The PR updates; there is no need to create a new PR just for adding commits.

**Step 4 — Check CI.** Both verify the **latest commit** of the PR and open its corresponding build status; if the build has not run or failed, record the actual status instead of reporting "passed."

**Step 5 — Decision.** Binh approves once satisfied with the behavior; Chi verifies merge checks and branch permissions, then merges according to policy. If the requirement is no longer valid, they can choose Decline and document the reason.

**Step 6 — Complete traceability.** Record the PR URL, issue PAY-184, post-merge SHA on the destination branch, related build, and release/deploy record **if one actually exists**. Delete the feature branch only when no dependent work remains and organizational policy permits.

### 12.3. Sample Evidence Table

| Stage | Evidence to Keep | Example Record |
| --- | --- | --- |
| Requirement | Jira issue/acceptance criteria | `PAY-184`: quantity must be greater than 0. |
| Implementation | Source branch and commit SHA | `feature/PAY-184-cart-validation`, actual SHA. |
| Proposal | PR ID, title, source/destination | Hypothetical PR `#42` into `main`. |
| Review | Comments/tasks, replies, approvals | Task for quantity 0 test resolved, reviewer confirmed. |
| CI | Run URL and tested SHA | Unit tests on latest commit: record actual result. |
| Integration | Merge time, strategy, target commit | Recorded from PR/Git history. |
| Release | Tag, artifact, and deployment record | Record only if deployment actually occurred. |

Expected outcome: learners can clearly answer **who proposed it, why, which code, who reviewed it, which change was tested, what decision was made, and how far it was integrated**, without confusing "merged" with "deployed."

## 13. Common Mistakes When Using PRs for Traceability

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| PR has many unrelated changes | Branch created from the wrong base or carries commits from another task. | Verify source/destination, merge base, commits, and diff before requesting review. |
| Reviewers do not understand the purpose | Title/description is too vague. | Add issue key, before/after behavior, tests, and risks. |
| PR lacks Jira linkage | Misconfigured integration or issue key omitted from title/commits at creation time. | Check integration; use the exact key when opening a new PR and in commits/branches. |
| Reviewer approved, but PR still cannot merge | Missing merge permission, open tasks/CI/checks, or branch restriction. | Check checklist, branch permissions, and plan/configuration rules. |
| Build is green, but latest commit was not tested | Source branch received a new commit after the build. | Check status by the latest commit's SHA and rerun required jobs. |
| Old comment "disappeared" from diff | Code lines changed, marking the comment outdated. | Check the outdated comments list or Activity feed. |
| PR declined, author keeps pushing, PR does not update | Decline closes the proposal and stops tracking new commits on the branch. | Create a new PR from the appropriate branch after agreeing to proceed. |
| Cannot find feature commit SHA on `main` after squash | Squash creates a new commit on the destination. | Follow the PR URL and locate the squash commit on the destination branch. |
| Jira shows PR, but user gets denied clicking Bitbucket link | Jira permission does not grant Read access to private repositories. | Grant scoped Read access or share a compliant summary. |
| PR merged, but deployment has not happened | Merge and deploy are separate stages. | Check Pipelines, artifacts, tags, and deployment logs. |

## 14. Checklist Before Submitting and Before Merging

**For the PR Author:**

- [ ] Source and destination match the correct repository/branch.
- [ ] PR title and description explain *why*, *what changed*, and *how it was tested*.
- [ ] Related issue key/link is included if the organization uses Jira.
- [ ] Diff contains no code from other tasks, generated build files, or secrets.
- [ ] Commit messages are clear; author has self-reviewed the diff and run appropriate tests.
- [ ] Selected reviewers knowledgeable about the code/business domain.
- [ ] Documented risks, API/data impact, and incident handling/rollback steps.

**For the Reviewer or Merger:**

- [ ] Reviewed the latest diff and commits rather than relying on an earlier review.
- [ ] Important comments and tasks are resolved or have recorded decisions.
- [ ] Approvals reflect the current state of the PR.
- [ ] CI/build status has been checked on the appropriate latest commit.
- [ ] Confirmed branch restrictions, merge checks, and merge permissions.
- [ ] Selected merge strategy fits history conventions and rollback needs.
- [ ] PR URL, post-merge target commit, and release links are recorded when traceability is required.

## 15. Self-Check Questions

**Question 1.** Why does `git push` to a feature branch not automatically open a pull request?  
**Answer:** Push only updates Git objects/references on the remote; a PR is a separate Bitbucket collaboration object with source/destination, reviewers, comments, and status.

**Question 2.** A PR is intended to bring a feature into `main`. What should the source and destination be?  
**Answer:** Source is the feature branch containing the changes; destination is `main` or the integration branch defined by the team.

**Question 3.** A reviewer comments "add a test for quantity = 0" and the author pushes an additional commit. Should a new PR be created?  
**Answer:** Usually no. Pushing commits to the same source branch updates the PR; re-check review status and CI for the new commit.

**Question 4.** Is "PR approved" enough to conclude it has been merged?  
**Answer:** No. Approval is one part of review; merging also depends on permissions, PR state, branch restrictions, and merge checks.

**Question 5.** The team wants to block merging when tasks remain open or builds fail. Do default merge checks always block merges?  
**Answer:** No. On Bitbucket Cloud, conditions may only warn; enforcing checks requires a supporting plan/configuration, such as Premium with the option enabled to prevent merging when checks are unmet.

**Question 6.** A PR was merged using Squash. Why might the source commit SHA not appear individually on `main`?  
**Answer:** Squash creates a new commit combining the changes, so tracing requires combining PR metadata with the destination commit SHA.

**Question 7.** Why might placing an issue key only in a comment or editing the PR title after creation fail to create the expected Jira link?  
**Answer:** Link detection can occur at PR creation time and rely on the title or commits containing the issue key; proper integration and placing the key from the start are needed.

**Question 8.** When a PR is Declined, are the branches automatically deleted?  
**Answer:** No. Declining does not alter the source/destination branches; comments/tasks on the declined PR are preserved, but proposing again requires creating a new PR.

**Question 9.** Is a green build on commit `C1` sufficient to prove newly pushed commit `C2` passed CI?  
**Answer:** No. You must inspect the build status of the exact latest commit and required checks.

**Question 10.** Can a PR alone provide proof of production deployment?  
**Answer:** A PR shows the proposal and merge outcome; you must cross-reference release artifacts, tags, pipelines, and deployment records to determine what version is actually running.

**Question 11.** Someone sees a PR in Jira but cannot read the diff in a private Bitbucket repository. What could be the cause?  
**Answer:** Jira and Bitbucket maintain separate permission models; permission to view an issue does not automatically grant Read permission on a Bitbucket repository.

**Question 12.** When investigating an issue six months later, why should you keep the commit SHA alongside the PR link?  
**Answer:** Branches and current diffs can change; the SHA identifies the exact code revision reviewed or tested at a specific point in time.

## 16. Takeaways

**A pull request is a code integration proposal backed by evidence and discussion**, helping the team move from "having new commits" to "understanding changes, evaluating risks, and recording decisions." For strong traceability, connect **issue → branch/commit → PR → review/tasks → CI by SHA → merge → release/deploy**. A PR is a vital link in Bitbucket's collaboration workflow, yet Git data, Jira, Pipelines, and release systems are also needed to fully answer what changed and when the change actually went into service.

### Official References

- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): creating a PR, source/destination, title/description, and reviewers.
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): diff, comments, tasks, activity, approvals, and commit review.
- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/): collaboration and review significance.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): merge checks and enforcement on Premium.
- [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/): build statuses per commit.
- [Atlassian — Decline a pull request](https://support.atlassian.com/bitbucket-cloud/docs/decline-a-pull-request/): declined state and retaining comments/tasks.
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/): merge strategies and impact on commit history.
- [Atlassian — Integrate Bitbucket and Jira](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-cloud-and-jira-together/): linking work items and development activity.
- [Atlassian — Jira issue keys do not show on Pull Request Jira tab](https://support.atlassian.com/bitbucket-cloud/kb/jira-issue-keys-do-not-show-on-pull-request-jira-tab/): key recognition conditions when creating a PR.
- [Atlassian — Why can I not see the Bitbucket repository while I can see commit and pull request information in Jira?](https://support.atlassian.com/bitbucket-cloud/kb/why-can-i-not-see-the-bitbucket-repository-while-i-can-see-commit-and-pull-request-information-in-jira/): Jira and Bitbucket permissions are independent.
