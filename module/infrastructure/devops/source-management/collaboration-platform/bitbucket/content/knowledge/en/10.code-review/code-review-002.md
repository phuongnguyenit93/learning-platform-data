# Distinguishing General Comments and Line Comments

When reviewing a pull request (PR) in Bitbucket, code reviewers often have two very different kinds of feedback. They might want to ask **"Does this change affect API clients?"** — an issue that applies to the entire PR. Or they might want to point to a specific `if` condition and ask **"Is a value of 0 missed on this line?"** — an issue tied to a specific piece of code. Placing feedback in the right location helps the author understand quickly, lets reviewers track how it is addressed, and preserves the rationale behind technical decisions for the team.

This lesson belongs to the **Code Review** chapter of the **COLLABORATION_BITBUCKET** module. In a collaboration workflow spanning workspaces, Git repositories, permissions, branches, pull requests, code reviews, and merge checks, Bitbucket provides multi-level discussion tools. The content below focuses on **Bitbucket Cloud**; Bitbucket Data Center offers similar capabilities, though exact button labels and placement depend on version and configuration.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **PR-wide comments**, **file-level comments**, and **line or multi-line inline comments**.
2. Choose the comment placement based on the issue's scope and the feedback's purpose.
3. Create, reply to, resolve, reopen, and find comments in the Bitbucket Cloud PR interface.
4. Understand why line comments can become **outdated** when the source branch changes.
5. Distinguish **comment**, **comment thread**, **task**, **approval**, **changes requested**, and **merge check**.
6. Write code review feedback that is specific, respectful, verifiable, and preserves context.
7. Apply both comment styles in a PR scenario involving an author, reviewer, and tests.

## 2. Comment Levels on a Pull Request

Bitbucket Cloud supports **three comment levels** on a PR, not just two:

| Level | UI location | Suitable when | Attached context |
| --- | --- | --- | --- |
| **General PR comment** (*pull request-level/general comment*) | **Overview → Activity** of the PR. | Asking about design, scope, test plan, API contract, operations, or decisions affecting multiple files. | The entire proposed change, not anchored to a file line. |
| **File-level comment** | File header under **Files changed → Add comment**. | Commenting on an entire file without a single representative line, such as test suite structure or module responsibility. | A single file in the diff. |
| **Line/range comment** (*inline/code-level comment*) | Click the **+** icon next to a line in the diff; drag to select multiple lines if needed. | Pointing out a bug or suggesting a concrete fix at a condition, processing block, or test. | One or more lines at a specific version of the diff. |

What they have in common: all three are **PR comments** where users can reply and converse. What differs: **comment anchor scope** and how easily the code context can be found later. When reviewers refer to a "general comment" in this lesson, it means a **PR-wide comment**, not "any comment".

```mermaid
flowchart TD
    PR["PR #42<br/>PAY-184: Validate cart quantity"]
    GEN["General comment<br/>API client impact?"]
    FILE["File-level comment<br/>Test suite missing boundary test group?"]
    LINE["Line comment<br/>quantity = 0 missed?"]
    DIFF["Files changed<br/>test/checkout.spec.ts"]
    CODE["Checked line in diff<br/>if quantity < 0"]
    PR --> GEN
    PR --> DIFF
    DIFF --> FILE
    DIFF --> CODE
    CODE --> LINE
```

The diagram illustrates **where comments are placed**, not inherited permissions or statuses. A PR-level comment can mention a specific snippet, but it is less precise than an inline comment unless accompanied by file paths and line numbers.

### 2.1. Examples of Choosing the Comment Level

