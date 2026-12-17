# Tracking Open, Merged, and Declined Pull Request Statuses

> **Module:** `COLLABORATION_BITBUCKET` — collaborating on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, and code reviews; applying merge checks, Bitbucket Pipelines, webhooks, runners, and security to govern code changes and team releases.  
> **Chapter:** Pull request  
> **Scope:** **Bitbucket Cloud**. Illustrative examples use workspace `acme-engineering`, repository `checkout-api`, and destination branch `main`. UI labels and capabilities depend on permissions, repository configuration, service plans, and product updates.

## Learning Objectives

After this lesson, you will be able to:

1. Accurately explain the three primary pull request (PR) lifecycle statuses: **OPEN**, **MERGED**, and **DECLINED**.
2. Distinguish **PR status** from draft state, approvals, requested changes, unresolved tasks, builds, and deployments.
3. Search, filter, track, and record PRs by status in Bitbucket Cloud.
4. Evaluate conditions before merging; verify changes landed on the right branch post-merge.
5. Decline PRs with clear rationale, understand the effects of declining, and know how to open a new PR if work resumes.
6. Build tracking tables, reminder criteria, and safe reports using the UI or REST API.

## 1. A Pull Request Is a Decision-Making Process

When a developer creates branch `feature/COM-142-timeout` and pushes commits, the new code does not automatically enter `main`. A pull request is a **proposal to integrate changes** from a *source* branch into a *destination* branch while gathering diffs, discussions, reviewers, tasks, and CI data.

A PR may go through multiple revision rounds, but eventually owners must decide:

- **Keep open for continued review and refinement**.
- **Merge** because changes are accepted and satisfy policies.
- **Decline** because the changes should not be integrated in their current state.

```mermaid
flowchart TD
    A["Feature branch has commits"] --> B["Create pull request"]
    B --> O["OPEN: tracking / reviewing"]
    O --> R["Reviews, tasks, CI, bug fixes"]
    R --> O
    O --> D{"Decision?"}
    D -->|"Meets criteria & merge rights"| M["MERGED"]
    D -->|"Do not accept change in this PR"| X["DECLINED"]
    M --> V["Verify commit on target branch, continue release"]
    X --> H["Document reason; retain discussion history"]
    H --> N["Want to continue? Create new PR"]
    N --> O
```

**Core mindset:** PR status describes the **review/integration decision**, not production deployment status and not branch existence. A merged PR may still require separate deployment pipelines, acceptance testing, or rollback procedures.

## 2. Three Primary PR Statuses

Bitbucket Cloud uses API `state` values `OPEN`, `MERGED`, and `DECLINED`. In the UI, these statuses typically render as **Open**, **Merged**, and **Declined**.

| Status | Meaning | Continues Review / Updates on Push? | Next Action |
| --- | --- | --- | --- |
| **OPEN** | PR is active; changes have not yet been merged or declined | Source branch can be updated; reviews, comments, tasks, and CI continue | Assign reviewers, read diff, resolve tasks/builds/conflicts; merge or decline when decided |
| **MERGED** | Bitbucket merged the PR into destination via the chosen strategy | PR lifecycle closed by merge; retained for history traceability | Verify target commits/content, close tickets, monitor release pipelines, consider branch cleanup |
| **DECLINED** | An authorized user decided not to merge this PR | History can be read/commented on, but newly pushed commits **no longer update the declined PR** | Record rationale; if changes are still needed, create a **new PR** from an appropriate branch |

### State Transitions

```text
OPEN  ──merge succeeds──▶ MERGED
OPEN  ──decline─────────▶ DECLINED

DECLINED ──no reopen action──▶ (create new PR if needed)
MERGED   ──no return to OPEN─▶ (revert via new change/PR if needed)
```

