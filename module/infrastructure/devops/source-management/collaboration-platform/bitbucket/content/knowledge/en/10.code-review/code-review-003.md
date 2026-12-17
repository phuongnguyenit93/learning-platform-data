# Asking Questions, Responding, and Resolving Discussion Threads in Bitbucket Cloud Code Reviews

In **code review**, quality comes not only from spotting bugs, but also from how the reviewer and pull request (PR) author communicate to reach a verifiable decision. A question placed on the right line helps the author know what needs to be done; a reply accompanied by a commit or test result helps the reviewer confirm the issue was addressed; a properly closed **comment thread** keeps the team's decision history clear.

This lesson belongs to the **Code Review** chapter of the **COLLABORATION_BITBUCKET** module. In a Bitbucket collaboration workflow, members work with workspaces, Git repositories, branches, and PRs; comments/reviews tie into **merge checks**, **Bitbucket Pipelines** results, and releasing changes. The exercise focuses on **asking questions, replying, tracking, and resolving discussions** in **Bitbucket Cloud**, without diving deeply into runner or webhook configuration.

> **Scope:** Button names and action locations follow the Bitbucket Cloud interface. The UI may vary over time and by user permissions. Code examples, accounts, and repositories are all hypothetical; no access to others' real resources is required to practice.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **PR-level comments**, **file-level comments**, **inline line comments**, and **actionable tasks**.
2. Ask questions that specify location, observation, impact, and what needs confirmation, rather than giving vague feedback.
3. Reply with supporting evidence from code, commits, tests, or design decisions; know when to change code and when to discuss.
4. Use **Reply → Resolve / Reopen** to manage a discussion thread's lifecycle.
5. Distinguish **resolved thread**, **completed task**, **approval/review status**, and **merge checks**.
6. Locate unresolved or outdated comments after a PR is updated.
7. Complete a traceable review cycle that minimizes misunderstandings during team collaboration.

## 2. Core Concepts

### Comments, Threads, and Tasks

| Concept | Role | Practical example |
| --- | --- | --- |
| **PR-level comment** | Discuss scope, business requirements, or decisions applying to the entire PR. | "Does this PR change the API contract for the mobile app?" |
| **File-level comment** | Discuss the structure, purpose, or quality of a file without pointing to a specific line. | "Can we separate mapping and validation inside this file?" |
| **Inline comment** | Attached directly to one or more lines in the **diff**; suited for questions and bugs with a specific location. | "If `quantity` is negative, what value will this function return here?" |
| **Reply** | Respond within the same thread to preserve the context of an issue. | "Added input validation in commit `abc1234`." |
| **Comment thread** | The initial comment and related replies; can be unresolved or marked resolved. | Question on empty values → reply → code fix → reviewer verification. |
| **Task** | Concrete action item created from a comment or the PR task list, with its own completion status. | "Add tests for orders with no items." |
| **Review status / Approval** | Reviewer's assessment of the PR; recorded separately from comment/task state. | Approve or request changes via the options provided by the UI. |

**Key point:** Comments are a medium for discussion; tasks are trackable work items. **Resolving a comment thread does not automatically complete tasks, does not approve the PR, and does not guarantee merge checks pass.**

In Bitbucket Cloud, users with **Read** permission or higher on a repository can add PR comments; editing code, pushing, or merging still requires appropriate permissions. Who can perform administrative and merge actions also depends on repository and workspace policies.

### Discussion Lifecycle Diagram

```mermaid
flowchart TD
    A["Reviewer reads diff and spots item to confirm"] --> B["Ask question / leave contextual comment"]
    B --> C{"Mandatory action needed?"}
    C -->|"Yes"| D["Create concrete task"]
    C -->|"Unclear or discussion only"| E["Continue in comment thread"]
    D --> E
    E --> F["Author replies, explains, or pushes commit"]
    F --> G["Reviewer checks new code, tests, and reply"]
    G --> H{"Sufficiently addressed?"}
    H -->|"No"| E
    H -->|"Yes"| I["Resolve thread; complete related task if any"]
    I --> J["Check review status and merge checks"]
    J --> K["Consider Approve / Merge per team policy"]
```