| What you want to say | Level to use | Reason |
| --- | --- | --- |
| "Does this change require updating API documentation?" | **General PR** | Requires assessing impact across multiple files and systems. |
| "This entire test file should follow a consistent case naming convention." | **File-level** | Applies to the file, not one specific line. |
| "`quantity < 0` misses the `quantity = 0` case; suggest fixing and adding a test." | **Line** | Tied directly to the faulty condition. |
| "Have end-to-end tests been run on staging?" | **General PR** | Asks about test evidence for the entire change. |
| "Is the `total` variable in VND or cents?" | **Line** | Context is a specific calculation or variable name. |
| "This file mixes validation logic and database access; should we split the module?" | **File-level**, or general if it affects multi-file architecture | Comments on module responsibility, not a single expression. |
| "After fixing the logic bug, please note the migration and rollback plan." | **General PR** | Relates to deployment workflow, with no single line of code. |

**Selection rule:** Comment at the **smallest scope that still carries enough context for the reader**. If an issue spans multiple files, use a general or file-level comment with links to the relevant snippets. If the issue truly sits on one line, prefer an inline comment.

## 3. Preparing to View a PR on Bitbucket Cloud

Suppose the Payments team has a private repository `acme-eng/checkout-api`. An opens hypothetical PR **#42**, targeting `main` from `feature/PAY-184-cart-validation`. Binh is the reviewer and has appropriate **Read** permission on the repository.

1. Sign in to **Bitbucket Cloud** and open the repository.
2. Select **Pull requests** and open the PR to review; verify **title, source branch, and destination branch** so you do not review the wrong proposal.
3. Open the **Overview** tab to read the description and the **Activity** stream: PR-level comments, replies, tasks, and related events.
4. Open the **Files changed** tab to view the file tree on the left and diffs of modified files.
5. When checking history, open **Commits** and inspect the latest commit; never assume all older comments still apply to a new commit.
6. If the PR has many files, use **Filter files** to filter filenames or **Search changes** to find strings in changed lines where the UI supports it.

Bitbucket Cloud allows users with **Read permission or higher** to comment on a PR. **Commenting permission does not mean you can push code, alter repository settings, or merge into a protected branch.** Those actions are governed by repository/project permissions and branch restrictions.

## 4. General Comments: PR-Wide Discussion

### 4.1. How to Add a General Comment

1. Open the PR and go to **Overview**.
2. In **Activity**, select the **"What do you want to say?"** input box or equivalent comment box.
3. Write your feedback. Use the editor to format, `@mention` relevant people when needed, and ensure no sensitive secrets are attached.
4. Submit immediately using the add comment action, or include it in a **Start review / Finish Review** batch if you want to group feedback.
5. Verify the comment appears in Activity on the right PR; the author can click **Reply** to continue the conversation.

UI labels or placement may change across versions. Look for the **PR Activity** area and avoid confusing the general comment box with an editor attached to a diff line.

### 4.2. When Are General Comments Especially Useful?

- **Verifying goals:** "According to PAY-184, the API must reject both negative numbers and 0, right?"
- **Scope:** "This PR changes both tax rules and cart validation logic; can we split the tax part out?"
- **Dependencies:** "The mobile client does not handle the new error code yet; how do we coordinate the release?"
- **Evidence:** "Which test suite ran on the latest commit? Was backward compatibility tested?"
- **Decisions:** "The team agreed to keep the old schema in this release and create a separate issue for the schema change later."

A general comment can link to files, other PRs, or Jira issues. When pointing out a specific bug on a line, **switch to an inline comment** so the assignee does not have to hunt for it.

### 4.3. Example of a Good General Comment

> The PR handles invalid quantity conditions. Please clarify the API error codes returned, the impact on existing clients, and the test results on the latest commit before merging.

This comment addresses **acceptance criteria for the entire change**. It is not tied to a single `if` statement, so placing it in Overview makes sense.

## 5. Line Comments: Direct Feedback on the Diff

### 5.1. How to Create an Inline Comment

