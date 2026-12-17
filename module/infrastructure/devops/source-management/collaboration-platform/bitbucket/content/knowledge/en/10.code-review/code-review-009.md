# Re-Checking New Changes After a Feedback Round in Bitbucket Code Review

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain why **every push after feedback** can change both what needs reviewing and the test evidence of a pull request (PR).
2. Accurately identify the **previously reviewed commit** and the **latest commit** on the source branch, distinguishing the delta between those two points from the overall PR diff.
3. Verify the author addressed comments, tasks, and design questions **as required**, rather than merely marking them complete.
4. Assess impacts on tests, Bitbucket Pipelines, merge checks, branch restrictions, permissions, and operational configs such as webhooks, runners, or secrets.
5. Properly handle commits that are **amended, rebased, squashed, or force-pushed**, causing history and diffs to shift compared to the prior review round.
6. Record a verifiable re-review outcome, request further edits when needed, and approve per policy only on **the exact code revision actually inspected**.

This lesson belongs to the **Code Review** chapter of the **COLLABORATION_BITBUCKET** module. Bitbucket supports software collaboration through workspaces, Git repositories, permissions, branches, PRs, and code reviews. Throughout a PR's lifecycle, verifying post-feedback changes ensures that team review rules, merge checks, CI/CD, and release workflows accurately reflect the exact code about to be merged.

> **Scope:** Instructions use **Bitbucket Cloud** and Git, focusing on verifiable re-review principles. UI item names, availability of "changes since last review", post-push approval handling, and merge check enforcement depend on version/plan/repository settings. Do not assume every workspace provides a "changes since last review" button or automatically resets approvals when the source branch changes. All repositories, users, hashes, and test outputs shown here are hypothetical.

## 1. How Does a Code Review Feedback Loop Work?

A typical review loop:

1. Author opens a PR from `feature/order-validation` into `main`.
2. Reviewer reads the diff, checks the PR description, and comments on lines needing clarification or fixes.
3. Author updates code, adds tests, creates commits, and pushes to the source branch.
4. Bitbucket updates the PR diff/commits; pipelines may trigger depending on configuration.
5. Reviewer **re-checks** the new changes against earlier feedback and evaluates any new side effects.
6. If satisfied, reviewer submits approval or confirms per workflow. If not, reviewer sends further feedback.
7. Only when merge permissions and **merge checks** are satisfied does an authorized user merge.

Key reminder: **a PR is not static**. Even when its title and goal stay constant, the source branch can accumulate commits, change tests, or be rebased.

### 1.1. Diagram of a Feedback Loop

```mermaid
flowchart TD
    A["PR at commit A<br/>Reviewer reads diff"] --> B["Comments / tasks / change requests"]
    B --> C["Author edits and pushes commit B"]
    C --> D["Reviewer verifies<br/>A → B and current PR diff"]
    D --> E{"Feedback addressed<br/>correctly?"}
    E -- "No" --> F["New comment / request more tests"]
    F --> C
    E -- "Yes" --> G{"Latest CI and<br/>merge checks pass?"}
    G -- "No" --> H["Wait for results / fix failures"]
    H --> D
    G -- "Yes" --> I["Approve or finalize review<br/>per policy"]
    I --> J["Authorized user merges"]
```

This diagram shows a business workflow, not a single automated button. How Bitbucket displays approvals, blocks merges, and resets approvals varies with actual configuration.

### 1.2. Four States That Must Not Be Equated

| State | Meaning | What it does NOT prove |
| --- | --- | --- |
| **Comment replied to by author** | There is a response on the PR | That code was fixed right or tests ran. |
| **Task marked complete** | A work item was marked handled | That the reviewer inspected the resulting fix. |
| **Reviewer previously approved** | An approval was recorded at some earlier time | That the reviewer inspected commits pushed afterward. |
| **Green pipeline** | Steps in a particular run succeeded | That all security/business risks were reviewed or the run matches the latest commit. |

**"Comments resolved" alone is never an end-of-review criterion**; you must inspect both the fix content and its side effects.

## 2. Identifying the Reviewed Revision vs. the Proposed Merge Revision

### 2.1. Key Terms

| Term | Example | What is it used for? |
| --- | --- | --- |
| **Source branch** | `feature/order-validation` | Branch holding the code the author proposes to merge. |
| **Destination branch** | `main` | Branch receiving the changes when the PR merges. |
| **Old source HEAD** | `A` | Tip commit of the source branch inspected in the previous round. |
| **New source HEAD** | `B` | **Current** tip commit of the source branch after the push. |
| **Merge base** | `M` | Common ancestor, usually the baseline for comparing PR diff against destination. |
| **Pipeline run** | Run attached to `B` | CI evidence for the new revision, if configured to run. |
| **Approval/review event** | Timestamp when reviewer approved | Helps determine whether approval occurred before or after the push. |

