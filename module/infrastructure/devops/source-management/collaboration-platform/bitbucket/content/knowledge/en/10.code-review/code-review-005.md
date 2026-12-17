# Approving, Unapproving, and Requesting Changes When Supported

In a development team, a pull request (PR) is not merely a place to display new lines of code. It is also where **reviewers make decisions**: whether the changes are good enough to integrate or need edits before acceptance. Three common actions are **Approve**, **Unapprove/Remove approval**, and **Request changes**. Each carries a different meaning for the author, the reviewers, and merge conditions.

This lesson belongs to the **Code Review** chapter of the **COLLABORATION_BITBUCKET** module. It situates review decisions within the collaboration workflow across workspaces, Git repositories, permissions, branches, PRs, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and release security. The primary guide uses **Bitbucket Cloud**; differences in **Bitbucket Data Center** are covered separately.

> **Important rule:** **Approve is not Merge**; **Request changes is not Decline PR**; **Unapprove does not delete review history or commits**. Every decision must be based on the actual code content and revision inspected, not merely the color of an icon next to a reviewer's name.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the differences between **Approved**, **Changes requested**, **no decision**, **Unapproved**, and PR lifecycle states.
2. Check diffs, commits, comments, tasks, and build status before approving.
3. Perform **Approve** on Bitbucket Cloud and verify approval appears in the UI.
4. Remove **your own** approval when you no longer agree with the changes; distinguish manual action from automatic approval resets.
5. Use **Request changes** or an equivalent mechanism **when supported by the product/UI**, accompanied by actionable feedback.
6. Read merge checks and explain why multiple approvals still may not allow merging.
7. Handle the loop of reviewer feedback → author pushes commits → reviewer re-inspects, including draft PRs and CI/CD.

## 2. Review Status Differs from PR Status

A **PR** proposes integrating a **source branch** into a **destination branch**. Reviewers express opinions on the content, while the PR maintains an independent lifecycle.

| Attribute | Common values | Meaning |
| --- | --- | --- |
| PR lifecycle | **Open** | PR is currently under review |
| PR lifecycle | **Merged** | PR has been merged into the destination branch |
| PR lifecycle | **Declined** | Proposal was closed without merging |
| Readiness | **Draft** | PR is in progress and not yet eligible to merge |
| Reviewer decision | **Approved** | That user reviewed and agrees with the current changes |
| Reviewer decision | **Changes requested / Request changes** | That user asks the author to make edits before agreeing |
| Reviewer decision | **No status / Unapproved** | No active approval from that user; does not mean the PR was rejected |

A PR can simultaneously be **Open + Ready for review**, have **two approvals**, and **one Changes requested** from different reviewers. A PR can also be **Open + Draft** and already approved early by someone; even then, a draft is not eligible to merge.

### Distinguishing Six Easily Confused Actions

| Action | Direct effect | What NOT to infer |
| --- | --- | --- |
| **Approve** | Records reviewer agreement; can count toward required approval count | Does not auto-merge, does not prove tests pass |
| **Unapprove** | Withdraws the reviewer's own current approval; lowers active approval count if previously counted | Does not cancel the PR or delete comments/commits |
| **Request changes** | Flags edits needed and sends a clear signal to the author; may affect merge checks | Does not close the PR or edit code automatically |
| **Comment** | Discuss/give feedback at PR, file, or code line level | Does not automatically set Changes requested status |
| **Resolve task/comment** | Marks a task/thread as addressed | Does not automatically Approve or clear Changes requested |
| **Decline PR** | Ends the PR lifecycle without merging | Not the normal way to request edits and continue reviewing |

**Do not use Decline to say "I haven't approved yet because bugs remain."** For Bitbucket Cloud, Atlassian documentation notes that a Declined PR cannot be reopened; proposing the changes again requires creating a new PR. Use comments, tasks, and Request changes when you want the author to keep fixing **in the same PR**.

## 3. Organizing Reviews in a Team