1. Open the PR → **Files changed**.
2. From the file tree, select the file with the issue, e.g. `src/checkout/validate-cart.ts`.
3. Select the diff version to review; examine added/removed lines and surrounding context.
4. Click the **+** icon next to the line you want to comment on. To select multiple lines, click **+** on the first line and drag across the range as supported by the UI.
5. Enter feedback describing the **specific issue**, **failure scenario**, and **verifiable suggestion**.
6. Choose **Add comment** to post immediately, or **Start review** to batch it with other feedback via **Finish Review**.
7. Verify the comment appears under the right line/range without mixing up old and new code sides.

Depending on whether you view the diff in **unified** or **side-by-side** mode, comment placement differs. In side-by-side mode, one column shows content before the change and the other shows the new content. Make it clear whether you are referring to the **removed** or **added** part.

### 5.2. Example: Missing the Zero Case

Illustrative code proposed by the author:

```typescript
export function validateQuantity(quantity: number): void {
  if (quantity < 0) {
    throw new Error("Quantity must be positive");
  }
}
```

Business requirement: quantity must be **greater than 0**. The reviewer should comment directly on `if (quantity < 0)`:

> This condition does not reject quantity = 0, whereas PAY-184 requires quantity > 0. Suggest updating the condition to include 0 and adding tests for -1, 0, and 1.

Illustrative fix:

```typescript
export function validateQuantity(quantity: number): void {
  if (quantity <= 0) {
    throw new Error("Quantity must be positive");
  }
}
```

This is an **illustrative example**. In a real project, you also need to decide how to handle `NaN`, decimals, input data types, and API error codes according to the business contract. An inline comment pinpoints the exact condition to fix, while discussion about the entire API contract can stay in a general comment.

### 5.3. When You Need to Comment Across Multiple Lines

Suppose a pricing block has three steps: reading unit price, computing subtotal, and rounding. When the issue spans all three lines—such as inconsistent currency unit conversion—select the **line range** and describe the relationship between the steps instead of leaving three duplicate comments.

Only use a multi-line comment when those lines together form **a single issue**. If one line has a security bug and another has a performance issue, split them into two threads so the author can address and resolve them independently.

### 5.4. When the Line Does Not Appear in the Diff

By default, **Files changed** prioritizes modified sections. If the logic you need to comment on sits outside the displayed lines:

1. Open the file's options menu in the diff.
2. Select **View entire file** when offered by the UI to view the full file and add comments within the PR context.
3. Or select **Open in source** to read the full file and return to the PR to choose an appropriate location for commenting.
4. If the feedback applies to the entire file with no representative line, choose **Add comment** on the file header.

Do not anchor a comment to an unrelated line just to "get a comment in"; doing so misleads future readers about where the issue actually lies.

## 6. File-Level Comments: The Middle Ground

A **file-level comment** sits between a PR-wide comment and an inline comment. It lets you leave feedback tied to **one file** without forcing it onto a specific line:

1. Open **Files changed** and locate the file to comment on.
2. In the file header, choose **More options (…) → Add comment** or the **Add comment** button depending on the current UI.
3. Write feedback about the design, contents, or scope of the **entire file**.
4. Post immediately or include it in a review batch; verify the thread belongs to the right file.

**Example:** "The file `test/checkout.spec.ts` groups validation tests and tax calculation tests into the same suite. Suggest splitting the test groups so failures clearly indicate which business area is affected."

Do not use a file-level comment for questions like "Who will deploy this feature?" because that is PR-wide; nor should you use it for the `quantity < 0` bug when a clear line exists.

## 7. Comment Quality Matters More Than Quantity

An effective review comment typically follows **context → observation → impact → suggestion → verification**. Not every minor issue needs a long paragraph, but it should be clear enough that others do not have to guess.