This loop may repeat for multiple rounds. The PR author and reviewer may reasonably disagree on a solution; what matters is recording the **decision, rationale, and evidence**, rather than closing threads merely to lower comment counts.

## 3. Where Should You Place a Comment in Bitbucket?

### 3.1. PR-Wide Comments

Open repository → **Pull requests** → select the PR → **Overview** tab, go to **Activity**, and type into the comment box (e.g. "What do you want to say?"). Use this when the topic spans multiple files or affects overall requirements.

Example:

> The new API changes the returned data type. Which contract version is mobile currently using? Please add response examples and note how backward compatibility is preserved before merging.

### 3.2. File-Level Comments

In the **Files changed** tab, open the relevant file and use **Add comment** near the file header (if shown by the UI). Suitable for feedback about code organization, overall file complexity, or module naming.

Example:

> This file mixes data access logic and HTTP response formatting. Can you explain why the two responsibilities stay together, or consider splitting them for easier testing?

### 3.3. Inline Comments on a Diff Line or Range

In **Files changed**, navigate to the target line and click the **+** icon beside it; select a multi-line range when the UI supports it. Add a question tied to the specific code snippet.

Example:

> On this multiplication, is `quantity >= 1` checked before calling the function? If data comes from an unvalidated request, the total could become negative.

**Pick the smallest comment attachment level that still provides enough context.** If feedback applies to an overall business decision, put it at PR-level rather than attaching it randomly to one line. If only a single expression looks suspicious, an inline comment takes the author straight to the spot without guessing.

### 3.4. Reviewing Multiple Locations and Sending Feedback Together

Bitbucket Cloud provides the **Start review → Add comments/create tasks across locations → Finish Review** flow. Use this when reviewing multiple files to consolidate feedback and publish one review pass; you can review pending comments before submitting. When finishing a review, the UI may ask you to choose a review status.

If you only have one quick question, you can post a comment directly. For larger PRs, inspect the entire diff and batch related remarks so the author is not distracted by scattered notifications.

## 4. Writing Clear, Actionable Code Review Questions

A useful comment usually has four parts:

1. **Context:** which line/file/behavior are you referring to?
2. **Observation:** what did you see in the code or test results?
3. **Impact:** how could this break business logic, cause bugs, degrade performance, or hurt maintainability?
4. **Question / suggestion:** what do you want the author to explain, test, or fix?

An easy-to-apply phrasing pattern:

> In `OrderService.calculateTotal()`, `quantity` is multiplied directly by `unitPrice`. If a request sends `quantity = -1`, the total could be subtracted. Which layer validates this input? If none yet, please add validation and a test for this case.

### Comparing Vague Feedback and Contextual Feedback

| Poor | Better | Why |
| --- | --- | --- |
| "Wrong code." | "This condition returns `true` when the list is empty; do business requirements allow this? Please add a test for empty input." | Pinpoints the condition and scenario to verify. |
| "Rename variable." | "`data` here holds filtered invoices. Can we name it `eligibleInvoices` so readers distinguish it from the input list?" | Explains readability benefit with a concrete proposal. |
| "This is slow." | "This function calls the DB inside a loop per item. With 500 items that triggers up to 500 queries; can we batch the query?" | Connects performance to load and suggests improvement; measure again when applied. |
| "I don't like this." | "This approach relies on system time. Which timezone is required by spec? Can we pass the timezone explicitly as a parameter?" | Turns personal preference into a technical discussion. |
| "Add tests." | "Please add a test for `quantity < 0` to verify the API returns an input validation error instead of a negative total." | Gives the task concrete completion criteria. |

### Distinguishing Questions, Suggestions, and Mandatory Requests

| Feedback type | Signal | Phrasing |
| --- | --- | --- |
| **Ask to understand** | Not sure it is a bug; missing context. | "Could you explain why this approach was chosen?" |
| **Improvement suggestion** | Multiple valid approaches, minor impact. | "Consider ... for readability; optional if there is another reason." |
| **Required fix before merge** | Functional bug, security flaw, data loss, or unmet acceptance criteria. | "Authorization check must be added to this endpoint before merging; unauthenticated users can currently read data." |
| **Verifiable work item** | Needs tracking and verification of outcome. | Create a **task** with a clear action and completion criteria. |