Commit SHAs uniquely identify Git contents. A branch name can move to another commit, whereas a commit's SHA never changes. Therefore **"I reviewed the feature branch" is insufficient** without knowing when or which commit.

### 2.2. Simple History Example

```text
Before feedback:
M --- A1 --- A2          feature/order-validation (commit A)
 \
  D1                      main

After author edits and pushes:
M --- A1 --- A2 --- B1    feature/order-validation (commit B)
 \
  D1                      main
```

Here:

- **`A → B`:** shows what the author newly changed after review.
- **`M → B`:** shows the PR's changes measured from the common base with the destination branch.
- If `main` gained new commits, the **merge base or overall diff may shift**; inspect the latest destination state too.

What the reviewer must observe is not only the lines edited in `B1`, but whether **the entire PR change still meets requirements and stays compatible with the destination branch**.

### 2.3. Gathering Evidence in Bitbucket

In a real PR, use tabs/sections such as **Overview/Activity, Commits, Files changed, Builds/Pipelines, Tasks**, depending on the UI:

1. Verify **workspace, source repository, destination repository, and target branch**.
2. Note the **commit SHA** of the source branch reviewed previously from notes/timeline.
3. Check the latest commit SHA under **Commits** and its push timestamp.
4. Read Activity to see which comments, tasks, and approvals occurred before vs. after the push.
5. In Files changed, inspect the current PR diff and cross-check files already evaluated.
6. If the UI offers a filter for changes since your last review, use it as an aid; **still verify SHAs and the overall diff**.
7. Check pipeline/build status applying to the current commit, never relying on a green run from an earlier round.

**Do not rely solely on "viewed" file indicators in the UI as proof.** Depending on the UI, viewed marks may just be personal reading aids; they do not replace revision comparison.

## 3. Distinguishing Three Types of Diffs to Inspect

### 3.1. Diff Between Two Review Rounds: A → B

Answers: **"What else did the author change since my feedback?"**

- Lines modified to address comments.
- Newly added tests and altered existing tests.
- Renamed/moved files, deleted code, or out-of-scope edits.
- Adjustments the author made that **were not mentioned in feedback**.

This is usually the best starting point when the PR was thoroughly reviewed in the previous round.

### 3.2. Overall PR Diff: Merge Base → B

Answers: **"If this PR merges right now, what changes does the destination branch receive?"**

Inspecting only the new delta can miss:

- Unmodified older code that now interacts differently with the new lines.
- Test files that no longer cover a bug from an earlier round.
- New fixes that break assumptions of an older helper call.
- Destination branch changes that invalidated prior assumptions.

Hence, after reading delta A → B, at least **re-read affected regions** in the overall diff.

### 3.3. Changes on the Destination Branch: Integration Base Shift

While the author addressed comments, another PR may have merged into `main`. When that happens:

- Your PR may need **fetch, merge, or rebase** per team rules.
- Previous CI may have run against a stale codebase.
- Conflicts or subtle interactions with newly merged code may arise.
- API/schema/permission compatibility checks may need re-running.

**Bottom line:** Delta A → B does not always represent the full behavioral change when integrated into the latest `main`.

### 3.4. Decision Table

| Situation | Scope the reviewer should prioritize |
| --- | --- |
| Small commit adding unit tests per comment | Inspect A → B, read tests and related code in the overall diff. |
| Validator structural changes across multiple files | Inspect A → B and all linked files/callers. |
| Rebase changed every SHA | Compare commit contents/types before vs. after; do not equate new SHAs with logic edits. |
| `main` received a migration from another PR | Check current PR diff against updated destination, integration tests, and compatibility. |
| PR modified Pipelines or secret references | Audit permissions, triggers, runners, and CI on the new commit; not only the commented line. |
| PR changed source/destination after review round | Re-review the entire PR against the new target because comparison scope and rules may differ. |

## 4. Comparing Commits with Git to Re-Verify

When explicit proof is needed, use local Git on an authorized repository clone. Hypothetical values:

```text
Repository: acme-engineering/checkout-api
Destination: origin/main
Source: origin/feature/order-validation
OLD_SHA: commit reviewed in the previous round
NEW_SHA: current tip commit of the source branch
```

### 4.1. Check Remotes and Fetch Updated Refs

```bash
git status -sb
git remote -v
git fetch origin
git branch -a
git log -1 --format="%H %s" origin/feature/order-validation
git log -1 --format="%H %s" origin/main
```

Work only with valid remote URLs from Bitbucket. `git fetch` downloads new commits/refs; **it does not modify your checked-out local branch**.

If the PR comes from a fork, source and destination may live on **two different remotes** (`origin`/`upstream`); verify the right repositories before running comparison commands.

### 4.2. Compare A → B When Both Commits Are Accessible

Replace `OLD_SHA` and `NEW_SHA` with the actual verified SHAs:

```bash
# Files changed between two states of the source branch
git diff --name-status OLD_SHA NEW_SHA

# Summary of changed files/lines
git diff --stat OLD_SHA NEW_SHA

# Full content diff
git diff OLD_SHA NEW_SHA

# Check for whitespace errors in the delta
git diff --check OLD_SHA NEW_SHA
```

To focus on one commented file:

```bash
git diff OLD_SHA NEW_SHA -- src/orders/order-validator.ts
```

`git diff A B` compares the **snapshots** of two commits. It lets you inspect content changes even when the old commit is no longer an ancestor of the new commit (e.g., after a rebase), **as long as local Git still holds both objects**. Do not confuse this with a list of added commits.

### 4.3. Inspecting New Commits When History Advances Linearly

```bash
git log --oneline --decorate OLD_SHA..NEW_SHA
```

This lists commits reachable from `NEW_SHA` that are not reachable from `OLD_SHA`. For a simple fast-forward update, this cleanly lists the added commits.

If the author **rebased or force-pushed**, old SHAs may be replaced and this commit-range listing **can no longer be interpreted simply as "new commits after review"**. In that case, prefer comparing snapshots A → B, note the rewrite, and re-inspect the overall PR diff.

### 4.4. Comparing Against the Current Destination Branch

```bash
# Source changes measured from merge base with main
git diff --stat origin/main...origin/feature/order-validation
git diff origin/main...origin/feature/order-validation
```

In `git diff A...B`, the triple dot uses **merge base(A,B)** as the starting point compared to `B`. This usually shows changes specific to the feature branch relative to the shared base. `git diff A B` (two endpoints) answers a different question. Note that Bitbucket may compute PR diffs using its own logic across merges/branches, so cross-check against the live UI.

To inspect commits belonging exclusively to either side:

```bash
git log --oneline --left-right --graph origin/main...origin/feature/order-validation
```

Never assume `git log ...` and `git diff ...` share identical semantics simply because both use triple-dot syntax.

### 4.5. Reading a Delta Meaningfully

Previous round example:

```typescript
function isValidQuantity(quantity: number): boolean {
  return Number.isInteger(quantity);
}
```

Reviewer commented: "Must reject negative and 0 quantities; please add boundary tests."

After feedback, the author updated it to:

```typescript
function isValidQuantity(quantity: number): boolean {
  return Number.isInteger(quantity) && quantity > 0;
}
```

On delta A → B, the reviewer should ask:

1. Does `quantity > 0` satisfy the requirement?
2. Were tests added for `-1`, `0`, `1`, and non-integer values?
3. Are input errors mapped to standard API error responses?
4. Does the logic apply at **all entry points**, not only one controller?
5. Could legacy clients rely on `0`, requiring a breaking-change notice?

Do not stop at "the edited line looks right" when behavior must hold across multiple layers.

## 5. Checking Each Comment and Task After Updates

### 5.1. From Comment to Acceptance Criteria

Feedback should define **verifiable outputs** rather than vague demands. For example:

| Prior round comment | What to look for in the next round |
| --- | --- |
| "Do not allow negative or zero quantities." | Code enforces constraint; tests cover negative/0/valid inputs. |
| "Never print tokens in logs." | Secret logging removed, tested or verified in logs; impact on already-emitted logs reviewed. |
| "Handle webhook timeouts." | Appropriate timeout/retry/idempotency logic and failure-case tests. |
| "This pipeline could accidentally deploy production." | Triggers, environment conditions, and deploy permissions fixed/verified. |
| "Refactor function for testability." | New structure has isolated tests and does not break public API unexpectedly. |

If a comment merely said "Fix this" or "Refactor", clarify **purpose and sufficiency criteria** before guessing edits. Reviewers should evaluate outcomes rather than forcing exact implementation details when an alternative is safe and well explained.

### 5.2. Procedure for Re-Checking Comments

For each comment from the prior round:

1. Re-read the **original line context and feedback intent**; when files shift, comments may sit on an older diff version.
2. Read the author's reply and check whether they pointed to a commit or modified area.
3. Open **delta A → B** at the corresponding file/function and compare against acceptance criteria.
4. Inspect new tests and test outputs (if tests were requested).
5. Inspect the overall PR diff and affected callers.
6. If met, record confirmation; mark tasks resolved per workflow and permissions.
7. If unmet, explain the remaining failure scenario, suggest checks, or ask a specific question.

**Never "resolve all" just to shrink the task count.** Task state in Bitbucket is a coordination signal; the reviewer must verify the substance was satisfied.

### 5.3. Which Comments Should Stay Open?

Keep open or mark incomplete when:

- The author replied "fixed" yet the diff shows no matching change.
- Promised tests are missing, or the pipeline for the new commit is still pending/failed.
- The fix exposes an unhandled edge case.
- An API/schema decision still lacks owner confirmation.
- The author switched solutions without explaining differences or trade-offs.
- The comment involves secrets, permissions, or production requiring an authorized specialist.