~~~mermaid
flowchart TD
    A["Author creates PR from feature into main"] --> B["Reviewer opens Diff, Commits, CI"]
    B --> C{"Evaluation result"}
    C -->|"Pass"| D["Approve"]
    C -->|"Needs fixes"| E["Request changes or task/comment"]
    C -->|"Insufficient info"| F["Comment and do not Approve yet"]
    E --> G["Author fixes on source branch and pushes"]
    F --> G
    G --> H["CI runs on new commit"]
    H --> B
    D --> I{"New commit or issue found?"}
    I -->|"Yes"| J["Unapprove / re-review per policy"]
    J --> B
    I -->|"No"| K["Verify all merge checks"]
    K -->|"Pass + permission"| L["Merge per workflow"]
    K -->|"No"| B
~~~

Assign roles clearly:

- **Author:** describes purpose, risks, tests, migration impact, replies to comments, and updates code.
- **Reviewer:** reads changes, gives specific feedback, updates review status based on actual findings.
- **Project/repository admin:** configures default reviewers, branch restrictions, and merge checks according to policy.
- **Merger/release maintainer:** verifies merge conditions and release readiness; never treats an approval as license to skip CI.

## 4. Before Approving: What to Check?

Suppose Bitbucket Cloud has private repository `commerce/checkout-api`, source `feature/PAY-247-discount`, destination `main`, requiring two different reviewers.

### 4.1. Verify PR and Permissions

1. Open the right **workspace → repository → Pull requests → PR**.
2. Verify **source repository/branch** and **destination repository/branch**; in a fork workflow, the two repos may differ.
3. Check whether the PR is **Draft or Ready** and still Open.
4. Read **Title/Description**: goal, scope, testing method, risks, and rollback.
5. Read **Files changed**, **Commits**, past comments, open tasks, and **build status**.

According to Bitbucket Cloud documentation, users with **Read permission or higher** can approve a PR. However, **merge** permission depends on other permissions and branch restrictions; someone may be able to read/approve without being allowed to merge. **An author's self-approval** may display an approval status, yet **does not count** toward the Cloud "Minimum number of approvals" merge check.

### 4.2. Content Checklist

| Check group | Questions to answer |
| --- | --- |
| Meets requirements | Do changes match the ticket/spec and touch only relevant modules? |
| Error paths | Were empty values, malformed inputs, timeouts, retries, and unexpected cases checked? |
| Data | Are authorization, validation, transactions, and migrations/rollbacks handled properly? |
| Security | Are there exposed secrets, tokens, personal data, unauthorized access, injection, or sensitive log leaks? |
| Consistency | Are naming, API contracts, exception design, and coding conventions appropriate? |
| Testing | Do new tests cover requirements, regressions, and negative cases? Did the final build succeed? |
| Operations | Are Pipelines, runner, webhook, deployment variable, or alert updates needed? |
| Release impact | Are there breaking changes, feature flags, migrations, backward compatibility concerns, or rollbacks? |

If a **diff is too large**, has hidden files, or includes binary/LFS files, do not approve based only on the snippet loaded in the UI. Use individual file loading or Git CLI to inspect unseen parts.

### 4.3. Using Git to Check Scope Before Review

In a clone where you have read access:

~~~bash
git status --short --branch
git remote -v
git fetch origin

# Commits only on feature compared to main
git log --oneline origin/main..origin/feature/PAY-247-discount

# Feature diff from merge base to tip of source branch
git diff --stat origin/main...origin/feature/PAY-247-discount
git diff origin/main...origin/feature/PAY-247-discount
~~~

`git diff main...feature` compares from the **merge base to feature**, unlike `git diff main feature` which compares the two current snapshots. When the source branch updates, **fetch again** before checking; a stale local clone does not reflect the PR's latest commit.

## 5. Approving a Pull Request on Bitbucket Cloud

### 5.1. Direct Approval

1. Open the PR to review and verify source branch, destination branch, and latest commit.
2. Select **Files changed** and read all relevant modifications. You can inspect files via unified/side-by-side, filter files, or choose an appropriate diff view.
3. Read **Commits** and **Overview/Activity**, responding to open points.
4. Check **Tasks**, Pipelines/CI results, and the merge checklist.
5. Once the code meets review criteria, click **Approve** near the top corner of the PR.
6. Verify your reviewer status displays **Approved** (the corresponding checkmark/badge), and the approval event is logged on the PR.

Per Atlassian documentation, the Approve button sits in the **top-right area** of the current Cloud UI. Placement may vary across versions; verify **the signed-in account is the intended reviewer** before acting.