Teams may use internal prefixes like `question:`, `suggestion:`, `blocking:` to categorize text; these are **team communication conventions**, not built-in Bitbucket statuses or merge checks. When feedback is a mandatory requirement, track it via tasks and review status according to your real workflow.

## 5. End-to-End Example: Discussing a Negative-Value Bug

Suppose An's PR `#42` modifies total price calculation logic in repository `acme-dev/orders-api`. Here is the existing code:

```ts
type OrderLine = {
  unitPrice: number;
  quantity: number;
};

export function calculateTotal(lines: OrderLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPrice * line.quantity,
    0
  );
}
```

Reviewer Binh notices `quantity` can arrive from an HTTP request and sees no input validation in the diff. A productive exchange unfolds as follows.

**Binh — inline comment on the multiplication:**

> I see `quantity` is used directly. If the API receives `quantity = -2`, the function will subtract money from the total. Is validation in the controller or another layer? If not present yet, please add a check before summing and a test for negative quantities.

**An — Reply:**

> Thanks Binh. Previously the controller checked it, but the new import flow calls the service directly so it wasn't protected. I'll move validation to the business boundary so both flows share it, and add tests.

An updates the code and pushes a commit to the source branch. Illustrative code after the change:

```ts
export function calculateTotal(lines: OrderLine[]): number {
  for (const line of lines) {
    if (!Number.isInteger(line.quantity) || line.quantity <= 0) {
      throw new Error("Invalid quantity");
    }
    if (!Number.isFinite(line.unitPrice) || line.unitPrice < 0) {
      throw new Error("Invalid unit price");
    }
  }

  return lines.reduce(
    (sum, line) => sum + line.unitPrice * line.quantity,
    0
  );
}
```

This illustrative snippet focuses solely on validation; a real billing system also needs currency unit policies, rounding, size/value limits, and error handling per the API contract. Do not copy this example as a complete billing library.

**An — Reply after pushing:**

> I added validation in commit `a1b2c3d` and tests for `quantity = -2`, `quantity = 0`, and `unitPrice = -1`. The PR pipeline is passing. Please re-check how errors are thrown in the service.

**Binh — Reply after verifying:**

> I inspected the new diff and added tests. Negative quantities are now blocked before calculation. I'll resolve this thread. Error-to-HTTP-status mapping already has controller tests, so nothing further needed in this PR.

Here, Binh's **Resolve** is justified because there is evidence in the new code and tests, along with a clear decision. If An had only replied "Fixed" without showing where, Binh should ask for the commit/diff path or verify before resolving.

### What If Both Sides Disagree?

Suppose An believes a validator already protects paths into the service, while Binh suspects an import job calls it directly. The reviewer can ask:

> Does the import call path go through that validator? I found `ImportJob.handle()` calling the service directly. Could you point out where validation happens, or let me add a test proving this assumption?

The author might respond:

> You're right, import bypasses the controller. I'll share one validation function in the service. If we need to keep controller validation for HTTP error formatting, I'll separate the two responsibilities.

Feedback stays focused on facts and solutions. If the team still disagrees on design, invite the module or architecture owner into the thread to record a clear decision.

## 6. Reply, Resolve, and Reopen in Bitbucket Cloud

### 6.1. Reply to Keep an Issue in One Thread

On the relevant comment, click **Reply**, record your explanation or fix outcome. Avoid opening a new PR-level comment for every update on the same issue; that breaks the connection to the original code line.

A good author reply might be:

> Fixed in `a1b2c3d`: added input check in service and `rejectsNegativeQuantity` test. Please review the new diff and confirm if any cases remain missing.

A good reviewer reply:

> Checked the new commit; tests cover negative numbers but not `0`. Per requirements, quantity must be greater than 0. Please add this case and I will re-verify.

### 6.2. Resolve Only When Discussion Has an Outcome

Select **Resolve** on a thread when:

- The question has been sufficiently explained and everyone agrees no edit is needed;
- The bug has been fixed, with diff/commit or test evidence verified by the reviewer;
- A design decision has been recorded with no remaining actions inside the PR's scope.

Bitbucket may **collapse resolved threads** on the diff. That does not delete discussion history. A metric of "zero unresolved comments" cannot replace reading code, checking tests, approvals, and tasks.

### 6.3. Reopen When an Issue Reappears

