# Creating Review Tasks and Verifying Completion

In a development team using Bitbucket, a pull request (PR) often receives many remarks: some explain design choices, some ask questions needing answers, and some highlight bugs that **must be fixed before code integration**. If everything stays inside comment threads, teams can easily overlook required work—especially when the author pushes more commits, reviewers rotate shifts, or a PR spans several days. A **review task** turns a specific issue into a trackable work item with a status that can be marked complete after verification.

This lesson belongs to the **Code Review** chapter of the **`COLLABORATION_BITBUCKET`** module: organizing collaboration across workspaces, Git repositories, branches, pull requests, code reviews, and merge checks; combining Bitbucket Pipelines, runners, webhooks, and security controls to manage changes and releases. The focus of this lesson is **creating actionable tasks, fixing and checking results, and verifying a task is resolved**—not merely clicking a close button.

> **Version note:** Examples follow workflows commonly seen in **Bitbucket Cloud**. Item names like **Tasks**, **Create task**, **Add task**, **Resolve**, and UI locations may vary by interface, account permissions, or Bitbucket Data Center. Feature availability, merge check enforcement, and admin permissions depend on configuration, service plan, and version; do not assume every option exists in every workspace.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **comment**, **review task**, **approval**, **merge check**, and **merge permission**.
2. Create a review task linked to a change in a PR, clearly stating the required fix and acceptance criteria.
3. Track **open/resolved** status, locate tasks in a PR, and re-evaluate them after new commits.
4. Verify a fix using the diff, commits, tests, and author's reply before confirming completion.
5. Understand how unresolved tasks relate to merge checks and when reviewers must re-check.
6. Build a review checklist applicable to Git repositories, business code, APIs, security, and CI/CD workflows.

## 2. Distinguishing Comments, Tasks, Approvals, and Merge Checks

| Item | Purpose | Example | Are they interchangeable? |
| --- | --- | --- | --- |
| **Comment** | Ask questions, discuss, explain, or make optional suggestions. | "Why is caching used at this step?" | Does not automatically carry a task status requiring resolution. |
| **Review task** | Track a concrete item that the author/team must resolve and verify. | "Add a test where a user who does not own the transaction requests a refund." | Not an approval or automatic proof that code is correct. |
| **Approval** | Reviewer expresses an overall assessment of the PR at the time of review. | "Reviewed the changes and approved per team workflow." | Does not auto-resolve tasks; re-review may be needed after new commits. |
| **Merge check** | Technical/process condition configured to check before merging. | "No unresolved tasks", "minimum approvals", "successful build". | Enforcement level must be verified in the actual environment. |
| **Merge permission** | Permission of the user/account performing the merge action. | Maintainer is permitted to merge into `main`. | Having merge permission does not mean the PR satisfies all checks. |

**Example:** A reviewer writes "This function name is slightly unclear" as a comment; the author can explain it. But if the reviewer discovers a missing authorization check before processing a refund, they should create a task with clear acceptance criteria. Once the author fixes the code and the reviewer confirms the fix meets requirements, the task can be **Resolved**. The PR may still need to wait for the pipeline and additional approvals before merging.

### 2.1. When to Create a Task Instead of Just a Comment

Use a task when:

- The issue requires a **mandatory action** before merging, such as a logic bug, missing critical test, or security risk.
- You can define **completion criteria** and verify them objectively.
- Resolution needs tracking across multiple commits or across different reviewers.
- The team's policy requires agreed tasks to be closed before integration.

Use a regular comment when:

- Only asking exploratory questions or discussing an unresolved design option.
- Suggesting improvements outside the current PR scope that are not merge conditions.
- Giving positive feedback or informational guidance.

**Do not turn every comment into a task.** Too many tiny, vague, or duplicate tasks drown out important signals. Conversely, do not leave a critical bug as a plain comment and expect everyone to remember it.

## 3. Lifecycle of a Review Task

```mermaid
flowchart TD
    A["Reviewer reads diff and identifies issue"] --> B["Create task with action and acceptance criteria"]
    B --> C["Unresolved / Open task"]
    C --> D["Author fixes code, adds tests, pushes commit"]
    D --> E["Reply with evidence and new commit"]
    E --> F{"Reviewer verifies criteria met?"}
    F -->|"No"| G["Keep task open; explain missing pieces"]
    G --> D
    F -->|"Yes"| H["Resolve task / mark complete"]
    H --> I["Review overall PR and merge checks"]
    I --> J{"New changes introduced issues?"}
    J -->|"Yes"| K["Re-review; create or reopen task if supported"]
    K --> C
    J -->|"No"| L["PR eligible for merge per policy"]
```