**Approve is a reviewer's personal evaluation**, not a Git command, and does not alter branch contents. The author can keep pushing new commits; when that happens, check whether the approval remains valid under repository policy.

### 5.2. Approving When Using Start Review / Finish Review

Bitbucket Cloud supports **batched reviews** to avoid sending an email per comment:

1. In the PR, select **Start review**.
2. Browse **Files changed** and add inline comments or tasks. Items in the active draft review stay **pending** until submitted.
3. Select **View all pending comments and tasks** to review everything.
4. Select **Finish review**.
5. Under **Approval status**, choose the appropriate status such as **Approve**, **Request changes**, or **No status**, depending on options offered by the UI.
6. Submit the review and verify comments/tasks are published alongside the reviewer status.

**Do not confuse Start review with submitting a review.** Before clicking **Finish review**, teammates may not see pending comments yet. Batching helps organize feedback and reduces notification noise.

### 5.3. When Not to Approve Yet

For example, the reviewer finds this snippet:

~~~ts
export function applyDiscount(total: number, discount: number) {
  return total - discount;
}
~~~

The function does not check for **negative discount**, discount greater than total, or invalid number types. Do not approve merely because one happy-path test passed. The reviewer can comment:

> This function allows negative discounts or discounts larger than the total amount. Please add validation, boundary tests, and define the returned error per the contract before merging.

When this is a feature-blocking bug, the reviewer should **Request changes** if supported and aligned with policy, or create an **open task** while remaining unapproved. Never approve hoping "someone else will catch it".

## 6. Withdrawing Approval (Unapprove / Remove Approval)

**Unapprove** means **withdrawing prior agreement**. Common reasons include finding a bug after approving, the PR receiving unreviewed new commits, product requirement changes, or new security scan findings.

### 6.1. Manually Removing Approval on Cloud

1. Reopen the **exact PR** that is Open and verify the prior approval belongs to **your own account**.
2. Check your status in the **Reviewers** panel or review actions at the top of the PR.
3. If the UI displays **Remove approval**, **Unapprove**, or a toggleable approval status button, use that action to withdraw approval. Some UI versions present this via another menu/action.
4. If no option appears in the UI, **do not guess the Decline button**; consult current documentation or the official REST API with your granted permissions (Section 6.3).
5. Confirm you are no longer marked Approved, check PR activity, and inform the author why you withdrew approval.

**Unapproving does not delete comments, tasks, or commits.** Nor does it equal **Request changes**: if the author needs to fix specific items, post comments/tasks and set Changes requested status as supported by the UI.

### 6.2. Why Can an Approval Disappear Without the Reviewer Removing It?

Bitbucket Cloud includes an optional merge check **Reset approvals when the source branch is modified** (Premium). When enabled, new commits on the source branch reset prior approvals so reviewers inspect again. You can also configure **Keep approvals if there is no change to the diff** to avoid resetting on history-only edits that leave the effective diff unchanged.

Key points:

- **Do not assume** every push drops approvals in every workspace/plan.
- Check settings under **Repository/Project settings → Branch restrictions / Merge checks** and the policy for the destination branch.
- Automatic approval resets differ from manual reviewer unapprovals; both can reduce the active valid approval count.
- If review/merge automation depends on approvals, bots must query **current state**, rather than trusting a stale approved webhook event.

### 6.3. Authenticated REST API When UI Differs

Bitbucket Cloud provides an API to remove approval for **the authenticated account itself**:

~~~text
DELETE /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/approve
~~~

Example with a **hypothetical workspace/repository/PR** and a token managed in a secret store:

~~~bash
# Do not place real tokens in URLs, shell history, or documentation.
# BB_ACCESS_TOKEN must come from a secret manager with appropriate API permissions.
curl --request DELETE \
  --header "Authorization: Bearer $BB_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/commerce/checkout-api/pullrequests/42/approve"
~~~

On success, the API returns **204 No Content**. The call only removes approval for **the user authenticated by the token**, never someone else's approval arbitrarily. Check API scopes: for OAuth/Connect it is **`pullrequest:write`**; for scoped API tokens/Forge it is typically **`write:pullrequest:bitbucket`** per endpoint docs. Token-to-user/app binding, permission scope, and policy must be verified before automating.