According to Bitbucket Cloud documentation, **declining a PR cannot be undone with a Reopen button**; continuing review on the same branch requires creating a new PR. Declining does not delete source or destination branches and preserves comments/tasks. Once a PR is merged, you cannot simply "unmerge" it; rolling back typically means creating a revert commit or separate revert PR. <https://support.atlassian.com/bitbucket-cloud/docs/decline-a-pull-request/>

**Do not confuse DECLINED with a reviewer choosing "Request changes."** A reviewer requesting edits only reflects **review status**; the PR remains OPEN. Decline is the decision ending that PR's lifecycle.

### Which Status Is Draft?

Bitbucket Cloud supports **draft pull requests** so authors can share work in progress before it is ready to merge.

- A PR can be flagged **Draft**; the `draft` attribute is separate from the `state` field in PR data.
- Drafts may be hidden from the standard PR list by default; on the Pull requests page, enable the **Draft** filter to view them.
- Reviewers can still review/comment/approve drafts; **drafts are ineligible to merge** until the author selects **Ready for review**.
- Marking Ready for review keeps the exact same PR—it neither creates a new PR nor flips state to `MERGED`.

Therefore, in reports separate **state = OPEN** from **draft = true/false**, rather than treating Draft as a final outcome alongside MERGED or DECLINED. See [Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/).

## 3. Reading Signals Correctly on the PR Page

Before concluding a PR is stalled or finished, open the PR details and check full context.

| Information Group | Field or Area to Check | Question |
| --- | --- | --- |
| **Identity** | PR ID, title, author, PR URL | Which PR is this and what issue does it address? |
| **Scope** | Source repository/branch; destination repository/branch | Where are changes proposed to merge? Is it a fork? |
| **Lifecycle** | `OPEN` / `MERGED` / `DECLINED`, updated timestamp | Does the PR still require action? |
| **Reviewers** | Reviewers; Approve, Changes requested, or equivalent status | Who must inspect, and who is waiting on fixes? |
| **Tasks/Comments** | File/line remarks; unresolved tasks | Are there mandatory fixes still open? |
| **Diff/Commits** | Files changed, commits, latest commit | Which code revision does the review reflect? |
| **CI** | Build status / Bitbucket Pipelines or integrated CI | Did the build on the latest commit succeed? |
| **Merge** | Merge checks, merge permissions, conflicts, merge strategy | Are integration criteria met? |
| **Post-merge evidence** | Merge commit/target commit, merger, release state | Where were changes integrated and deployed? |

### Two Independent Axes Often Confused

**Axis 1 — Lifecycle State:** OPEN / MERGED / DECLINED.

**Axis 2 — Progress State of an OPEN PR:** draft, awaiting review, approved, changes requested, unresolved tasks, build running/failing, conflict, or ready to merge.

For instance, a single PR can simultaneously hold:

```text
PR #82
state: OPEN
draft: false
source: feature/COM-142-timeout
destination: main
review: 1/2 approvals
tasks: 2 unresolved
latest build: FAILED
merge conflict: none
action: author fixes tests, resolves tasks, and requests re-review
```

A single `OPEN` value cannot convey that progress. Conversely, a `MERGED` PR can have a failing production deployment build: those statuses belong to separate stages.

## 4. Filtering PRs by Status in the Bitbucket Cloud UI

### 4.1. From the Repository

1. Sign in to Bitbucket Cloud and verify the right workspace and repository, e.g., `acme-engineering/checkout-api`.
2. In the sidebar, open **Pull requests**.
3. Use the **Status** / **Filter by** selector (labels may vary by version) to pick **Open**, **Merged**, or **Declined**.
4. To inspect PRs not yet ready for review, enable **Draft** in the filter.
5. Use available filters for author, reviewer, branch, or time if provided, then open individual PRs.
6. Check ID, title, author, source/destination, and updated timestamp; **open details** to see reviewers, tasks, builds, and merge checks.

To locate rejected PRs, Atlassian documentation specifies going to **Pull requests → Filter by → Declined**. Never assume a PR disappearing from the Open list was merged; it may have been declined or hidden by a filter. <https://support.atlassian.com/bitbucket-cloud/docs/decline-a-pull-request/>