A task passes through **three distinct decisions**:

1. **Is there work to fix?** The reviewer identifies the bug and creates the task.
2. **Did the author perform the fix?** The author supplies code/tests/explanation.
3. **Does the fix meet the criteria?** The reviewer is responsible for inspecting and confirming.

In Bitbucket, task status can be represented as open and resolved. Clicking **Resolve** primarily updates tracking state; it **does not run tests, does not verify logic automatically, and does not grant approval**.

## 4. Preparing a PR So Reviewers Can Create Quality Tasks

Before reviewing, clarify:

- **Source and destination:** Which branch do commits come from, and are they going into `main` or a release branch?
- **Requirement scope:** Ticket/bug report, expected behavior, and cases explicitly out of scope for the PR.
- **Code changes:** File diffs, commits, configs, migrations, docs, and related tests.
- **CI status:** Which **commit** did Bitbucket Pipelines or the test system run on? Did it pass, fail, or not run yet?
- **Integration risks:** Data, API contracts, access permissions, environment variables, webhooks, runners, and rollback capability.
- **Team rules:** Which tasks are mandatory before merge; who is authorized to grant exceptions?

Creating tasks on the right diff version gives the assignee proper context. If the PR has new commits, check whether you are looking at the **current diff** or an earlier commit's discussion; a comment attached to earlier lines may have become *outdated*.

### 4.1. PR Template with Enough Context to Start Review

```markdown
## Goal
PAY-142: Users may only refund transactions they own.

## Changes
- Verify transaction ownership on the server side.
- Handle unauthorized request cases.
- Add unit/integration tests for boundary cases.

## Testing
- Unit tests: run locally.
- Bitbucket Pipelines: see build attached to the latest PR commit.

## Risks
- Changes error codes returned by the refund API.
- Need to monitor rejected request rate after release.
```

The author does not need to put every technical detail in the PR, but must supply enough so reviewers know the **expected behavior** when creating tasks and verifying fixes.

## 5. Creating a Review Task in Bitbucket

### 5.1. From a Code Snippet in the Diff

Typical workflow on Bitbucket Cloud:

1. Open the **workspace** and **repository** containing the PR to review.
2. Go to **Pull requests**, select the PR matching the ID/ticket, and verify source/destination.
3. Open **Files changed** or the equivalent diff view.
4. Locate the file and lines with the issue. Select the line or open the comment box at that context.
5. Use **Create task / Add task** if shown in the review area; depending on the UI, tasks can be added inside a comment or in the PR's **Tasks** panel.
6. Enter a **specific action** and **completion criteria**, then save.
7. Find the newly created task in the PR's task list to confirm it saved properly and remains unresolved.

If the UI does not show a task button in that spot, check the PR task management controls for your version. Never assume every comment can become a task, or that everyone who can view a PR has permission to create/resolve tasks.

### 5.2. From the PR Tasks List

Some interfaces allow creating tasks in the overview or PR task list without anchoring directly to a single line. This works well for cross-file concerns: missing integration tests, needed documentation updates, unassessed migration strategies, or missing rollback plans.

When creating a non-line-anchored task, **explicitly name files, functions, scope, and commit/diff links** in the description to avoid "not knowing where to fix it".

Example of a PR-wide task:

> **Add tests for unauthorized refund flow:** test user A requesting a refund for user B's transaction; confirm the API rejects it and creates no refund record. Attach test results on the final commit before resolving.

### 5.3. Writing Verifiable Tasks Using a Template

Suggested formula:

```text
[Required action] + [Location/condition] + [Expected result] + [Verification evidence]
```

Examples:

| Weak task | Better task |
| --- | --- |
| "Fix security." | "In `refundService.authorize()`, use the identity from the authenticated session instead of client-supplied `userId`; cross-user access test must be rejected." |
| "Missing test." | "Add an integration test sending two refund requests with the same idempotency key; confirm two refunds are not created." |
| "Optimize query." | "Avoid N+1 when loading a list of 100 transactions; add a benchmark/trace comparing query counts before and after." |
| "Update docs." | "Document the new refund API error code in API docs with client examples; confirm the integration team received the change." |
| "Check pipeline." | "Verify the security test job runs on the PR's latest SHA and passes; share the build link in the discussion." |