**Never run DELETE against a live PR just to test syntax.** It mutates review state; use a test PR in a training workspace or execute only for valid, authorized business reasons.

## 7. Requesting Changes (Request Changes) When Supported

**Request changes** is a review status signaling **the PR needs edits before the reviewer can accept it**. It is a stronger signal than a general "looks off" comment.

### 7.1. Workflow on Bitbucket Cloud

1. Open the PR and inspect source/destination, commits, and current CI results.
2. Read **Files changed**; identify blocking bugs, evidence, and reasonable fix directions.
3. Write **inline comments** on the relevant code lines, or create tasks for required actions.
4. If the UI shows **Request changes** in the review action area, select it; when using **Start review**, choose **Finish review → Request changes** from the displayed status options.
5. Verify your reviewer state shows **Changes requested** and communicate clearly so the author knows what to fix.
6. After the author pushes commits, review the **diff since last review** or full diff, and verify tasks and tests before approving.

Request changes is currently available on **Bitbucket Cloud** and documented by Atlassian for reviews and webhooks. However, **exact button visibility and labels** can differ across UI versions/permissions/integrations. If an environment does not offer Request changes, use **clear comments/tasks and do not Approve**; do not describe a plain comment as having set Changes requested status.

### 7.2. Writing Actionable Change Requests

A good request should include **location**, **issue**, **risk**, and **completion criteria**.

| Poor phrasing | Actionable phrasing |
| --- | --- |
| "This code is wrong." | "In `applyDiscount`, negative discounts increase the total. Add a guard for 0..total and unit tests for -1, 0, total+1." |
| "Missing tests." | "Please add tests for expired coupons and payment service timeouts; assert expected HTTP status per API contract." |
| "Needs better security." | "Do not write access tokens to debug logs in `payment-client.ts`; mask the value and check CI logs." |
| "Needs optimization." | "This query runs in an N+1 loop; measure with 1,000 orders and propose a batch query if above threshold." |
| "Don't like this name." | "Name this `expiresAtUtc` instead of `time` to clarify timezone since it crosses multiple services." |

**Distinguish feedback severity:** minor style suggestions can be non-blocking comments; security flaws, wrong monetary calculations, or missing critical validation are usually **blocking requests**. Teams should align on severity rules instead of treating every comment as merge-blocking.

### 7.3. After the Author Fixes, Does Changes Requested Disappear Automatically?

In Bitbucket Cloud, merge checks offer **Reset requested changes when the source branch is modified**, which clears requested-changes status when the source branch updates. The existence of this option **does not mean it is always enabled** or that every push genuinely fixed the bug.

Safe workflow:

1. The author pushes new commits to the source branch and responds to each request.
2. The reviewer reads the new diff, runs/checks test results, and verifies the fix.
3. If the request is satisfied, the reviewer **removes Changes requested** or switches to **Approve** via the UI's available actions.
4. If still unmet, keep the requested-changes status and clarify what remains missing.
5. Verify the merge checklist and permissions before merging.

**A webhook or pushed commit is not proof the bug is fixed**; correctness must be verified on the new code.

### 7.4. API Support for Request Changes Status

Cloud REST API provides dedicated endpoints:

~~~text
POST   /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/request-changes
DELETE /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/request-changes
~~~

These endpoints set and clear **request changes** for the authenticated user, distinct from Decline. Use them only when integrations have proper permissions, token scopes, and controls; accompany them with comments/tasks to give the author explanations.

## 8. Data Center: Approve, Unapprove, and Request Changes

Bitbucket Data Center uses an **instance → project → repository** hierarchy and its review UI can differ from Cloud. According to **Bitbucket Data Center 11.0** documentation:

1. Open the PR in the corresponding project/repository.
2. Read **Overview**, **Diff**, and **Commits**, along with comments, tasks, and build status.
3. In the reviewer status area at the top of the PR, select **Approve** if satisfied.
4. Select **Request changes** if edits are needed; add clear comments explaining the issue.
5. **Click the currently selected status button again** or choose another status to change/remove your review status, per Data Center UI guidance.
6. Verify reviewer statuses and merge checks before handing off to the author/merger.

### 8.1. Status Names Across Versions

Older Data Center documentation used the label **Needs work**; newer versions display **Request changes**. In the Data Center REST API, the internal code **`NEEDS_WORK`** is still used, even though the UI starting in version **8.10** displays **Requested changes**. Common API values are:

~~~text
APPROVED    - Reviewer approved
UNAPPROVED  - Reviewer has not approved
NEEDS_WORK  - Reviewer requested edits from author (UI: Request changes)
~~~

Do not copy Bitbucket Cloud JSON/API URLs to call Data Center: **endpoints, authentication, permissions, and REST API versions differ**. If Data Center uses custom plugins for review workflows, verify their capabilities before instructing teammates.

### 8.2. Comparing Cloud and Data Center

| Aspect | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Approve | Approve button and option inside **Finish review** | **Approve** status indicator |
| Remove approval | Remove/unapprove action in UI or REST API DELETE approve | Click selected status again or switch status |
| Request edits | **Request changes** where UI supports; dedicated API | **Request changes**, older versions labeled **Needs work** |
| Batched review comments | **Start review → Finish review** | Depends on instance features/version |
| Reset approvals | Via Cloud merge check options, some Premium-only | Via Data Center reviewer/merge check configuration |
| Review status API | Cloud `/2.0/repositories/...` endpoints | Instance REST API with project key/repository slug |
| Plan and enforcement | Cloud Premium for certain mandatory merge checks | Depends on version, licensing, permissions, and server config |

## 9. Merge Checks: Reviewers Decide, But Do Not Replace Controls

A PR can have enough approvals and still be blocked from merging because the **source branch is too far behind**, builds are not green, unresolved tasks remain, another reviewer left Changes requested, or merge permissions are lacking.

### 9.1. Common Merge Checks on Cloud

| Merge check | What to check |
| --- | --- |
| **Minimum number of approvals** | Are there enough valid reviewer approvals per configuration? |
| **Minimum approvals from default reviewers** | Are there enough approvals from the default reviewer group? |
| **No changes are requested** | Does any reviewer currently have Changes requested status? |
| **No unresolved pull request tasks** | Have all mandatory tasks been resolved? |
| **Minimum successful builds on last commit** | Did the final commit reach the required successful builds with no blocking failures? |
| **Maximum commits behind destination** | Is the source branch within the threshold behind destination? |
| **Reset approvals after new source commits** | Were older approvals reset per policy? |
| **Reset requested changes after source update** | Was requested-changes status reset per policy? |

**Distinguish warnings from mandatory enforcement.** According to Cloud docs, standard merge checks may display only a **warning** on plans that do not support enforcement; **Prevent a merge with unresolved merge checks** is a **Premium** setting to block merging when checks fail. Therefore, never claim "the PR cannot merge" solely because of a red warning without checking plan and policy.

Even without technical enforcement, teams must still follow workflow rules. In strictly governed environments, project/repository admins should configure branch restrictions and merge checks to reduce bypass risks.

### 9.2. Example Approval Counting

Suppose a PR has:

~~~text
Author: Minh         -> self-Approves
Reviewer A: Lan      -> Approved
Reviewer B: Huy      -> Changes requested
Reviewer C: An       -> Not yet reviewed
Requirement: minimum 2 approvals, no Changes requested
~~~

Under Cloud rules, **the author's own approval does not count** toward the minimum approvals merge check. Thus there is only **1 valid approval** from Lan, and **Changes requested** from Huy remains. Do not merge. After the author fixes the code, Huy needs to re-review and can approve, and An can also review depending on assigned reviewers and default reviewer policies.

### 9.3. Impact of New Commits

~~~mermaid
sequenceDiagram
    participant R as Reviewer
    participant B as Bitbucket
    participant A as PR Author
    participant C as CI/Pipelines
    R->>B: Request changes + task
    B-->>A: Deliver feedback
    A->>B: Push new commit to feature
    B->>C: Trigger build per config
    C-->>B: Build status for new commit
    B-->>R: Update diff/review state per policy
    R->>B: Re-review, Approve if passing
    B-->>A: Updated review status and merge checklist
~~~

When re-reviewing, use **Files changed → changes since last review** (if provided by the UI) to focus on new edits, then inspect both the **effective diff** and related security points. A passing test on an older commit **does not prove** the new commit passes.

## 10. Integrating Bitbucket Pipelines, Runners, and Webhooks

### 10.1. Approval Does Not Replace Builds and Security Checks