### 4.2. From Your Work and Notifications

Reviewers can monitor assigned reviews under **Pull requests to review** on **Your work**. Email/app notifications can alert when a PR is created, updated by the author, commented on, approved, or merged. However:

- Turning off or missing notifications **does not make the PR go away**.
- A reviewer seeing a notification does not prove they reviewed the latest commit.
- Teams should maintain an inventory table and periodic reminders rather than relying solely on individual inboxes.

### 4.3. Example List

| PR | Status | Actual Signals | Who Needs to Act? |
| --- | --- | --- | --- |
| #81 — Add timeout for payment gateway | OPEN | 1/2 approvals, green build | Remaining reviewer |
| #82 — Refactor order table schema | OPEN, Draft | Not ready for formal review | Author completes work and clicks Ready for review |
| #75 — Fix order status handling | MERGED | In `main`, staging deploy running | Release owner/QA verifies |
| #69 — Experiment checkout caching | DECLINED | Alternative design chosen | Author updates ticket, cleans branch per policy |
| #65 — Add input validation | OPEN | Unresolved tasks, red build | Author fixes and reviewers re-evaluate |

The table above is **hypothetical study data**, not the real state of any repository.

## 5. Tracking OPEN PRs

An OPEN PR is neither "done" nor "broken"; identify the **next step** and **responsible owner**.

### Per-PR Check Routine

1. **Correct source/destination?** A PR from `feature/COM-142-timeout` should target `main` if that is the team's integration branch.
2. **Complete context?** Are title, ticket, purpose, acceptance criteria, tests, and risks documented?
3. **Appropriate reviewers?** Do assigned reviewers have repository access and domain expertise?
4. **Latest revision reviewed?** When the author pushes new commits, inspect the updated diff and whether approvals reset per policy.
5. **Tasks and Changes requested?** Conversational comments do not automatically resolve tasks; requested edits must be addressed and verified.
6. **Build status on latest commit?** Inspect Bitbucket Pipelines or integrated build statuses, distinguishing `SUCCESSFUL`, `FAILED`, and `INPROGRESS`.
7. **Merge conflicts or behind branch?** Check mergeability notices; sync branches appropriately, resolve conflicts, and re-test.
8. **Mandatory merge checks?** Inspect checklist and protected branch rules; do not rely on the Merge button being clickable if your service plan only warns.
9. **Assign next action:** who fixes, who reviews, when to re-check, and what the blocker is.

### Reviewer Approval Is Not MERGED

A reviewer clicking **Approve** only indicates they signed off from a review perspective. The PR stays **OPEN** until a merge succeeds. Similarly, a reviewer choosing **Request changes** does not turn the PR into `DECLINED`.

In Bitbucket Cloud, **merge checks** can evaluate minimum approvals, approvals from default reviewers, requested changes, unresolved tasks, builds on the last commit, and commit lag behind destination. **Hard merge blocking** when checks fail depends on policy and service plan, such as Premium features. Never design processes assuming every check blocks merges on all plans. See [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).

### Effective Follow-Up Comment Template

```text
PR #81 is currently OPEN:
- Source → destination: feature/COM-142-timeout → main
- Unmet: 1 approval remaining, 1 task awaiting response
- Build on latest commit: SUCCESSFUL
- Next actions: second reviewer to inspect retry/timeout edits;
  author to update timeout test description
- Re-check: team's next review sync
```

Instead of urging "merge now," cite concrete evidence and requirements. Avoid posting tokens, sensitive payloads, user data, or production secrets in comments.

## 6. When Does OPEN Transition to MERGED?

**Merging** is the decision to integrate source code into destination; never rely solely on approval counts or a single green build.

### Pre-Merge Checklist