Conversely, do not keep tasks open over personal naming preferences if the code satisfies style guides and team criteria. Distinguishing **blocking fixes**, **questions**, and **optional suggestions** keeps review rounds focused.

### 5.4. Example of Recording Re-Review Feedback

Feedback can be brief yet verifiable:

```text
Verified delta A → B in order-validator.ts and unit tests.
quantity <= 0 is now rejected; tests for -1/0/1 are included in the new suite.
Suggest adding a case for payloads missing quantity before closing this task.
Pipeline for commit B is still running, so PASS status is not confirmed yet.
```

This example illustrates **phrasing style**, not real output from any repository. Reviewers must substitute actual SHAs, files, and observed test results.

## 6. New Changes Can Introduce New Risks

Reading only where comments pointed can miss out-of-scope edits. After every push, check:

### 6.1. Unplanned Files and Changes

- Does `git diff --name-status OLD_SHA NEW_SHA` reveal unrelated files?
- Were `.env` files, private keys, tokens, personal data, build artifacts, or sensitive logs added?
- Were `bitbucket-pipelines.yml`, release scripts, dependency lockfiles, or IAM configs edited outside the PR description?
- Were endpoints, schemas, migrations, or permissions changed without the previous reviewer seeing them?
- Were tests deleted or assertions weakened just to make the pipeline green?

A test passing after weakening assertions is not proof a bug was fixed properly.

### 6.2. Regressions and Consistency

Suppose the author updates a validator to reject negative quantities while forgetting a bulk import flow uses a separate validator. Inspecting only the modified file is insufficient.

Cross-check:

1. Call sites and parallel processing branches.
2. Boundary cases, invalid inputs, and error handling.
3. Contracts/serialization with clients or external services.
4. Migration ordering and backward/forward compatibility.
5. Performance and observability (metrics/logs/traces) if hot paths changed.
6. Tests or verification methods tailored to each risk.

### 6.3. Distinguishing Delta Size from Risk Size

A PR adding 500 lines of docs usually carries lower runtime risk than one changing a single permission line on a runner. Line count is not a sufficient review criterion. Prioritize:

- **User impact:** data corruption, API breakage, service outage.
- **Attack surface:** authentication, authorization, secret handling.
- **Reversibility:** pure code edits versus destructive data migrations.
- **Blast radius:** a single module versus a deployment pipeline shared across repos.
- **Testability:** local unit tests versus requiring staging/integration environments.

## 7. Handling Approvals and PR State After New Commits

### 7.1. Approval Before New Edits Does Not Cover New Code

Suppose reviewer Lan approved at commit `A`. The author pushes `B`, adding token validation logic and updating Pipelines. Then:

- **Technically**, Lan must inspect the newly affected areas before confirming readiness.
- In **Bitbucket**, approvals may persist, reset, or change status depending on active settings and environment features.
- Under **merge policy**, approval counts must be re-evaluated on the current PR; never rely on a vague sense of "there's already a green checkmark."

Do not claim Bitbucket always clears approvals on every push. If a workspace uses settings like resetting approvals when the source branch changes, verify the actual configuration and observed behavior; other merge checks may also apply.

### 7.2. When Should a Reviewer Request Re-Review?

- Business logic, API contracts, schemas, or permissions changed after approval.
- A rebase/force-push or destination change significantly altered the diff.
- Important tests changed/were deleted, or pipeline status shifted.
- Addressing comments introduced a new, unreviewed design.
- The author edited webhooks, runners, secret references, or deployment configs.
- New commits on the destination branch may affect integration.

Authors should **proactively notify reviewers** of what changed, citing commits/paths rather than assuming push notifications convey enough context.

### 7.3. Author and Reviewer Responsibilities

| Role | Actions required after a new push |
| --- | --- |
| **Author** | Summarize edits from feedback, list addressed comments, update PR scope and new test/CI evidence. |
| **Reviewer** | Inspect A → B, cross-check comments, re-read affected PR areas, evaluate CI, and approve only when justified. |
| **Maintainer** | Check merge checks and branch restrictions; never waive rules based on stale approvals. |
| **CI/CD owner** | Check job, runner, secret, permission, and deployment environment impacts when pipelines change. |
| **Service owner** | Sign off on risks and decisions exceeding regular reviewer authority. |

## 8. Checking Bitbucket Pipelines and Merge Checks on the Latest Commit

### 8.1. Confirm Which Revision a Pipeline Run Tested

A green pipeline run on `A` does not prove `B` passes. After a push:

1. Open the PR and check the latest commit SHA.
2. Check Pipelines/Builds to see which run tested `B` or the merge-result revision required by policy.
3. Read each required step: lint, unit, integration, build, scan.
4. Check statuses: **success, failed, pending, stopped/skipped**.
5. If self-hosted runners are used, confirm the job ran on the right runner rather than being skipped due to missing labels/permissions.
6. If a pipeline is missing or did not match branch triggers, never write "CI green" based on a different run.
7. Verify whether merge checks are **enforced** or advisory warnings under your plan/settings.

### 8.2. Example of Out-of-Context Green CI

```text
PR source before review: A
Pipeline #101: PASS at A

After feedback:
Latest PR source: B
Pipeline #102: PENDING at B
```

**Correct conclusion:** There is not yet required pipeline evidence passing for `B`. Reviewers may continue reading code, but must not write "all checks pass" or request merge before required checks complete.

A pipeline on `B` might also run only unit tests while omitting integration tests. **A green run is scoped evidence**, not an absolute guarantee.

### 8.3. Merge Checks and Branch Restrictions

In Bitbucket, policies may evaluate:

- Minimum number of approvals.
- Unresolved tasks.
- Build/pipeline status.
- Push/merge permissions on the destination branch.
- Additional organization rules.

**Configuration and enforcement capabilities depend on plan/version.** Never assume every visible check blocks merging. During re-review, maintainers must confirm the actual enforcement active on the destination branch.

### 8.4. When a PR Also Modifies Pipelines Config

Suppose a prior comment asked to remove a production deploy trigger from feature branches. The author edits `bitbucket-pipelines.yml` in `B`. Reviewers must check:

| Check | Question |
| --- | --- |
| **Triggers** | Which jobs run on feature branch pushes, PR creation, or merges to `main`? |
| **Deployment environment** | Could it accidentally deploy to staging/production? |
| **Credentials** | Are tokens/secrets written into YAML or logs? |
| **Runners** | Which runner executes it, and are its network/host permissions overly broad? |
| **Artifacts** | From which SHA are artifacts built, and could another commit's artifact be reused? |
| **Rollback** | If the job breaks after merging, is there an appropriate recovery path? |

**Never trigger a test production deployment** just to prove a comment was addressed. Use authorized sandbox/staging environments and proper deployment records.

## 9. Rebase, Amend, Squash, and Force-Push: Non-Linear History

### 9.1. Why Do SHAs Change?

An author may:

- Use `git commit --amend` to alter the latest commit.
- `git rebase` onto `main` or reorder/edit commits.
- `git rebase -i` to squash/fixup commits per team conventions.
- Force-push a personal branch after rewriting history.

History rewrites can produce **new SHAs even when some code content stayed identical**. Conversely, new SHAs can also carry substantial edits needing review.

### 9.2. Why `git log OLD_SHA..NEW_SHA` Can Mislead

If `OLD_SHA` is no longer an ancestor of `NEW_SHA`, `git log OLD_SHA..NEW_SHA` lists commits reachable from one side, **which does not mean all of them represent newly introduced content edits**.

To inspect properly:

1. Check whether local Git still holds both commits; if not, do not assume every old SHA can be fetched directly from the server.
2. Compare **snapshots** using `git diff OLD_SHA NEW_SHA`.
3. Inspect the overall PR diff against the current destination.
4. Match commit messages/purposes with actual modified files.
5. Re-read older comments that may have turned **outdated** due to shifted files/lines.
6. Re-run required tests and check active approvals/merge checks.

Advanced tools like `git range-diff` can compare two commit series, though you must understand each series' base/tip; they do not replace reading code and verifying tests.

### 9.3. Force-Push Risks

Force-pushing can move the remote branch away from previously reviewed commits; old comments and approvals may no longer align with the diff. On shared branches, rewriting history disrupts teammates' local clones.

Never casually run `git push --force` to "clean up history" mid-review. If allowed by repo policy and the team intentionally uses `--force-with-lease` on a personal branch, coordinate first, check remote refs, and clearly share **old/new SHAs** with reviewers. `--force-with-lease` lowers overwrite risks without eliminating every hazard.

**Never force-push protected branches** or use it to bypass branch restrictions.

### 9.4. What If `OLD_SHA` Is No Longer Accessible?

Sometimes old commits were replaced, local clones lack the Git objects, and Bitbucket no longer exposes the old revision:

- Check the PR's Activity/Commits for remaining visible history.
- Ask the author for the old SHA, saved diff, or before/after details if legitimately retained.
- Inspect a clone that cached the old revision (if available and permitted); never copy data outside policy.
- Without sufficient A → B evidence, **re-review the entire current PR diff** and explicitly note that the delta could not be fully verified.

Never report "verified all new changes" if the prior reviewed state could not be observed.

## 10. Destination Branch Changes and Conflicting PRs

A PR may have been reviewed at `A` when `main` was at `D1`, while by `B`, `main` advanced to `D2`.

```text
               A --- B    feature/order-validation
              /
M --- D1 --- D2          main
```

Before merging, determine:

- Are both branches still compatible, or do conflicts exist?
- Did current tests run against a baseline compatible with `D2`?
- Did Bitbucket refresh the PR diff against the updated base?
- Did API/schema/migration edits in `D2` require adjusting `B`?
- Does team policy require syncing feature with `main` prior to merge or testing a separate merge-result build?

### 10.1. Safe Update Workflow for the Author

On your dedicated feature branch, per team rules:

```bash
git status
git fetch origin
git switch feature/order-validation
git merge origin/main
```

If conflicts occur, resolve carefully, run tests, complete the merge, and push within granted permissions:

```bash
git status
# After resolving all conflicts and running git add on affected files:
git merge --continue
git push origin feature/order-validation
```

Run these commands only when actively inside the matching merge state. If your team chooses rebase over merge, understand the resulting SHA changes and how to coordinate re-review. Reviewers must never edit or force-push the author's source branch merely to clear PR conflicts.

### 10.2. What Does the Reviewer Check After Syncing `main`?

1. Does the new commit purely merge `main`, or does it also alter business logic?
2. Were conflicts resolved soundly with regression tests?
3. Did conflict resolution pull unintended files/behaviors into the PR scope?
4. Do the latest tests/CI cover the revision required by merge policy?
5. Must the reviewer re-read code interacting with `main`'s new commits?

A merge commit from `main` does not automatically prove the feature remains business-compatible.

## 11. Recording a Traceable Re-Review

### 11.1. Reviewer Response Template

```markdown
## Re-review result
- PR: [internal PR link]
- Previously reviewed: [OLD_SHA or review timestamp/event]
- Current source HEAD: [NEW_SHA]
- Destination: [repository:branch, SHA if needed]

## New changes inspected
- [ ] Delta OLD_SHA → NEW_SHA
- [ ] Overall PR diff and affected areas
- [ ] Prior feedback/comments and added tests
- [ ] Out-of-scope edits, secrets, and CI/CD configs

## Testing evidence
- CI run for current commit: [link, actual status]
- Unit/integration/manual: [scope, actual outcome]
- Unverified gaps: [...]

## Conclusion
- [ ] Ready to approve per policy
- [ ] Needs further edits: [specific issue]
- [ ] Waiting on CI/owner decision: [unmet condition]
```

This template is only a note structure; **no checkbox may be treated as automatically checked**. On real PRs, replace placeholders with actual results; if a check was not performed, state so clearly rather than marking it pass.

### 11.2. Author Update Message Template

```markdown
Thanks for the previous feedback. Pushed commit [NEW_SHA].

Addressed:
- Comment 1: added quantity > 0 validation in OrderValidator.
- Comment 2: added unit tests for -1, 0, and 1.
- Comment 3: [needs alignment on API error code; unchanged for now].

New changes outside comments:
- [list if any; otherwise state none].

Checks:
- [command + actual observed result].
- Bitbucket Pipelines: [run attached to NEW_SHA, actual status].

Please re-check the validation changes and advise on the
API error code before this PR is considered ready to merge.
```

Good update messages focus on **concrete edits and remaining open conditions**, not merely "Done, please review."

### 11.3. Logging Blockers and Escalating Ownership

When a decision falls outside regular reviewer expertise—such as a data-altering migration or a runner with production permissions:

- State the risk and relevant code/config clearly.
- Tag the right owner through review tools or permitted internal channels.
- Record the decision and evidence required.
- Never mark tasks complete or grant broad permissions just to merge faster.

## 12. Post-Push Re-Review Checklist

### 12.1. Content Checklist

- [ ] Correct workspace, repository, source, and destination branches.
- [ ] Recorded previously reviewed old SHA/time and current new SHA.
- [ ] Inspected delta A → B or documented limitations if unavailable.
- [ ] Reviewed impacted areas across the overall PR diff.
- [ ] Added/deleted/renamed files stay within scope or are explained.
- [ ] Important comments/tasks verified in code and tests, not just resolved status.
- [ ] No regressions in logic, APIs, data, or error handling.
- [ ] No new secrets, overly broad permissions, or sensitive info in code/logs.

### 12.2. Evidence and Merge Checklist

- [ ] New tests cover positive, negative, and boundary cases suited to the change.
- [ ] Lint/build/integration/security scans checked per policy.
- [ ] CI run corresponds to the commit required by policy; status not confused with stale runs.
- [ ] Checked whether destination branch updates require re-running integration tests.
- [ ] Current merge checks, branch restrictions, and approvals verified.
- [ ] Reviewer has permissions, domain expertise, and inspected the exact version being approved.
- [ ] Remaining open decisions documented before merging.

### 12.3. DevOps-Specific Checklist