A good task can be two to three sentences long, but should not bundle **multiple unrelated independent requirements**. If three bugs need fixing across three different files, create three tasks so the assignee and reviewer can verify each one separately.

## 6. Illustrative Scenario: Missing Refund Ownership Check

Suppose PR `PAY-142` modifies a refund handler. Below is a **simplified TypeScript snippet to illustrate risk**, not a Bitbucket API:

```typescript
// Before fix: client-supplied userId is not authentication evidence.
async function refund(request: RefundRequest) {
  const ownerId = request.body.userId;
  const payment = await payments.findById(request.body.paymentId);
  if (payment.ownerId !== ownerId) {
    throw new ForbiddenError();
  }
  return refunds.create(payment.id);
}
```

A client could supply someone else's `userId`. Instead of merely commenting "unsafe", the reviewer creates a task:

```text
TASK — Verify ownership using authenticated identity

Location: refund() in payment/refund service of PR PAY-142.
Action needed:
- Obtain actorId from a trusted server-side authentication context.
- Compare actorId with the transaction's ownerId before creating a refund.
- Preserve the rule of not leaking another user's transaction details.

Acceptance criteria:
1. The owner can refund when business rules are satisfied.
2. Non-owners receive an appropriate rejection response.
3. No refund is created on unauthorized requests.
4. Unit/integration tests for these cases pass on the PR's final commit.
```

The author might fix it along these lines:

```typescript
// Illustrative example: request.auth is populated by verified middleware.
async function refund(request: AuthenticatedRefundRequest) {
  const actorId = request.auth.userId;
  const payment = await payments.findById(request.body.paymentId);
  if (!payment || payment.ownerId !== actorId) {
    throw new ForbiddenError();
  }
  return refunds.create(payment.id);
}
```

This is a sketch, not a complete patch: a production app still needs transaction state checks, atomicity, idempotency, role-based permissions, and error response standards. To resolve the ownership task, the reviewer must see **how the trusted identity is obtained** and **tests proving the check passes**, not merely a variable rename.

## 7. Handling Tasks as the PR Author

Once the reviewer creates tasks, the author is responsible for **reading and understanding the requirements** and replying traceably.

### 7.1. Identifying What Needs Fixing

1. Open the PR and view the open **Tasks** list.
2. Read the comment/diff context and acceptance criteria for each task.
3. If a requirement is ambiguous, ask the reviewer before editing; record the decision in the same discussion thread.
4. Categorize: code fix, extra test, doc update, config adjustment, or explanation needed to close the task legitimately.
5. Check whether the task was anchored to lines modified in newer commits; do not ignore it just because a note is marked *outdated*.

### 7.2. Fix on the Source Branch, Do Not Push Directly to Destination

```bash
# In a clone of the repository, check the active branch.
git status
git branch --show-current

# Example name of the PR's source branch.
git switch feature/PAY-142-refund

# After editing code/tests, inspect the diff and check for whitespace errors.
git diff
git diff --check

# Stage only files related to the fix.
git add src/refunds/refund-service.ts tests/refunds/refund-service.test.ts
git commit -m "Verify authenticated refund ownership and add tests"

# For PRs from the same repository: origin points to the shared repo.
# For PRs from a fork: origin typically points to the contributor's fork.
git push origin feature/PAY-142-refund
```

File and branch names are illustrative; substitute actual values and run the project's test/build suite. Before pushing, verify the remote and PR branch. Never use force push or an admin account to bypass branch restrictions just to make a task "done".

### 7.3. Provide Evidence and Request Re-Review

A good reply:

> **Addressed the refund ownership check task:** commit `<sha>` reads `actorId` from the server-side auth context; added a test for a non-owner user confirming no refund is created. Pipeline on the new commit passed. Please re-check criteria 1–4 before resolving.

Depending on team workflow, the author may be permitted to change task status themselves. However, for security or high-risk issues, **an independent reviewer or responsible owner should verify**. Even if the team lets authors resolve tasks, evidence must still be provided so reviewers can inspect and reopen the request if unmet.