| Check | Criterion |
| --- | --- |
| Source/destination | Exact repository and branch; no upstream/fork or release branch mix-up |
| Change content | Diff matches ticket, free of secrets, out-of-scope edits explained |
| Review | Meets policy reviewer/approval requirements; no critical open change requests |
| Tasks | All mandatory tasks resolved per merge checks |
| CI | Builds/tests on latest commit meet requirements; results reproducible |
| Mergeability | No unresolved conflicts; branch complies with restrictions |
| Permissions | Merger holds appropriate Write/Admin rights and permission on target branch |
| Release | Notes on migrations, feature flags, rollback, or deploy steps if change carries risk |

### Merging in Bitbucket

1. Open the **OPEN** PR.
2. Inspect checklist, commits/diff, and build status; resolve unmet checks.
3. Select **Merge** when authorized and ready.
4. Pick a **merge strategy** permitted by the repository: merge commit, fast-forward, or squash, per policy.
5. Check the commit message and the **Close source branch** option if source/destination share the same repo, the branch is short-lived and unneeded, and deletion is allowed.
6. Confirm **Merge**, then reload the PR and confirm status reads **MERGED**.

Other PRs whose commit contents are completely contained within the newly merged branch may also be marked merged by Bitbucket; therefore, when reporting, inspect individual PRs rather than assuming every PR underwent a separate Merge button click. <https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/>

### Why Merge Strategy Affects Post-Merge Verification

| Strategy | History Characteristics | Verification Method |
| --- | --- | --- |
| **Merge commit** | Preserves source commits and typically creates a merge commit on destination | Inspect merge commit and commit graph on destination |
| **Fast-forward** | Moves destination branch tip to the new commit if history permits | Inspect tip commit and destination history |
| **Squash** | Combines changes into a new commit without necessarily preserving original SHAs | Inspect squash commit, diff, and contents on destination |

**Never rely on `git branch --merged` as sole proof** with squash, cherry-pick, or rebase strategies, because commit ancestry may not reflect that the patch was integrated.

### What to Monitor After Merge?

- Confirm PR displays `MERGED` and the exact destination branch.
- Verify the change's commit appears on the target branch per chosen strategy.
- Monitor post-merge pipelines: staging or production build/test/deploy pipelines may trigger independently.
- Update tickets, release notes, or release schedules if required by the team.
- Confirm whether the source branch can be deleted or must be retained per release/hotfix lifecycle.
- If a defect surfaces, evaluate **revert** or fix-forward via new changes; never manually tamper with old PR statuses.

Bitbucket Cloud offers a **Revert pull request** workflow that creates a branch with a reversal commit and opens a new PR in supported cases. UI revert support has limits depending on merge strategy, notably with certain fast-forward/squash histories; if an error occurs, handle via Git and standard review rather than claiming every merged PR can be reverted with one click. <https://support.atlassian.com/bitbucket-cloud/kb/unable-to-revert-pull-request-in-bitbucket-cloud/>

## 7. When and How to DECLINE a Pull Request?

**Decline** applies when the team decides **not to integrate this PR's changes in their current state**. It is not a button for signaling minor reviewer disagreements.

### Situations That May Warrant Declining

- Business requirement/ticket was canceled or deprioritized.
- Solution was superseded by another PR or an alternative design.
- PR targeted the wrong source/destination or was duplicated and needs replacement.
- Branch changes are no longer viable; author and owner agree not to proceed.
- Change must be broken up or re-implemented from scratch to satisfy test or security standards.

**Do not decline solely because:** approvals are missing, build is red, merge conflicts exist, tasks remain, or a reviewer requested changes. Those normally require updating the OPEN PR unless the team deliberately decides to abandon the proposal.

### Declining in Bitbucket Cloud

1. Open the PR and verify it is the one to close.
2. Coordinate with the author/owner if active work or a release is involved.
3. Document a concise rationale in a comment/description or reason field if provided; point to the ticket or replacement PR.
4. From the PR's **More options (…)** menu, select **Decline** (location may vary in newer UIs).
5. Confirm the action and verify status transitions to **DECLINED**.
6. Open the **Declined** filter to locate the PR and verify comments/tasks remain intact.