Select **Reopen** if a new edit reintroduces the issue or a previous answer no longer holds. When reopening, state **why**:

> Reopening because the latest commit moved validation to the controller, leaving the import path calling the service directly. Need to re-check the import flow before resolving.

This preserves the decision trail in a single thread. For comments that became **outdated** due to diff changes, Bitbucket can show them in the older comments list; check there before concluding a comment was lost.

### 6.4. Other Actions

| Action | Purpose | Notes |
| --- | --- | --- |
| **Reply** | Respond in the same thread. | Maintains context across fix rounds. |
| **Resolve** | Mark discussion addressed. | Does not complete tasks or approve the PR. |
| **Reopen** | Reopen a previously resolved thread. | State what changed or remains missing. |
| **Edit** | Modify a comment you wrote. | Avoid changing material points others already replied to without stating so clearly. |
| **Delete** | Remove a comment if permitted and truly needed. | Deleting removes discussion history; prefer replying to issue corrections. |
| **Like** | Acknowledge feedback. | Does not replace approving the change. |
| **@mention** | Notify someone who needs to provide context or make a decision. | Mention only relevant people to avoid notification noise. |

## 7. Creating Tasks When Action Items Must Be Completed

Not every question needs a task. **Tasks** fit concrete, verifiable work such as adding tests, fixing validation bugs, or updating API documentation. In Bitbucket Cloud, you can choose **Create task** from a comment (sometimes by highlighting text) or from the PR's **Tasks** panel. Tasks are listed in the Tasks panel and can link back to the originating comment.

A good task includes **action verb, location, and completion criteria**:

| Vague task | Clear task |
| --- | --- |
| "Fix validation" | "In `OrderService.calculateTotal`, reject `quantity <= 0` and add tests for `0`, `-1`." |
| "Update docs" | "Update the `POST /orders` example in README and API docs to describe errors on invalid quantities." |
| "Check pipeline" | "Verify the PR unit test step passes on the latest HEAD commit; link the build log if it fails." |

### How Does a Resolved Thread Differ from a Completed Task?

| State | Meaning | What must NOT be inferred |
| --- | --- | --- |
| **Thread unresolved** | Discussion not yet marked complete. | Does not necessarily mean a mandatory bug; may be an open question. |
| **Thread resolved** | Someone marked the discussion addressed. | Does not prove code is right, tasks are done, or the PR is approved. |
| **Task open** | A tracked work item is still incomplete. | Not necessarily merge-blocking unless a required check is configured. |
| **Task resolved** | A work item has been marked complete. | Must be cross-checked against actual diff/tests, especially after new commits. |
| **Approve / review status** | Reviewer expresses assessment of the PR. | Does not replace tasks, Pipelines, or other quality checks. |

Bitbucket Cloud **merge checks** can check for **no unresolved tasks**, approval count, "changes requested" status, and builds. Whether a check is **advisory** or **actually blocks merge** depends on the plan and configuration (e.g. Premium merge check enforcement). Never state "any unresolved comment always blocks Bitbucket from merging": that depends on the policies and check types in place.

If discussion uncovers work outside the PR's scope, create an issue/Jira work item if your team uses an issue tracker and link it in the thread. Mark the thread resolved only when both sides agree on deferring scope and no blocker remains on the current PR; never use this to skip serious bugs.

## 8. Comments Becoming Outdated When a PR Updates

During review, the author may push new commits, rebase, or edit commented lines. When the old lines disappear from the current diff, comments can become **outdated** and no longer appear inline beside the new lines.

To locate those discussions:

1. Open the PR → **Files changed**.
2. Locate the **Comments** selector above the diff.
3. Inspect **Unresolved**, **Resolved**, and comments labeled **Outdated**.
4. Select a comment to jump to its anchor, or view it under **Overview → Activity**.
5. If the code line changed, compare against the new version and reply or reopen as appropriate.

Bitbucket Cloud may let you filter files by **changes since last review** or select commits from the **Commits** tab to focus on new edits. A file's **Viewed** state can be reset if a new commit modifies that file, alerting the reviewer to inspect it again.

**Do not equate outdated with resolved.** Outdated merely describes that the code location/version changed. A bug might still exist elsewhere or return after a rebase. Reviewers must re-inspect the new code and record a conclusion.