| Hard-to-act-on comment | More useful comment | Why |
| --- | --- | --- |
| "Wrong code." | "This condition only catches negative quantities; with quantity = 0, the API still passes it through. Can we cover the 0 case and add a test?" | Provides facts, location, and how to verify. |
| "Redo all of this." | "The PR description does not mention API response changes; please add before/after examples and client impact." | Places the request at the right PR scope. |
| "Rename this." | "Is `value` here an amount in cents or VND? Naming it `totalInCents` would clarify the unit." | Explains the ambiguity and offers a concrete name. |
| "This way is bad." | "This loop queries the database once per item; for large carts this risks an N+1 query. Can we batch or measure query count?" | Analyzes technical risk rather than making a personal judgment. |
| "Done?" | "I re-ran tests for -1, 0, and 1 on the new commit and they pass; we can resolve this thread." | Ties the decision to evidence. |

### 7.1. Classifying Priority with Team Conventions

Bitbucket does not automatically interpret labels like `[blocking]` or `[suggestion]` as permissions or merge checks. Teams can agree on **conventions inside comment text**:

- **[blocking]** — Issue that must be fixed or explicitly decided before merging, such as an authorization bypass.
- **[question]** — Clarification needed for the reviewer to understand, not inherently requesting a code change.
- **[suggestion]** — Beneficial improvement, not strictly blocking the PR.
- **[nit]** — Minor naming/formatting detail suited for linters or style conventions.
- **[praise]** — Recognizing a solid implementation to encourage knowledge sharing.

These tags are **communication conventions only**, not enforced status labels natively supported by Bitbucket. If an issue must be tracked to completion, **create a task or use review status** instead of expecting the text `[blocking]` to block merging on its own.

### 7.2. Critique Code, Not People

Focus on **code behavior and business requirements**, not personal competence. For instance, "The null value case is not handled yet" is far better than "You don't understand validation." When multiple valid solutions exist, ask about trade-offs and cite measurements or documentation rather than turning a personal preference into a standard.

If a discussion grows long or goes beyond the PR, the team can create a Jira work item or architecture decision record and link it in a **general comment** to keep the resolution clear.

## 8. Replying, Resolving, and Finding Comments Again

Posting a comment is not the end of a review. The critical part is the **discussion loop** between the author and the reviewer:

```mermaid
flowchart TD
    A["Reviewer posts comment"]
    B["Author replies and updates code if needed"]
    C["Push commit updating PR"]
    D{"Reviewer verifies it is addressed?"}
    E["Resolve thread"]
    F["Reply again / Reopen / Create task"]
    A --> B --> C --> D
    D -->|"Yes"| E
    D -->|"No"| F --> B
```

### 8.1. Actions on a Comment Thread

| Action | Meaning | When to use |
| --- | --- | --- |
| **Reply** | Add a response within the same thread. | Explain, cite a commit SHA, or ask for clarification. |
| **Resolve** | Mark the thread as addressed; typically collapsed from the default diff view. | The issue is fixed or the team reached a decision. |
| **Reopen** | Reopen a resolved thread. | More work is needed, the fix fell short, or a related new risk appeared. |
| **Edit** | Modify your own comment text. | Fix wording or add context; never silently alter key decisions. |
| **Delete** | Delete a comment and remove it from Activity. | Only when necessary and aligned with policy; do not treat PR data as immutable. |
| **Like** | Express agreement/lightweight acknowledgment. | Does not replace formal review approval. |
| **Create task** | Turn an action item into a trackable task. | Mandatory fix or verification required before merging. |

**Resolving a comment is not equivalent to fixing the code.** Someone can click Resolve before pushing a fix; it only changes discussion state. You must verify the diff, tests, or explanation to confirm the issue is actually resolved.

### 8.2. Finding Unresolved Comments

In **Files changed**, use the **Comments** selector to find and navigate to **Unresolved**, **Resolved**, or **Outdated** threads. Unresolved comments are usually listed first. For all activity, open **Overview → Activity** and filter by All comments, My comments, Tasks, or similar options.

This is an effective check when a PR spans many files. Never scroll through only the first diff and assume "no comments left".

### 8.3. When a Comment Becomes Outdated