Per current Atlassian documentation, **the PR author or a reviewer** can decline. Organizational permissions and policies may restrict this in specific cases; never test declining live PRs without authorization. <https://support.atlassian.com/bitbucket-cloud/docs/decline-a-pull-request/>

### Crucial Consequences

- **There is no Reopen action for a DECLINED PR** in Bitbucket Cloud per Atlassian guidance.
- **Source and destination branches are untouched** merely by declining.
- **Comments and tasks are preserved** for decision history reference.
- Users can continue commenting on a declined PR, yet **new commits pushed to the source branch will not update the declined PR**.
- If the team resumes changes from that branch, create a **new PR** and link back to the old PR to preserve context.
- Deleting the source branch after declining is a **separate branch cleanup decision**, never automatic, and should not happen if commits still need handoff.

### Decline Rationale Template

```text
Decline PR #69 — checkout cache experiment.

Reason: After load testing, the team agreed to move caching to the
gateway layer; the approach in PR #69 will not go into main.

Scope: Declining this PR proposal only; source branch retained.
Follow-up: Ticket COM-180 records the decision; a replacement PR will
be opened from a new branch once the design is approved.

Confirmed: Author and tech lead aligned.
```

A clear rationale helps others understand **why the PR was not merged**, avoiding confusion with unread reviews or neglected CI.

## 8. How to Return from DECLINED to Active Development?

**Never treat the old declined PR as active.** If the requirement returns, follow this workflow:

1. Review the decline rationale, comments, and tasks on the old PR.
2. Confirm the ticket is still needed and assigned to an owner.
3. Check if the source branch still exists; if deleted, recover needed commits/work per permissions and policy.
4. Update the branch against the current destination, revise code, and run tests.
5. Create a **new pull request** from the appropriate branch.
6. Describe the new PR with a link to the old declined PR; assign reviewers and run merge checks fresh.

```mermaid
flowchart LR
    OLD["PR #69 DECLINED"] --> REVIEW["Inspect reason and decision"]
    REVIEW --> NEED{"Requirement still needed?"}
    NEED -- "No" --> END["Keep history; clean branch per policy"]
    NEED -- "Yes" --> NEWBR["Continue branch or create new branch"]
    NEWBR --> TEST["Update code, refresh tests"]
    TEST --> NEWPR["Create new PR; link PR #69"]
    NEWPR --> OPEN["OPEN: review again"]
```

Creating a new PR **does not carry over approvals** from the declined PR, nor does old CI suffice. Reviewers must inspect the current code state.

## 9. Team Reporting and Status Tracking

If a team asks weekly only "How many PRs are open?", they miss PRs waiting on reviews, CI, drafts, or declined PRs caused by process errors. Track both **outcomes** and **bottlenecks**.

### Recommended Tracking Table

| Field | Example | Why Needed? |
| --- | --- | --- |
| Repository/PR | `checkout-api#81` | Prevents cross-repository ID confusion |
| Author/owner | Developer A | Person responsible for next action |
| Source → destination | `feature/COM-142 → main` | Confirms integration scope |
| State | OPEN | Primary lifecycle stage |
| Draft/Ready | Ready for review | Shows whether reviewers can sign off |
| Reviewers | 1/2 approved | Review progress point |
| Tasks | 1 unresolved | Remaining work items |
| Latest build | FAILED / INPROGRESS / SUCCESSFUL | CI on current commit |
| Mergeability | Conflict or unmet merge checks | Reason not yet merged |
| Updated | PR last updated timestamp | Helps spot candidates needing follow-up |
| Next action | Developer fixing retry tests | Concrete next step, not just counts |
| Outcome | MERGED/DECLINED + decision link | Closure evidence and audit trail |