## 8. Confirming Task Completion as the Reviewer

**Confirming completion** does not mean merely seeing "done" or a new commit. Reviewers must evaluate the **current fix**:

1. **Read the author's reply:** locate the commit or diff region containing the fix; check what the task asked for.
2. **Compare code against criteria:** check logic, boundary cases, newly introduced bugs, and interactions with other files.
3. **Read the tests:** tests must simulate the actual risk, include proper assertions, and fail if the bug returns.
4. **Check CI:** the pipeline/build must correspond to the **latest commit** or the revision required by the team; a "success" status on an older commit is insufficient.
5. **Check operational impact:** are migrations, logging, secrets, webhooks, or runners affected? Is deployment testing or documentation needed?
6. **Reply on the task:** briefly note verification evidence; if incomplete, keep the task open and specify missing criteria.
7. **Resolve when met:** use the corresponding Resolve/Mark complete action in the UI, then verify the task list shows the item resolved.

If you cannot find the Resolve button, check permissions and UI version; do not treat the inability to click the button as a reason to delete comments or bypass merge requirements.

### 8.1. Evidence Matrix for Different Task Types

| Task type | Conditions to verify before resolving |
| --- | --- |
| **Business logic fix** | Code handles valid/invalid cases correctly; tests demonstrate behavior. |
| **Missing test** | Test added, executed on the relevant commit, and asserts against regressions. |
| **Security/authorization** | Never trusts unauthenticated input; includes negative tests, access scope checks, and error paths. |
| **Performance** | Appropriate measurement evidence (queries, latency, memory), not just claiming "faster". |
| **Documentation/API contract** | Matching doc updates, e.g. request/response examples, clear to API consumers. |
| **CI/CD** | Pipeline status on the right revision, config avoids leaking secrets and does not break release flow. |
| **Migration/schema** | Compatibility plan, rollback, or safety verification against existing data. |

### 8.2. When the Author Pushes Back on a Request

A task can be closed as **no longer applicable**, not necessarily because new lines of code were written. For instance, a reviewer asks for retries, but the team agrees the endpoint is non-idempotent and automatic retries would cause risk. In that case:

- Discuss with rationale and evidence, rather than simply writing "won't fix".
- Record the decision in the PR: drop the request, pick another approach, or move it to a separate work item with an owner/ticket.
- If the issue affects pre-merge safety conditions, an authorized owner must approve the exception.
- Resolve the task per workflow once the decision is documented; do not "close it to clean up" without consensus.

To avoid confusion, explicitly state **"fixed and verified"** or **"agreed not needed in this PR"** when closing the task.

## 9. Using Tasks Alongside Branch Restrictions and Merge Checks

In a repository with a protected `main` branch, teams can configure merge checks for **unresolved PR tasks**, approvals, and builds. However, availability as well as whether a check only warns or actually blocks merging must be verified against the Bitbucket Cloud plan and active policies.

### 9.1. Protective Layers to Combine

| Protection layer | Question it answers | What it cannot replace |
| --- | --- | --- |
| **Review tasks** | Have agreed action items been addressed? | Does not prove code or test quality by itself. |
| **Reviewer approval** | Has a responsible person reviewed and accepted the PR? | Does not automatically close open tasks. |
| **Build/CI status** | Did tests and automated steps pass on the right revision? | Does not replace human security and business logic review. |
| **Branch restrictions** | Who may push/merge to the target branch and via what path? | Does not verify tasks were solved properly. |
| **Merge checks** | Are configured pre-merge conditions met? | Does not ensure risks outside configured checks were evaluated. |

Example team policy configuration:

```text
For PRs into main:
- No direct pushes to main by regular developer accounts.
- Every task marked mandatory must have resolution evidence.
- An independent reviewer inspects fixes for security issues.
- CI/tests on the final commit pass requirements.
- A user with merge permission verifies all statuses before merging.
```

This is a **proposed convention**, not machine configuration to copy into Bitbucket. Adjust to risk level and plan/version capabilities; if the "no unresolved tasks" merge check is not enforced on your system, the team must include a manual review step or equivalent control.

### 9.2. Pre-Merge Inspection Steps