**Bitbucket Pipelines** runs according to trigger settings in `bitbucket-pipelines.yml`, not by waiting until a reviewer clicks Approve by default. Jenkins/Bamboo and external systems depend on webhooks/polling and their job configurations.

Minimal example for a Node.js project with `package-lock.json`:

~~~yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: PR lint and tests
          script:
            - npm ci
            - npm run lint
            - npm test
~~~

This is an illustrative configuration and **only runs if the real project has those scripts** and Pipelines is enabled. Reviewers should verify the build status of the **latest commit** and required scan results before approving. When using a **self-hosted runner**, also verify runner status, networking, and secret permissions; an offline runner is a job execution failure, not an excuse to approve untested code.

### 10.2. Reviewer Status Webhooks

Bitbucket Cloud provides webhook events so bots/CI can detect review changes:

| Webhook event | Meaning |
| --- | --- |
| `pullrequest:approved` | Someone approved the PR |
| `pullrequest:unapproved` | An approval was removed |
| `pullrequest:changes_request_created` | A change request was created |
| `pullrequest:changes_request_removed` | A change request was removed |
| `pullrequest:updated` | PR updated for other relevant events |
| `pullrequest:fulfilled` | PR was merged |

Atlassian announced webhook subscription support for the two **Changes Request created/removed** events in **June 2026**. Do not assume older bots/integrations handle these events automatically; update subscriptions and consumer logic.

Webhooks can be redelivered, delayed, or arrive out of order. Before any sensitive action (such as auto-merging or deploying), bots must **query current state via API** along with all merge checks, rather than relying on a cached Approved event.

### 10.3. Separate Bot Permissions from Human Reviewer Permissions

A bot that only reads PRs does not need repository Admin permission. If a bot submits reviews via REST API, it requires tokens and scopes with matching permissions; all credentials must reside in a secret manager, never hardcoded in committed configs. When a PR comes from a fork or untrusted contributor, never expose production write tokens to jobs merely because the PR was Approved.

## 11. Special Situations

### 11.1. Draft PRs

In Cloud, reviewers **can review, Approve, or Request changes** on a draft PR per Atlassian docs. Those review statuses can persist when the author clicks **Mark as ready**, though a Draft is **not eligible to merge**. Authors still need to check approval-reset policies and CI on the final code.

### 11.2. Reviewer Approved, Then Discovered a Vulnerability

If a secret is spotted in the diff:

1. **Remove approval immediately** if previously Approved.
2. **Request changes** and leave a comment/task, avoiding repeating the secret value in comment text.
3. Notify the proper security channel; request rotating/revoking the exposed credential per protocol.
4. Wait for the fix, inspect Git history and impact; deleting a line in a new commit **does not guarantee** the secret vanished from history.
5. Re-approve only once remediation is verified and relevant checks pass.

### 11.3. Author Pushes New Commits After Approval

Never assume "previously approved" implies **all subsequent commits are accepted**. Teams can enable **Reset approvals on source modification** (Cloud Premium) or require reviewers to manually unapprove and re-review. The goal is ensuring the final decision applies to **the exact code that will actually merge**.

### 11.4. One Reviewer Requests Changes While Another Approves

Never use raw approval counts to override a serious change request. Configure **No changes are requested** and unresolved tasks when the organization needs technical merge blocking. If Cloud enforcement is unavailable on the current plan, the team must still resolve reviewer conflicts through designated owners.

### 11.5. Missing Request Changes or Unapprove Button

Possible causes: insufficient permissions, PR already Merged/Declined, viewing in a different mode, or unsupported UI version/integration. Troubleshooting steps:

- Verify you are signed in to the right account with permission to read the PR.
- Open the PR in a **browser** instead of only an IDE plugin.
- Check whether **Start review / Finish review** and an Approval status field exist.
- For Unapprove, inspect reviewer status buttons/menus or supported REST APIs.
- If Request changes is unavailable, use **comments/tasks** and do not Approve; never switch the PR to Declined.
- On Data Center, check version and **Needs work / Request changes** labels.

## 12. Scenario Walkthrough: Fixing Discount Logic