An inline comment is anchored to **the version of code at the time of review**. If the author pushes a commit that modifies or deletes the anchored lines, Bitbucket may mark that comment as **outdated**. The comment is not necessarily deleted; reviewers can view it through the Comments list or the control showing older comments at the top of the diff.

Example:

1. On commit `C1`, the reviewer comments on `if (quantity < 0)`.
2. The author changes it to `if (quantity <= 0)` and pushes commit `C2`.
3. The thread anchored to the old code may transition to outdated.
4. The reviewer opens the outdated comment, checks the previous context, and inspects the code/tests at `C2`.
5. If resolved, reply or resolve; if an issue remains, create or continue a thread against the new diff.

**Outdated does not mean Resolved.** It only indicates that **the old code context** no longer matches the current revision. Whether the issue is solved still requires verification.

### 8.4. Mark as Viewed Is Not Approval

In Files changed, reviewers can select **Viewed** for checked files; those files may stay collapsed on subsequent visits. When a new commit modifies that file, Bitbucket can reset its Viewed status to remind you to re-check it. This is a **progress-tracking aid for reading diffs**, not a certification that "the code is correct" or an **Approve PR** action.

## 9. Comments, Tasks, and Review Status Are Three Separate Things

To avoid misunderstandings, distinguish these components:

| Component | Role | Automatically blocks merge? |
| --- | --- | --- |
| **General/inline/file comment** | Discuss, ask questions, suggest changes. | Not merely by existing. |
| **Unresolved comment thread** | A discussion not yet marked complete. | Not a merge check by default. |
| **Task** | Concrete action item with trackable status. | Only when an **unresolved tasks merge check** is configured and appropriately enforced. |
| **Approve** | Reviewer indicates agreement with the PR under the review mechanism. | Can satisfy approval count if the team enables that check. |
| **Changes requested** | Reviewer requests edits. | Depends on merge checks and plan/configuration. |
| **CI/build status** | Test/build results tied to a commit. | Depends on build check policies. |

Atlassian lets you create a task from a comment or in the PR's Tasks section; tasks appear in a dedicated list and can be marked complete. A comment containing "must fix this bug" **does not automatically create a task**. Reviewers should use **Create task** when an item must be tracked before merging.

In **Bitbucket Cloud**, merge checks such as **No unresolved pull request tasks**, minimum approvals, and successful builds can be configured to suggest or require conditions. On plans without enforcement, a failing check may only **show a warning**; preventing a merge with unresolved merge checks requires a Premium feature and enabling **Prevent a merge with unresolved merge checks**. Therefore, never treat comment counts as a substitute for policy.

## 10. Batching Multiple Comments in One Review

When a PR touches ten files, sending every comment immediately can generate noisy notifications and cause the author to start editing before the reviewer finishes reading. Bitbucket Cloud lets you **batch comments/tasks into a single review**:

1. Start inspecting the PR in **Files changed** or **Overview**.
2. Add a comment/task and select **Start review** to keep drafted feedback inside the review batch.
3. Continue through the remaining files; use **Add comment** to append items to the active review according to the current UI.
4. Open **View all pending comments and tasks** to review everything before submitting.
5. Select **Finish Review**, pick the appropriate review status, and submit all feedback at once.
6. After the author updates the branch, return to **Files changed** to inspect newly modified files/commits and respond further if needed.

Benefit: the recipient usually receives **one notification** instead of one per comment, and the reviewer can assess the whole picture before making a decision. When reviewing a **critical security issue**, notify the team through its secure incident channel instead of waiting to finish a review if delay creates risk.

**Note:** Do not confuse **Finish Review** with **Merge**. Finish Review only submits your feedback/review status; merging still depends on permissions and destination branch checks.

## 11. Code Suggestions: Extending Inline Comments

Bitbucket Cloud can support **Suggest code** directly from an inline comment. When a small, concrete edit is needed, reviewers can use this feature rather than describing the change only in words:

1. In **Files changed**, click **+** next to a line or select a line range.
2. In the comment editor, select **Suggest code** (or the `/suggestcode` quick command where supported).
3. Enter the proposed code; explain **why** if the edit is not obvious.
4. Post as a comment or include it in a review batch.
5. The author or a user with **Write** permission can choose **Apply suggestion** and create a commit through the UI.
6. Verify the resulting diff and tests after applying; a suggestion does not automatically guarantee business correctness.

Good fit: changing a small condition, renaming a variable, or replacing a straightforward expression. Poor fit: large refactors, schema changes with migrations, or multi-step architectural decisions—those belong in file/PR-level discussions and should be implemented in an IDE through proper workflows.

## 12. Hands-on Scenario: PR PAY-184

### 12.1. Context

The hypothetical repository `acme-eng/checkout-api` has PR **#42** from `feature/PAY-184-cart-validation` into `main`. Author **An** updates cart quantity validation. Reviewer **Binh** checks logic and tests. Maintainer **Chi** verifies merge conditions once review finishes.

Facts:

- Requirement `PAY-184`: quantity must be a positive integer; 0 and negative values are invalid.
- Code file `src/checkout/validate-cart.ts` has `if (quantity < 0)`.
- File `test/checkout.spec.ts` only tests `quantity = -1` and `quantity = 1`.
- The PR alters an API error response that clients must handle.

### 12.2. Three Comments at Three Levels

**General comment in Overview → Activity:**

> [question] Does this PR change error codes returned to the mobile client? Please provide before/after response examples and backward compatibility test results before merging.

**File-level comment on the `test/checkout.spec.ts` header:**

> [suggestion] Quantity tests are scattered across the suite. Can we group them under a "quantity validation" block so boundary cases are easier to see?

**Inline comment on `if (quantity < 0)`:**

> [blocking] This condition allows quantity = 0 through. Under PAY-184, 0 must be rejected. Please fix the condition and add tests for -1, 0, and 1.

The three comments **do not overlap**: PR-level discusses the API contract, file-level discusses test structure, and line-level pinpoints the logic bug.

### 12.3. How Author and Reviewer Coordinate

1. Binh uses **Start review** and batches all three comments before clicking **Finish Review**.
2. For the quantity = 0 bug, Binh can create a **task** to track the required fix prior to approval.
3. An replies to the general thread explaining the API contract and updates the PR description.
4. An fixes the condition, adds a test for 0, commits, and pushes to the same source branch.
5. An replies in the inline thread: "Fixed and added test in commit `C2`; please re-check." The label `C2` is just a placeholder; in a real PR use the **actual SHA**.
6. Binh opens the updated diff, checks CI status on the latest commit, and locates the old comment if it became **outdated**.
7. Binh verifies the bug is fixed and resolves the corresponding thread/task; for the test layout suggestion, they agree either to refactor now or log a follow-up item if non-blocking.
8. Chi checks merge permissions, branch restrictions, approvals, CI, and merge checks before deciding to merge.

Never click **Resolve All** just to make a PR "clean" without reading the fix. Conversely, do not leave a thread open indefinitely once a valid explanation and verification are provided.

### 12.4. Expected Outcome Matrix

| Situation | Feedback placement | Resolution evidence |
| --- | --- | --- |
| API returns a new error code affecting clients | General comment | PR description, integration tests, contract confirmation. |
| Unclear test file organization | File-level comment | Improved test layout or recorded rationale/decision. |
| Condition misses quantity = 0 | Line comment + task if needed | Fix commit, tests for all three cases, re-review. |
| PR receives new commit after review | Check Files changed, Comments, Commits | New SHA, appropriate build status, updated Viewed/approval states. |
| Merge decision | Review status and merge checks | Configured conditions met, merge permission verified. |