1. Inspect the Tasks list: are any items unresolved? If so, why and who owns them?
2. Scan comments for important discussions that **were not turned into tasks**.
3. Check approval status and the PR's reviewer requirements.
4. Check pipeline/build status for the exact current PR commit; if the PR comes from a fork, control secrets/runners when running untrusted code.
5. Check merge conflict warnings or stale branch indicators.
6. Merge only when target branch policies, action permissions, and evidence satisfy requirements.

Specifically, **resolving all tasks does not automatically make the Merge button valid**: approvals may still be missing, permissions may be lacking, or CI may be failing.

## 10. Tasks Anchored to Older Diffs and Continuously Changing PRs

A PR is a living object: the author may push more commits, rebase, or restructure files, causing line-specific comments to become outdated. Evaluate tasks by the **intent** of the requirement, not just the line address.

- **Line deleted but bug still exists elsewhere:** keep the task open and point out the new location; do not resolve just because the old line disappeared.
- **Design changed making the requirement obsolete:** reviewer verifies the new solution and states the reason for resolving.
- **Resolved task regresses later:** reopen if supported by the UI; otherwise create a new task linking back to the old discussion.
- **CI has not run after a new commit:** do not use a green status from a prior commit as evidence.
- **PR retargeted to a different branch/repository:** check source/destination, commits, and review scope; old tasks may lack full context.

For durable citations, share a **permalink to the file/line at a commit SHA** instead of writing "line 42 on main". When verifying a fix, compare the exact SHA that produced the current PR state against the task fix.

## 11. Permissions, Responsibilities, and Security in Task Management

### 11.1. Clear Role Separation

| Role | Task responsibility | What NOT to do |
| --- | --- | --- |
| **PR Author** | Read requirements, fix code, add tests, reply with evidence. | Mark complete before necessary edits/agreement exist. |
| **Reviewer** | Identify bugs, create tasks, inspect fixes, verify criteria. | Turn every personal preference into a merge blocker. |
| **Maintainer/repository admin** | Configure review flow, branch restrictions, and merge checks within granted permissions. | Grant workspace admin just so users can create/close tasks. |
| **Security/DevOps owner** | Review tasks involving credentials, pipelines, runners, webhooks, and deployments. | Paste secrets into comments, tasks, or logs just to prove an issue. |
| **Merger** | Check permissions, task status, approvals, and policy checks. | Treat an enabled Merge button as proof every risk was reviewed. |

Not every action in this table is an independent Bitbucket system permission. **Working roles** and **account permissions** may differ; always verify the actual capabilities of assigned accounts.

### 11.2. Security Tasks Must Have Context Without Exposing Data

When finding a secret, token, SSH private key, or customer data in a PR:

1. Stop sharing sensitive details in public comments/tasks; move to an approved security handling channel.
2. Create a safe task such as "Revoke the credential present in the diff and replace with a managed secret; verify old credential is no longer used."
3. Coordinate token revocation/rotation, log inspection, and impact assessment.
4. Plan history cleanup if needed; **removing a secret in a newer commit does not invalidate the exposed secret**.
5. Do not resolve simply because the secret string disappears from the current diff; confirm the credential has been revoked per policy.

Tasks for CI infrastructure should require testing jobs/runners in an appropriate environment. Scripts from forked PRs or untrusted contributors should not automatically receive production deployment variables when verifying a fix.

## 12. Common Errors and Fixes

| Issue | Common cause | Resolution |
| --- | --- | --- |
| Reviewer comments, but author misses it. | Feedback was not logged as an actionable task. | Create a task with clear criteria and track via the PR Tasks list. |
| Task says only "fix this", leading to wrong fix. | Missing location, expected behavior, and acceptance test. | Rewrite task specifically and align with the author. |
| Task marked done, yet code is unfixed. | Confusing status change with result verification. | Check diff/commits/tests; reopen or create a follow-up task if unmet. |
| Old task becomes *outdated* after push. | Diff positions shifted. | Read original requirement, locate new position, and judge by intent. |
| Reviewer sees green tests, but from an older commit. | Pipeline failed or did not run on the new fix. | Verify the build SHA and re-run tests per workflow. |
| PR cannot merge despite zero open tasks. | Other merge checks remain, missing approvals, conflicts, or missing permissions. | Read PR messages and satisfy the actual condition. |
| PR merges even with open tasks. | Merge check disabled or unenforced; loose policy. | Audit real settings; add manual verification or supported enforcement controls. |
| One task packs too many edits. | Multiple independent issues merged into one. | Split into separate tasks with individual criteria. |
| Author fixed it, but reviewer does not know. | Did not reply in the task or link the commit. | Comment with commit link/evidence and request re-review. |
| Reviewer wants to Resolve, but no button exists. | Different version/UI or insufficient permission. | Check permissions and UI features; ask an authorized user per workflow. |
| Comment accidentally leaks confidential info. | Pasted logs with tokens or customer data into PR. | Stop sharing, handle as an incident, and replace with sanitized description. |