## 9. Review Communication: Clear, Respectful, and Evidence-Based

### For Reviewers

- Start by understanding the PR's requirement and scope: source/destination, business description, tests, and related changes.
- Ask questions before asserting something uncertain; avoid judging personal ability or motives.
- Distinguish what is **blocking** under quality standards from what is an **optional suggestion**.
- When proposing a solution, explain trade-offs such as performance, readability, testability, or security risk.
- Once the author updates the code, inspect the **new diff and test results**, then reply before resolving.

### For PR Authors

- Confirm you understand the question; if unclear, ask which scenario needs verification.
- Point to the commit, code snippet, test, or relevant documentation rather than just saying "fixed".
- When you disagree, explain the constraints or share evidence; invite an owner to decide if needed.
- If an issue remains open, state the plan/next step and update the thread when pushing commits.
- Before requesting re-review, check open tasks, unresolved comments, and Pipeline status.

### When to Take Discussion Outside the Thread

If two people debate architecture or business rules for too long, hold a brief sync with the relevant owner. Then **record the decision in the PR**:

> The team agreed to keep validation in the service to protect both HTTP and import flows. Updated code accordingly in commit `b3c4d5e` and added tests for both flows; please confirm before resolving.

Recording the outcome helps future readers understand *why* the code was designed that way, even when the detailed discussion happened in a meeting or chat.

## 10. Workflow for Completing a Review Round

| Step | Reviewer | PR Author |
| --- | --- | --- |
| **1. Read scope** | Check title, description, diff, commits, and test goals. | Provide clear PR context, self-review diff, and link issues. |
| **2. Ask questions** | Pick appropriate comment level, state risk and what needs clarity. | Read, confirm context, and ask back if a question is unclear. |
| **3. Track required fixes** | Create tasks for mandatory items, stating completion criteria. | Fix code on source branch, push commits, and update tests. |
| **4. Respond** | Follow replies, suggest extra test cases if needed. | Reply in the same thread, link commit/diff/Pipeline, and explain choices. |
| **5. Verify** | Review new edits, confirm logic and task status. | Run relevant tests and verify impact on other areas. |
| **6. Close discussion loop** | Resolve or Reopen threads; verify tasks and review status. | Clarify open points; do not treat replies as approval. |
| **7. Prepare to merge** | Approve when criteria pass; review merge checks. | Merge only with permission, approvals, tasks/builds/branch checks satisfied per workflow. |

### Reviewer Pre-Approval Checklist

- [ ] I understand the PR's goal and scope and read affected code sections.
- [ ] High-impact questions have been explained or fixed and re-verified.
- [ ] Tasks required before merge are resolved with verifiable results.
- [ ] I checked **unresolved/outdated** comments after code updates.
- [ ] I inspected tests/Pipelines relevant to the latest changes.
- [ ] For remaining optional suggestions, I clearly marked them as suggestions, not implied blockers.
- [ ] My review status reflects the current assessment; I am not relying solely on resolved thread counts.

### Author Pre-Re-Review Checklist

- [ ] Every blocking request has a concrete reply or corresponding fix commit.
- [ ] Unclear questions have been clarified inside the same thread.
- [ ] I checked the task list and linked external issues if applicable.
- [ ] I pushed all commits meant for review to the right source branch.
- [ ] PR description/tests are updated if scope changed.
- [ ] No secrets, customer data, or sensitive logs appear in comments, diffs, or screenshots.
- [ ] Reviewers are informed about what changed, rather than asked to guess which commits differ.

## 11. Common Mistakes and How to Fix Them