**Use updated timestamps carefully:** `updated_on` does not equal when the author last wrote code. Comments and metadata edits also bump the PR timestamp. When defining SLAs, specify the exact starting point: PR creation, Ready for review, reviewer assignment, last commit, or last reviewer reply.

### Suggested Daily Operational Routine

- **Start of day/sprint:** review OPEN PRs needing reviewers; separate unfinished Draft PRs from blocked PRs.
- **During review:** update comments/tasks and watch latest builds after each push.
- **After merge:** confirm PR MERGED, post-merge pipeline, ticket status, and source branch cleanup per policy.
- **After decline:** document reason, link replacement PR/ticket, and decide remaining branch lifecycle.
- **Periodically:** triage long-lived OPEN PRs by owner and blocker; avoid auto-declining solely based on age.

Reminder thresholds can follow **internal conventions**, e.g., pinging reviewers if a PR awaits review past two business days. This is a workflow suggestion, **not a Bitbucket default**.

### Suggested Metrics

| Metric | Useful Interpretation | Misinterpretation to Avoid |
| --- | --- | --- |
| OPEN PR count | Work volume currently in review pipeline | Not all open PRs are stalled |
| OPEN PRs awaiting review | Reviewer capacity bottleneck | Do not blame individuals without context |
| OPEN PRs with build failures | Work needing CI/test support | Red build does not always mean code bug |
| MERGED PRs per period | Number of integrated proposals | Does not measure quality or deployment alone |
| DECLINED PRs with rationale | Traceability of non-integrated decisions | High decline rate alone does not prove poor team skill |
| Time from Ready to decision | Review cycle latency | Separate weekends, blockers, and priority shifts |

Use metrics strictly to detect process bottlenecks and support the team, never as context-free individual productivity scores.

## 10. Querying Status via REST API (Advanced)

Bitbucket Cloud exposes a REST API to retrieve PRs per repository. This suits reporting or dashboards and is unnecessary for newcomers using only the UI.

**List endpoint:**

```http
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests
```

By default the API returns **OPEN PRs**. To query other states, pass the `state` query parameter; multiple states can be fetched by **repeating `state`**:

```text
# Each URL illustrates a query; no real tokens in documentation
https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api/pullrequests?state=OPEN

https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api/pullrequests?state=MERGED

https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api/pullrequests?state=DECLINED

https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api/pullrequests?state=OPEN&state=MERGED
```

Example using cURL to read MERGED PRs (placeholder token; **never** commit real credentials into docs/repositories):

```bash
curl --request GET \
  --url 'https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api/pullrequests?state=MERGED' \
  --header 'Accept: application/json' \
  --header 'Authorization: Bearer <EXAMPLE_READ_ONLY_TOKEN>'
```

A real token requires an appropriate **pull request read scope**, e.g., `read:pullrequest:bitbucket` for current scoped API tokens. Token issuance, auth methods, and enterprise rules may differ; never hard-code tokens into scripts, docs, shell history, or build logs. Use an approved secret manager/secure channel when implementing automation.

An **abbreviated illustrative response**, not live data:

```json
{
  "pagelen": 10,
  "values": [
    {
      "id": 75,
      "title": "COM-155: Fix order status",
      "state": "MERGED",
      "draft": false,
      "created_on": "2026-11-20T09:00:00+00:00",
      "updated_on": "2026-11-21T10:30:00+00:00",
      "source": {"branch": {"name": "fix/COM-155-order-status"}},
      "destination": {"branch": {"name": "main"}}
    }
  ]
}
```

**Pagination note:** `values` holds **one page**; follow the `next` link returned by the API to retrieve all PRs rather than guessing page numbers. The `size` field may not always appear. The API also supports `q` filtering and `sort` ordering, which must be properly URL-encoded.

Corresponding webhook events are named **`pullrequest:created`**, **`pullrequest:updated`**, **`pullrequest:fulfilled`** (merge), and **`pullrequest:rejected`** (decline). API/webhook event names do not always match UI status labels verbatim. Webhook consumers must verify the sender and handle duplicate, delayed, or dropped events; for accurate reports, **reconcile current status via the API** instead of treating a lone webhook as eternal truth.