The Checkout team has private repository `commerce/checkout-api`, PR #42 from `feature/PAY-247-discount` into `main`. Two reviewers are Lan (business logic) and Huy (security). Team rules require **at least two valid approvals**, **no Changes requested**, **no blocking open tasks**, and **green final build**. Suppose Cloud Premium has **Prevent a merge with unresolved merge checks** enabled.

### Review Round 1

1. Lan reads the diff and spots subtraction without bounding the discount. Lan selects **Request changes** and creates a task for validation and boundary tests.
2. Huy checks access control and logging, finds no issue on the current commit, and clicks **Approve**.
3. The merge checklist still fails because Lan is in **Changes requested**, only one approval exists, and the task is unresolved.

### Author Fixes Code

The author updates the code:

~~~ts
export function applyDiscount(total: number, discount: number): number {
  if (!Number.isFinite(total) || !Number.isFinite(discount)) {
    throw new Error("Invalid monetary amount");
  }
  if (total < 0 || discount < 0 || discount > total) {
    throw new Error("Discount out of range");
  }
  return total - discount;
}
~~~

This snippet **illustrates input validation**, not a full production currency solution: where strict monetary precision is needed, use smallest currency units as integers or a decimal library per domain rules. The author adds tests for negative discounts and discounts exceeding total and pushes a new commit; Bitbucket updates the PR.

### Review Round 2

1. Lan reads the new diff, checks tests and build status; once requirements are met, Lan **Approves** or clears Changes requested per the UI.
2. Huy inspects the new commit; if approval reset policy is on, Huy must **re-Approve**. Even without auto-reset, the team requires Huy to confirm security impact of the new commit.
3. All reviewers verify tasks, build status, and the merge checklist.
4. Only when all required conditions pass does an authorized user proceed with Merge.

### Extra Exercise: Removing Approval

Suppose Lan Approved, then discovered tests still used mock data without exercising error paths. Lan needs to **withdraw approval**, leave a concrete comment, and wait for another commit. If the Cloud UI lacks an obvious Unapprove button, use the organization's supported mechanism or the DELETE approve endpoint with **Lan's own credentials** and valid permissions in a practice environment.

## 13. Troubleshooting Table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Reviewer does not see PR in list | Not added as reviewer, wrong filter, missing repo access | Check PR URL, Reviewers, Read permission, and filters |
| No Approve button | Viewing via plugin/other UI, PR ended, account lacks permission | Open PR on Bitbucket, check status/permissions |
| Commented, yet reviewer still has no status | Comments **do not automatically count as approval/request changes** | Submit **Finish review** or explicitly pick a review status |
| Pending comments not visible to author | Started review but did not click Finish review | Inspect and submit the review |
| Approved, yet approval count did not increase as expected | Author self-approved, approval reset, default reviewer rules | Check valid reviewers and merge checks |
| Approval vanished after push | **Reset approvals** is enabled | Reviewer inspects latest commit and re-approves |
| Request changes did not clear even though author fixed code | Reset option disabled or reviewer has not confirmed | Reviewer checks new diff and removes/switches status |
| Enough approvals, yet merge still blocked | Changes requested, open task, failing build, conflicts, or branch restriction | Inspect each item in the merge checklist |
| Cannot see Request changes | UI/permissions/version does not support current option | Use comments/tasks, do not Approve; check docs |
| Data Center shows Needs work instead of Request changes | Label difference across versions | Check instance docs; meaning is edits required |
| REST API Unapprove returns `401` / `403` | Invalid/expired/under-scoped token or wrong user | Check account and scopes; never print secrets |
| Bot still reports PR "approved" after unapprove | Bot handles approved events but not unapproved | Subscribe to proper events, re-read PR status via API |
| Pipeline is green, yet reviewer objects | CI only verifies automated checks | Address review feedback; do not force merge |
| Comment marked outdated | Source branch altered commented lines | View comment history and new diff; do not assume resolved |

## 14. Reviewer Checklist

**Before deciding:**

- [ ] Correct workspace, repository, PR, source, and destination.
- [ ] Inspected all relevant files/commits, including hidden or binary diffs.
- [ ] Understood business requirements and critical failure cases.
- [ ] Verified unit/integration tests and build status of the latest commit.
- [ ] No unresolved secrets, access flaws, sensitive data, or operational risks.
- [ ] Blocking comments/tasks state concrete details, assignee, and completion criteria.

**When deciding:**