- [ ] `bitbucket-pipelines.yml`: triggers, steps, test/build/deploy match the intended branch?
- [ ] Webhooks: payload, filtering, retries, idempotency, and endpoints?
- [ ] Runners: labels, permissions, network environment, execution limits?
- [ ] Secrets/tokens/SSH keys: referenced only from secure stores without exposing values?
- [ ] Deployment: environment, feature flags, rollout, rollback/forward fix?
- [ ] Requires separate sign-off from CI/CD owner/Security/Service owner?

## 13. Real-World Scenario: A Feedback Round on checkout-api

### 13.1. Context

Checkout team owns private repo `acme-engineering/checkout-api`. PR `#84` from `feature/validate-quantity` into `main` aims to block invalid quantities before recording orders. Lan is reviewer; Binh is author.

**Round 1 (commit A):**

```typescript
export function validQuantity(q: number): boolean {
  return Number.isInteger(q);
}
```

Lan comments: "Negative values and 0 are still integers. Block these values and add unit tests to prevent regression."

**Round 2 (commit B):**

```typescript
export function validQuantity(q: number): boolean {
  return Number.isInteger(q) && q > 0;
}
```

Binh adds unit tests for `-1`, `0`, `1` and pushes. Binh replies "Fixed in commit B." Pipeline `#213` starts running.

### 13.2. Insufficient Re-Review

Lan sees the reply and a passing test for `1` on Binh's machine, then approves immediately without reading `B`. This misses:

- Do tests for `-1` and `0` actually exist and execute?
- Do other validator call sites still skip missing payloads or string values?
- Did Pipeline `#213` on `B` actually finish, or was only earlier run `#212` on `A` green?
- Did Binh modify any other files, such as `bitbucket-pipelines.yml` or release scripts?
- Did `main` receive new commits creating conflicts during review?

### 13.3. Verifiable Re-Review

Lan performs:

1. Records **A** (previously reviewed) and **B** (new source HEAD), confirming target branch is still `main`.
2. Inspects delta A → B: validator, unit tests, and all modified files.
3. Checks test expectations: `-1`/`0` rejected, `1` accepted; also inspects non-integer cases.
4. Reads overall diff, checking validator call sites and how API translates input errors.
5. Inspects pipeline `#213` attached to `B` and required steps; records **actual** status.
6. Checks remaining open comments, tasks, and other review requirements.
7. If sufficient, submits review/approval per permissions; if tests are missing or run is pending, states clear blockers.

### 13.4. Harder Variant: Out-of-Comment Edits

In push `B`, Binh also edits:

```yaml
# Illustrative CI configuration, not real deployment advice
pipelines:
  branches:
    main:
      - step:
          name: Unit tests
          script:
            - npm ci
            - npm test
```

If the pipeline previously held deployment conditions or PR rules, editing this config could overwrite critical steps; the reviewer must compare the **complete YAML file**, not just check YAML syntax validity. It may be necessary to split CI changes into a separate PR or invite the CI/CD owner to review before merging.

**Expected outcome:** Re-review confirms the quantity fix works, all extra edits are identified, CI on the new commit is checked, and operational risks are addressed. Needing another review round does not mean the workflow failed; it protects quality when change scope evolves.

## 14. Hands-on Exercise: Reviewing Two PR Revisions

**Lab context:** Bitbucket sandbox repository `devops-lab/order-api` has branch `main` and a test PR from `feature/input-check`. Learners have Read/Review access and push to the test branch only when permitted.

### Part A — Round 1 Setup

1. Author creates a small edit in the quantity validation function and opens a PR targeting `main`.
2. Reviewer records source HEAD `A`, review time, and files in the diff.
3. Reviewer leaves two comments: one requesting handling `quantity <= 0`, one requesting boundary tests.
4. Clearly define criteria to confirm each comment is addressed.

### Part B — Round 2 After Feedback

1. Author updates code, adds tests, and commits/pushes.
2. Reviewer confirms the new source HEAD `B` differs from `A`.
3. Use Bitbucket Files changed/Commits and Git commands from Section 4 to inspect A → B.
4. Build a table: **old comment → new change → test/evidence → status**.
5. Re-read affected regions in the overall PR diff.
6. Check pipeline/build for `B` if the sandbox repo has CI; otherwise note no CI verification available.

### Part C — Handling an Emergent Scenario

Pick one of two simulated scenarios:

- **Scenario 1:** Author includes an unrequested edit inside `bitbucket-pipelines.yml`.
- **Scenario 2:** Author rebases the feature branch, changing commit SHAs and marking older comments outdated.

Task: identify extra review steps, risks, who must coordinate, and missing evidence. Never force-push shared branches to stage a lab scenario.

### Part D — Final Conclusion

Write a conclusion at most one page long:

- Old SHA / New SHA and target branch.
- List of newly inspected changes.
- Which comments were satisfied and which remain open.
- Which CI/test run produced real results on the current revision.
- New risks, inspection limitations, and required sign-offs.
- Conclusion: **approve**, **request changes**, or **await evidence/owner**.

### Acceptance Criteria