Official docs: [Bitbucket Cloud REST API — Pull requests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) and [Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/).

## 11. Status Misunderstandings and How to Handle Them

| Symptom | Correct Interpretation | Action |
| --- | --- | --- |
| PR missing from Open list | May be MERGED, DECLINED, or Draft hidden | Check status and Draft filters |
| Reviewer Approved, yet PR remains OPEN | Approval is review state, not merge | Verify merge checks/permissions, click Merge when ready |
| Reviewer selected Changes requested | PR remains OPEN, needs author fixes | Record clear tasks, push commits, re-review |
| Green build, yet Merge blocked | Missing approvals, open tasks, conflicts, or branch restrictions | Inspect merge checklist and latest commit |
| Red build, yet Merge clickable | Check may only warn on current plan/config | Follow team policy; do not ignore failures just because button works |
| PR MERGED, yet source branch remains | Close source branch option unused or branch retained | Review lifecycle and clean branch per workflow |
| PR MERGED, yet feature missing in production | Merge differs from deployment; pipeline may not have run/finished | Inspect pipelines and release status |
| PR DECLINED, yet source branch remains | Decline does not delete Git branches | Hand off/inspect commits, then clean branch separately if fitting |
| Cannot Reopen DECLINED PR | Bitbucket Cloud does not support reopening declined PRs | Open a new PR from suitable branch, link old PR |
| Pushed commits, yet DECLINED PR unchanged | Declined PR stops tracking new commits | Create a new PR instead of reusing the old one |
| New PR does not inherit old approvals | Separate PR, diff/commits may differ | Re-review and re-verify CI |
| PR shows empty diff or branch integrated via squash | Git commit graph and content may not align one-to-one | Check PR history, target commits/patches |
| API returns only OPEN PRs | Default behavior of list endpoint | Pass `state=MERGED`/`DECLINED` and paginate properly |
| PR #75 in repo A vs. #75 in repo B | PR IDs are scoped per repository | Always include workspace/repo with PR ID in reports |

## 12. Real-World Scenario: Tracking Four PRs in a Sprint

**Context:** The Commerce team manages `checkout-api`. At sprint end, the tech lead reviews:

| PR | Current State | Suggested Decision |
| --- | --- | --- |
| #81 — Payment timeout | OPEN, build passes, 1 approval left | Keep OPEN, nudge remaining reviewer |
| #82 — Order table update | OPEN, Draft, tests incomplete | Keep Draft, author finishes migration/tests |
| #75 — Order status fix | MERGED, staging running | Verify staging, monitor release, then clean source |
| #69 — Old checkout cache | DECLINED, new architectural decision | Preserve history and ticket link, do not reopen |

### Handling Sequence

**PR #81:** open PR, verify diff and build on latest commit. Do not merge while review policies are unmet. Clearly identify the remaining reviewer and review time.

**PR #82:** author is not ready so it stays Draft. Do not mix it into Ready PRs awaiting reviewers; once tests pass, click Ready for review and notify reviewers.

**PR #75:** verify destination branch/commit and merge strategy; update ticket and staging status. PR remains MERGED even before production deploys.

**PR #69:** read decline rationale and ensure the new solution has an owner. If caching is revisited later, open a new PR; do not expect #69 to reopen.

### Sample Review Minutes

```text
Repository: acme-engineering/checkout-api
Review Period: Commerce Sprint 24

OPEN (Ready): #81 — awaiting 1 reviewer; build passing.
OPEN (Draft): #82 — author completing migration and tests.
MERGED: #75 — code in main; staging awaits QA sign-off.
DECLINED: #69 — design changed; ticket link preserved.

Action Items:
- Developer A: update #81 tests/description if requested in review.
- Reviewer B: finish #81 review.
- Developer C: mark #82 Ready once CI and migration pass.
- QA/Release owner: verify #75 on staging.
- Tech lead: log #69 decision on the ticket.
```