- [ ] Choose **Approve** only when satisfied with the code under review.
- [ ] Choose **Request changes** when fixes are required before merge and supported; explain why clearly.
- [ ] If discussion only, choose comment or **No status**; avoid unnecessary blocking statuses.
- [ ] If an earlier approval no longer holds, **Unapprove** via the supported mechanism.
- [ ] Never Decline a PR merely to request further fixes inside the same PR.

**Before merging:**

- [ ] Counted valid approvals accurately, excluding author self-approval from Cloud checks.
- [ ] No blocking Changes requested or unresolved tasks remain.
- [ ] Merge checks, branch restrictions, and latest-commit builds pass.
- [ ] PR is not Draft and the merger has appropriate permissions.
- [ ] CI/CD/runners, webhooks, secrets, and rollback plan reviewed if changes impact releases.

## 15. Self-Check Questions

1. **Does Approve mean the PR has merged?** No. It is only a reviewer's decision; merging is a separate action governed by permissions/merge checks.
2. **Does withdrawing approval delete comments and commits?** No. It only removes the active acceptance status.
3. **How do Request changes and Decline PR differ?** Request changes keeps the PR open for ongoing edits; Decline ends the current proposal.
4. **Does commenting "please fix this bug" automatically set Changes requested?** No, you must select the matching review status if available.
5. **If the author self-approves, does Cloud's Minimum number of approvals check count it?** No.
6. **Can reviewers Approve a draft PR?** Yes, though a Draft PR is not eligible to merge until marked Ready.
7. **Does every push automatically reset approvals?** No. It depends on configuration; Cloud offers a Premium reset-approvals setting.
8. **What name does the Data Center API use for requesting edits?** `NEEDS_WORK`; newer UIs typically display Request changes/Requested changes.
9. **Which webhook event fires for Cloud Unapprove?** `pullrequest:unapproved`.
10. **Two approvals exist, yet another reviewer still has Changes requested. What applies?** Check the **No changes are requested** merge check and address the change request before merging.

## 16. Summary and References

- **Approve** expresses agreement with code at review time; **Unapprove** withdraws agreement; **Request changes** signals edits are needed. None of these three actions equals **Merge** or **Decline**.
- Cloud supports direct Approve, **Start review → Finish review**, Request changes, Unapprove via UI/API mechanisms, and policy-based merge checks.
- Data Center lets you select **Approve/Request changes** and click again/switch status; older versions show **Needs work**.
- **Merge checks** evaluate approval counts, Changes requested, tasks, and builds; **Cloud Premium** supports blocking merges on unmet checks and resetting approvals on source branch modifications.
- Reviews must apply to the **latest commit**, never treating past Approved events or old build statuses as current proof.
- Protect permissions, secrets, Pipelines/runners, webhooks, and release workflows independently of any individual reviewer's decision.

**Atlassian documentation for hands-on reference:**

1. [Review code in a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/) — Files changed, Start/Finish review, comments/tasks, and Approve.
2. [Review a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/) — basic review and approval steps.
3. [Suggest or require checks before a merge — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — approval rules, Changes requested, reset approvals, and Premium enforcement.
4. [Draft pull requests — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/) — reviewer status while PR is Draft/Ready.
5. [Decline a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/decline-a-pull-request/) — distinguishing Decline from requesting edits.
6. [Bitbucket Cloud REST API — Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) — Approve, Unapprove, Request changes, Remove change request, and scopes.
7. [Event payloads — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/) — approved/unapproved and changes request events.
8. [Atlassian developer announcement — Request Changes webhooks](https://developer.atlassian.com/cloud/bitbucket/announcement-new-request-changes-webhooks/) — events added June 2026.
9. [Reviewing a pull request — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/reviewing-a-pull-request-808488540.html) — Approve, Request changes, and review UI.
10. [Bitbucket Data Center REST API — Pull requests](https://developer.atlassian.com/server/bitbucket/rest/v1003/api-group-pull-requests/) — APPROVED, UNAPPROVED, and NEEDS_WORK states.

*Time note:* Content was compiled against Bitbucket Cloud/Data Center documentation and REST APIs verified as of **December 2026**. Button positions, review status labels, plans, and merge conditions may vary by version/configuration. Verify directly on your actual workspace or instance before changing production policies.