| Problem | Consequence | Fix |
| --- | --- | --- |
| "Fix it", "Wrong" without specifying concrete cases. | Author does not know what to change; extra back-and-forth rounds. | State location, input, expected result, and impact. |
| Replying to a thread with a new unlinked PR-level comment. | Breaks discussion continuity with the specific code line. | Use **Reply** in the original thread and reference the commit. |
| Resolving immediately after "Fixed" without inspecting the new diff. | Bug may remain or tests may be insufficient. | Verify via diff/tests before resolving. |
| Treating a resolved thread as a completed task. | Task stays open and merge checks may fail. | Open **Tasks** to confirm its separate state. |
| Treating a completed task as automatic PR approval. | Missing review status and/or required approval count. | Reviewers verify and choose the appropriate review status. |
| Comment disappears from diff after rebase; assumed resolved. | Existing bug slips into new code. | Find **outdated comments**, check current diff, then decide. |
| @mentioning too many people. | Notification noise and unclear ownership. | Mention only those with context or decision authority. |
| Long debates over naming preferences without team criteria. | Wastes time and hurts consistency. | Agree on team conventions and automate with linters where sensible. |
| Pasting tokens, API keys, or customer info in comments as examples. | Secrets can leak through PR history and notifications. | Use dummy data, redact sensitive info; if exposed, revoke secret and follow incident protocol. |
| Reviewer approves before inspecting significant new updates. | Approval does not reflect the latest diff. | Check new commits, approval reset config, and active merge checks. |

## 12. Hands-on Exercise

**Context:** A team has a sample PR adding the `calculateTotal` function from Section 5. The PR already has an inline comment asking about negative `quantity`. Take turns playing reviewer and author, working only on a repository where you are granted practice permissions.

### Part A — Acting as Reviewer

1. Open PR → **Files changed** and find `calculateTotal`.
2. Write an **inline comment** containing context, risk, and a question about `quantity <= 0`.
3. Write a **PR-level comment** asking about compatibility requirements with the import flow.
4. If the team requires fixing before merge, create a **task** stating "Add validation and tests for `quantity <= 0`".
5. When reviewing multiple files, use **Start review → Finish Review** to submit feedback in one batch as supported by the UI.

### Part B — Acting as Author

1. Reply directly in the inline thread: note the current validation location and fix plan.
2. Add validation and tests on a practice branch, then push the commit to the source branch.
3. Reply in the thread with the commit hash, test names, and test results (if available).
4. Check the **Tasks** panel and let the reviewer know the task is ready for verification; do not treat pushing as automatic approval.

### Part C — Closing the Discussion Loop

1. The reviewer inspects the new diff and confirms negative quantities are blocked.
2. If tests for `0` are missing, **Reply** asking to add them and keep the thread open.
3. Once evidence is sufficient, **Resolve** the thread and complete the matching task per team permissions/workflow.
4. Review **Unresolved / Resolved / Outdated comments**, approvals, and merge checks before considering Approve/Merge.

**If no practice repository is available:** Draft three sample messages (reviewer comment, author reply, reviewer confirmation) and state when to create a task, resolve, or reopen. No real merge action is needed.

### Self-Check Questions

1. When commenting on a faulty condition on one line of code, should you comment at PR-level, file-level, or inline? Why?
2. Does resolving a thread automatically mark a task completed or the PR approved?
3. Where can a comment attached to an edited or deleted line be found?
4. When should you create a task instead of leaving only an open question?
5. How should the author reply so the reviewer knows the bug was fixed and verified?
6. Why is "no unresolved comments left" insufficient to conclude a PR may be merged?
7. If two people disagree on how to structure validation, what should you do so the decision is preserved?

**Suggested answers:** (1) Inline because it provides exact location and context; (2) no, they are three separate states; (3) Comments dropdown, outdated group, or Activity; (4) when a specific action item must be completed; (5) Reply with commit/diff/tests and explanation; (6) approvals, tasks, builds, branch restrictions, and merge checks still apply; (7) discuss with facts, involve an owner if needed, and record the decision in the PR.

## 13. Official References

- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): comment placement, Reply/Resolve/Reopen, outdated comments, tasks, code suggestions, and review steps.
- [Atlassian — Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/): reviewer workflow for reading diffs, giving feedback, and Approving.
- [Atlassian — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/): preparing PRs and distinguishing comments from actionable tasks.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): configuring approvals, tasks, builds, and merge conditions.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): branch restrictions, default reviewers, and review/merge settings.

## Summary

An effective code review loop consists of **asking contextual questions → replying in the same thread → fixing or explaining with evidence → verifying → resolving/reopening at the right time**. Bitbucket Cloud lets teams track discussions at PR, file, and line levels while using **tasks** for mandatory action items. When concluding a review, check **comment threads, tasks, approvals, and merge checks** independently; that way the team preserves its decision history while reducing the risk of merging under-tested changes into release branches.