## 13. Common Issues and Misconceptions

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Wanted to comment on a line, but it appeared in Overview. | Entered text in the PR-wide Activity box. | Open **Files changed** and click **+** on the diff line. |
| Wanted to ask about the entire PR, but attached the comment to a random line. | Wrong discussion scope chosen. | Post the question in **Overview → Activity**; link files if needed. |
| No icon to add a comment on a file. | Viewing Source instead of the PR diff, or insufficient permissions. | Open PR → **Files changed**, check Read permission. |
| Previously created comment disappeared on the new diff. | The anchored line changed/was deleted; thread may be outdated or resolved. | Open the **Comments dropdown** and check **Outdated/Resolved**. |
| Unresolved comments count is 0, yet an open task remains. | Thread resolution and task completion are separate states. | Inspect **Tasks** and merge checks separately. |
| Reviewer clicked Approve despite ongoing discussion comments. | Comments do not automatically govern approval. | Align on which issues are blocking; create tasks and configure checks if needed. |
| Resolved comments, yet merge is still blocked. | Open tasks, Changes requested, failing builds, or other checks remain. | Check the PR checklist and merge checks. |
| Left helpful comments, but the author received too many emails. | Posted each comment immediately instead of batching a review. | Use **Start review → Finish Review** when appropriate. |
| Comment links to code, but the recipient cannot view it. | Private repository and recipient lacks permission. | Grant appropriate Read access; never copy code into public channels to bypass permissions. |
| After a push, a Viewed file reverted to unviewed. | A new commit modified that file. | Re-review the file and verify against the latest commit. |
| Comment contains a token or customer data. | Shared secrets inside PR text. | Follow security incident procedures; do not replicate the secret into further comments. |

### 13.1. How to Investigate When Feedback Seems Missing

1. Verify the repository, PR ID, source branch, and destination branch.
2. Check **Overview → Activity** if it was a general comment.
3. Open **Files changed → Comments** if it was a file-level or line comment.
4. Toggle visibility of **Resolved/Outdated** comments as needed.
5. Check whether the review was **Finish Review**ed; pending comments may not have been submitted yet.
6. Check repository permissions and notifications; PR visibility, watching/unwatching, and notifications are separate mechanisms.

## 14. Security and Traceability in Code Review

Comments capture technical discussions, **not secrets or an immutable audit log**:

- **Never paste API tokens, passwords, private keys, customer data, or production environment secrets** into PR comments. Reviewers may have broad Read access, and PR content may be routed to external notification systems.
- When commenting on an exploitable security vulnerability, follow your organization's private security reporting process; limit sharing exploit details in widely visible channels.
- Comments can be **edited or deleted** depending on permissions; do not treat Activity as immutable audit evidence. For formal audits, record commit SHAs, PR IDs, issues, CI runs, decision makers, and follow retention policies.
- Comments do not replace **branch restrictions, merge checks, approvals, or CI**. Especially with non-enforced merge checks, authorized users can still merge despite warnings.
- When using **@mention** or creating Jira work items from comments, include only relevant people and necessary details. Creating Jira work items from comments depends on Jira integration and issue-creation permissions.
- Webhooks or bots may process PR comment events, so protect tokens, verify event sources, and avoid forwarding sensitive comment text to untrusted systems.

## 15. Practical Pre-Completion Review Checklist

- [ ] I read the title, description, source/destination, and latest commit.
- [ ] Cross-file questions are placed in a **general comment**.
- [ ] Whole-file feedback is placed at the **file level**.
- [ ] Specific bugs or edit suggestions are anchored to the **exact line/range** in the diff.
- [ ] Each comment states rationale, impact, and verification method where needed.
- [ ] Blocking issues are converted into **tasks/review status** per team workflow rather than text labels alone.
- [ ] Comments are submitted; no forgotten pending review remains.
- [ ] I checked **Unresolved, Resolved, and Outdated** comments when a PR has multiple update rounds.
- [ ] I re-reviewed files modified after new commits; CI results match the current SHA.
- [ ] No secrets or sensitive data appear in comments or code suggestions.
- [ ] I do not confuse **Resolve thread** with **Approve PR** or **Merge PR**.