| Criterion | Evidence |
| --- | --- |
| **Revision tracking** | Accurate Old SHA, New SHA, source/destination. |
| **Change comparison** | Includes delta A → B, changed files, and overall diff evaluation. |
| **Feedback resolution** | Comments linked to actual code/tests, not just "Done". |
| **CI evidence** | Run/tests tied to the reviewed revision or accurate note of gaps. |
| **Review decision** | Distinguishes replied comments, resolved tasks, approvals, and merge checks. |
| **Advanced risks** | Assesses rebase/force-push, updated destination, and CI/CD edits where applicable. |
| **Safety** | No exposed secrets, no bypassed branch restrictions, no production test merges. |

## 15. Common Mistakes and Fixes

| Mistake | Why it is dangerous | Correct practice |
| --- | --- | --- |
| "I already approved earlier, so no need to look again." | Source branch may have changed logic/tests. | Compare approval time against new SHA and review delta. |
| Only open comments and click Resolve | Task status does not prove code meets requirements. | Inspect code, tests, and related call paths. |
| Inspect only new commits without PR diff | Can miss interactions with older code. | Review A → B **and** impacted areas of the overall PR. |
| Rely on an earlier green build badge | Run may belong to a different SHA. | Verify run matching required revision/merge-result. |
| Ignore out-of-comment edits | Secrets/CI/configs could be modified in the same commit. | Inspect changed file list and diff for every new edit. |
| Equate new SHAs with new behavior changes | Rebase rewrites SHAs even when content stays identical. | Compare snapshots, commit ranges, and base properly. |
| Ignore updates on destination branch | PR may conflict or break against newly merged code. | Fetch and inspect diff/CI on the updated baseline. |
| Force-push yourself to tidy review history | Can lose commits and invalidate comments/approvals. | Follow branch rules; coordinate with the author. |
| Review from screenshots lacking SHAs | Cannot verify which snapshot was captured. | Record repo URL, branch, commit, and timestamp. |
| Skip pipeline/runner edits because "I only review code" | A single YAML line can trigger deployment or expose secrets. | Evaluate DevOps impact and invite authorized owners. |

## 16. Self-Check Questions

**1. Why identify old SHA and new SHA after an author pushes?**  
To know the previously reviewed version and the current version, enabling exact inspection of new changes rather than relying on a vague branch name.

**2. How does `git diff OLD_SHA NEW_SHA` differ from `git diff origin/main...HEAD`?**  
The first compares two source snapshots across two points in time; the second inspects changes from the merge base with `main` to current `HEAD`.

**3. Does a comment marked resolved prove the author fixed it properly?**  
No. The reviewer must verify the fix content, acceptance criteria, and matching tests.

**4. Why can a green pipeline still be insufficient to approve a new commit?**  
Because the green run may belong to an old SHA or omit required checks for the current PR.

**5. How does a rebase affect re-review?**  
Rebase assigns new SHAs to replayed commits; compare content before/after, identify genuine changes, and re-check comments/approvals as needed.

**6. If the old SHA is no longer accessible, should you claim you reviewed the full delta?**  
No. State the limitation clearly, re-review the entire current PR diff, and consult remaining history evidence if appropriate.

**7. Why check changes on the destination branch?**  
Because code newly merged into destination can break compatibility, introduce conflicts, or require re-running tests.

**8. If the author only added unit tests per feedback, should you still inspect related code?**  
Yes. Verify the tests genuinely assert the intended behavior without masking existing code bugs.

**9. Are default reviewers and post-push approvals handled identically across every Bitbucket repo?**  
Never assume so. Approval reset behavior and merge checks depend on configuration/features; reviewers remain accountable for inspecting new versions.

**10. Why can a PR modifying one line in `bitbucket-pipelines.yml` still be high risk?**  
Because one line can alter triggers, runner permissions, secret handling, or deployment targets. Have a CI/CD specialist review and verify in a safe environment.

**11. After addressing feedback, what should the author communicate?**  
New source SHA, fixed comments and how they were fixed, any changes outside comments, current test/CI results, limitations, and open questions.

**12. When can approval be finalized?**  
Once the reviewer has assessed the current revision, blocking issues are resolved, verification evidence matches the change scope, and relevant policy conditions are met.

## Summary

**Re-reviewing after feedback** is not checking whether the author clicked "Resolve." Reviewers must identify **before and after revisions** using commit SHAs, inspect **delta A → B**, verify comments and new tests, and audit impacted areas in the **overall PR diff**. When rebases, force-pushes, destination branch updates, or Pipelines/webhook/runner edits occur, expand inspection scope accordingly. Ultimately, approvals, merge checks, branch restrictions, and CI results must reflect **the exact revision proposed for merge**, not an earlier reviewed snapshot. This discipline gives Bitbucket teams traceable feedback, preserves code review rigor, and reduces release risk.