## 13. Hands-on Exercise: Reviewing PR PAY-142

### 13.1. Context

Illustrative repository `acme-engineering/payments-api` has a PR from `feature/PAY-142-refund` into `main`. The PR adds a refund API but lacks negative tests and uses `userId` from the client instead of an authenticated identity.

**Participants:** An is PR author, Binh is backend reviewer, Cuong is security reviewer; repository maintainer manages branches and merge checks.

### 13.2. Practice Steps in a Test Environment

1. **Open PR:** Binh inspects title, description, commits, diff, and Pipelines, confirming source/destination.
2. **Create security task:** Binh selects the code reading `userId` from the request and writes a task to switch to server-side authenticated identity with criteria for non-owners.
3. **Create testing task:** Cuong creates a task to add an integration test where user A requests a refund for user B's transaction, asserting no refund is created.
4. **Author fixes:** An updates the source branch, pushes commits, and replies with the SHA and test results for each task.
5. **Re-review:** Binh checks the identity source and data exposure risk; Cuong reads the negative test and confirms the build ran on the final commit.
6. **Confirm:** If satisfied, both tasks are resolved per workflow; if not, keep open and note missing criteria.
7. **Pre-merge check:** Inspect Tasks, approvals, CI, branch restrictions, and merge checks; ask an authorized merger to proceed only when all conditions truly pass.
8. **Post-merge monitoring:** Record PR/ticket and monitor the refund flow per release procedures; if a regression occurs, open a new work item rather than assuming old tasks guarantee bug-free code forever.

### 13.3. Outcome Evaluation

| Criterion | Expected result |
| --- | --- |
| Task creation | Two concrete, non-overlapping tasks, each with pass criteria. |
| Traceability | Each task links to the relevant file/snippet or PR context. |
| Response | Author supplies corresponding commits and test results. |
| Verification | Reviewers inspect code/tests on the new revision rather than trusting "done". |
| Status | Satisfied tasks are marked resolved; unmet ones stay open. |
| Merge workflow | Approvals, CI, and merge checks are evaluated independently of task state. |
| Security | No leaked secrets or skipped checks on untrusted code. |

## 14. Review Team Checklist

**When creating tasks**

- [ ] Confirmed correct PR, source/destination branches, and commit under review.
- [ ] Issue truly requires action; not just an optional opinion.
- [ ] Description clearly states location or context to handle.
- [ ] Includes expected outcome and verification criteria.
- [ ] Owner/responsible party and priority can be identified per team process.
- [ ] No confidential info or customer data placed inside the task.

**When the author handles tasks**

- [ ] Read the entire list of open tasks.
- [ ] Asked for clarification if any requirement was ambiguous.
- [ ] Fixed code/tests/docs on the right source branch.
- [ ] Pushed commits and replied with evidence.
- [ ] Did not mark complete prematurely before verification or agreement.

**When the reviewer confirms**

- [ ] Checked latest diff/commit and task criteria.
- [ ] Tests have appropriate assertions and ran on the required revision.
- [ ] Relevant security and operational conditions were reviewed.
- [ ] Recorded rationale when resolving as "no fix needed".
- [ ] Tasks are either resolved or kept open with clear next steps.
- [ ] Still verified approvals, CI, merge permissions, and merge checks afterward.

## 15. Key Takeaways

A **review task** turns actionable feedback into a tracked work item inside a PR. A useful task must state the **issue, location, action needed, and completion evidence**. The author fixes the code and provides commits/tests; the reviewer verifies the fix before confirming the task is resolved. **Resolving a task is not approval, does not run tests, and does not grant merge permission by itself.** Combining tasks with branch restrictions, reviewer approvals, Bitbucket Pipelines, and merge checks according to environment capabilities helps teams catch more bugs while maintaining a transparent, safe, and traceable collaboration workflow.