## 16. Self-Check Questions

**Q1.** A reviewer wants to ask whether the PR changes require the mobile client to update its API handling. Where should the comment be placed?  
**Answer:** **Overview → Activity**, as a general PR comment, because the impact can span multiple files.

**Q2.** A reviewer spots that `if (quantity < 0)` misses `quantity = 0`. Where should the comment go?  
**Answer:** An **inline comment** on that exact condition line in **Files changed**, describing the failure case and needed tests.

**Q3.** You want to comment on an entire test file with no single representative line. What should you do?  
**Answer:** Select **Add comment** on the file header in Files changed to create a **file-level comment**.

**Q4.** A line comment disappeared from the diff after the author pushed a new commit. Does that mean it was deleted?  
**Answer:** Possibly, but not necessarily. Check **Comments → Outdated** or comments on earlier revisions; the anchored line may have been edited or deleted.

**Q5.** A reviewer clicks Resolve on a thread. Does that mean the author fixed the code and all merge checks pass?  
**Answer:** **No.** Resolve is only a thread status; you still must verify the diff, tasks, approvals, CI, and other checks.

**Q6.** Does a comment containing `[blocking]` automatically disable the Merge button?  
**Answer:** No. That is only a text convention. To track mandatory work, create a task and use appropriate merge checks/branch restrictions.

**Q7.** A review has 8 inline comments. How can you submit feedback cleanly without triggering multiple emails?  
**Answer:** Use **Start review**, gather comments/tasks, inspect pending items, and click **Finish Review** to publish them in one batch.

**Q8.** How do a comment and a task differ?  
**Answer:** A comment is discussion; a **task** is a work item with completion tracking. Tasks can be checked by the `No unresolved pull request tasks` merge check.

**Q9.** Who can comment on a private Bitbucket Cloud PR?  
**Answer:** Users with **Read or higher permission** on the repository. Commenting access does not automatically grant Write, Admin, or merge permissions.

**Q10.** You marked a file Viewed, and later the author pushed a commit modifying that file. Do you need to look at it again?  
**Answer:** Yes. Bitbucket can reset Viewed when a file changes, signaling that the reviewer needs to inspect the new edits.

**Q11.** A one-line fix is sent by a reviewer via Suggest code. Who can click Apply suggestion?  
**Answer:** The PR author or a user with appropriate **Write** permission; applying creates a change/commit, so it still needs review and testing.

**Q12.** A PR has resolved comments and green CI on an older commit, and a new commit was just pushed. Can you conclude it is ready to merge?  
**Answer:** Not yet. You must check the new diff, review status, tasks, and build status of the **latest relevant commit**, plus destination branch merge checks/restrictions.

## 17. Key Takeaways

**General comments** are for **PR-wide** questions, risks, or decisions. **File-level comments** are for issues applying to **one file**. **Line comments** are for **exact code locations** needing inspection and fixes. To review effectively, pick the smallest scope with enough context, write actionable feedback, use tasks for trackable work, inspect outdated comments after new commits, and distinguish **Resolve → Approve → Merge**. These habits help teams use Bitbucket for safe collaboration and clear change traceability.

### Official References

- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): three comment levels, Files changed, Activity, Start/Finish Review, outdated/resolve, tasks, code suggestions, and Viewed.
- [Atlassian — Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/): PR, file, and line feedback; Approve/Decline actions.
- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/): author and reviewer roles in the collaboration workflow.
- [Atlassian — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/): PR size recommendations, @mention, and creating tasks for required fixes.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): tasks, review status, builds, and Premium enforcement.
- [Atlassian — Markup comments](https://support.atlassian.com/bitbucket-cloud/docs/markup-comments): formatting, references, and user mentions in comments.
- [Atlassian — Create Jira work items from Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/create-a-jira-issue-within-a-pull-request/): creating Jira work items from comments when integrated and permitted.