Tracking tables should include a **snapshot timestamp**, as PRs can change right after the review meeting.

## 13. Graded Practice Exercise

Practice on a **sandbox repository** or repository where you hold permission; never merge or decline colleagues' live PRs outside authorized scope.

### Tasks

1. Create branch `feature/TRAIN-201-readme`, edit a README paragraph, and open a PR into a practice target branch (such as `main`).
2. Record PR ID, source/destination, author, reviewers, `OPEN` status, Draft/Ready state, and build status.
3. Have a reviewer comment, create a task, or approve per policy; explain why the PR remains OPEN.
4. Satisfy requirements and merge if permitted; record `MERGED` status, merge strategy, and destination commit.
5. Create a second PR `experiment/TRAIN-202-cache`. With owner agreement, document a reason and decline it; verify `DECLINED` status and that the source branch remains intact.
6. To resume the experiment, create a **new** PR from the appropriate branch and link back to the declined PR.
7. Use Open/Merged/Declined/Draft filters to locate each PR. If API access is available, try GETting each `state` using the example without embedding real tokens in docs.
8. Submit a PR inventory table explaining differences among PR state, review, CI, and deployment.

### Pass Criteria Table

| Criterion | Expected Evidence |
| --- | --- |
| Accurate PR state | Open/Merged/Declined match action history |
| Distinguishes Draft/Ready | Never treats Draft as a final merge state |
| Tracks review & CI | Records approvals, tasks, and build on latest commit |
| Safe merge | Right destination, policies met, commit/content verified |
| Proper decline | Rationale documented, old PR not reopened, source branch intact |
| Resumes work | New PR links old declined PR |
| Actionable report | Lists owner, next action, review cycle, and blocker |
| Security | No tokens, secrets, or private repo data exposed improperly |

### Self-Check Questions

1. Can an `OPEN` PR already have a reviewer's Approval? Why?
2. Is `Draft` an API `state` value alongside MERGED and DECLINED?
3. For what reasons might a PR with a green build still not be mergeable?
4. Does a `MERGED` PR guarantee the application is released in production?
5. What happens to branches and comments when a PR is declined?
6. Why can you not simply click Reopen on a `DECLINED` PR in Bitbucket Cloud?
7. If a PR is declined and the author pushes new commits to the source branch, does the old PR update?
8. Which query parameter is needed to retrieve MERGED PRs via the API?
9. Why should reports include the repository alongside the PR ID?
10. When merge checks only warn, who bears responsibility for enforcing review rules?

## 14. Official References

- [Atlassian — Create a pull request to merge your change](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-to-merge-your-change/): creating PRs and setting review context.
- [Atlassian — Review a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-a-pull-request/): reviewers, approvals, comments, and declining.
- [Atlassian — Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/): Draft/Ready for review, Draft filter, and mergeability.
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/): merge dialog, merge strategies, checklists, and source branches.
- [Atlassian — Decline a pull request](https://support.atlassian.com/bitbucket-cloud/docs/decline-a-pull-request/): decline rights, effects, and inability to reopen.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): reviews, tasks, builds, and service plan limits.
- [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/): CI/build status per commit and PR.
- [Atlassian — Unable to revert pull request in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/unable-to-revert-pull-request-in-bitbucket-cloud/): revert limitations by merge strategy.
- [Atlassian Developer — Bitbucket Cloud REST API: Pull requests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/): `state` field, list queries, pagination, and token scopes.
- [Atlassian — Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): webhook events for PR created/updated/fulfilled/rejected.

> **Takeaway:** **OPEN** means the PR is still under decision; **MERGED** confirms Bitbucket integrated changes into the destination branch; **DECLINED** terminates that PR without deleting branches and cannot be reopened. When tracking, always pair status with review, CI, destination, owner, and next action—PR status alone never tells the full story of quality or release progress.
