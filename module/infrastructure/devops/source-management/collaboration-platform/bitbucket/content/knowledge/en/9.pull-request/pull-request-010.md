# Searching, Filtering, and Managing the Pull Request List

## 1. Objectives and Context

When a team maintains multiple repositories in Bitbucket Cloud, the **pull request (PR)** list can mix work awaiting review, PRs being revised from feedback, urgent hotfixes, drafts, merged changes, and declined proposals. Opening every PR to read manually wastes time, especially when a lead needs to answer: **Which PRs need attention now, who is waiting on feedback, what is blocked, and which changes were merged for the release?**

This lesson belongs to the **Pull request** chapter of the Bitbucket collaboration module. It focuses on **finding the right PR, narrowing the list, evaluating status, and coordinating next steps**, without delving into writing code, authoring pipelines, or configuring permissions from scratch.

After this lesson, you will be able to:

- Open the right repository PR list page and your personal review queue page.
- Distinguish **Open, Merged, Declined** from the **Draft** property; know how to reveal drafts often hidden from the default list.
- Locate a PR by **repository, title, issue key, PR number, source/destination branch, author, or reviewer** using appropriate methods.
- Use UI filters and sorting; recognize when to switch to the Bitbucket Cloud REST API for structured filtering.
- Triage open PRs by priority, PR age, review progress, comments/tasks, build status, merge checks, and conflicts.
- Coordinate reviewers, update descriptions/branches, mark drafts, or handle stale PRs without bypassing permissions and security workflows.
- Build an evidence-backed PR tracking sheet and track simple team review metrics.

> **Scope:** This lesson uses **Bitbucket Cloud** at https://bitbucket.org. UI details may vary by updates and account permissions; verify exact filter fields on a given page in your actual workspace. Workspace, repository, and PR names below are **hypothetical examples**.

## 2. Concepts to Distinguish Before Filtering

### 2.1. A PR Is a Change Proposal, Not a Branch

A PR holds metadata on **source repository/branch**, **destination repository/branch**, title, description, author, reviewers, commits, diff, and review activity. One branch can be tied to multiple PRs targeting different destinations; branch names are not synonymous with PR numbers.

| Field | Meaning | Example |
| --- | --- | --- |
| Workspace / repository | Codebase containing the PR list you are viewing. | `engineering-demo/checkout-api` |
| PR ID | PR identifier number **within the repository**. | `#42` |
| Title | Brief summary of the change goal. | `fix: prevent duplicate payment (PAY-218)` |
| Author | Person who created the PR. | Member responsible for the feature. |
| Reviewers | People added to inspect the code. | One or more maintainers. |
| Source | Branch holding the proposed changes. | `fix/PAY-218-duplicate-payment` |
| Destination | Branch that will receive changes upon merge. | `main` or `develop` |
| Updated | Timestamp of most recent PR update; **not necessarily** the latest commit time. | Used to float recently active PRs to the top. |
| State / Draft | Lifecycle state and review-readiness attribute. | `OPEN`, `MERGED`, `DECLINED`; `draft=true` |

**Attention:** `#42` in `checkout-api` and `#42` in `catalog-api` are **two completely different PRs**. When sharing links or compiling summary sheets, always write **workspace/repo/#ID** to avoid confusion.

### 2.2. Lifecycle Status vs. Readiness Level

| Status | Practical Meaning | Common Action |
| --- | --- | --- |
| **Open** | PR has not been merged or declined; still under review. | Review, reply to comments, revise code, check builds and merge conditions. |
| **Draft** | PR is marked work-in-progress, **not ready to merge**. Separate attribute/display; never equate with `DECLINED`. | Keep preparing; click **Ready for review** when criteria are met. |
| **Merged** | PR changes were integrated via a recorded merge action. | Check destination branch, commit history, source branch deletion, and release. |
| **Declined** | Proposal closed without merging. | Record rejection rationale, link replacement PR if any; do not count as released. |

In the UI, a draft PR remains part of **incomplete** work yet may be **hidden from the default list**. Per Atlassian draft PR docs, view them via **Pull requests → Status filter → Draft**. Never mistake a hidden PR on screen for a deleted PR.

~~~
Normal Open PR ─────────→ Review ──→ Checks Pass ──→ Merged
       │                     │
       │                     └────→ Declined if discontinued
       ↓
     Draft ─────────────→ Mark as ready ─────────→ Review
~~~

Arrows depict common journeys, though not every transition applies to every permission/situation. Draft PRs can undergo preliminary review, yet **cannot be merged until marked Ready for review**. All other merge conditions continue to apply.

Source: [Atlassian — Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/).

## 3. Three Common Places to Find Pull Requests

### 3.1. Repository PR List

For someone working inside a single repo, this is the starting point:

1. Sign in to Bitbucket Cloud with an authorized account.
2. Open the right **workspace → repository**, e.g., `engineering-demo/checkout-api`.
3. Select **Pull requests** in the repository navigation bar.
4. Check the **Status** filter: first view Open PRs; then select Draft, Merged, or Declined when inspecting history.
5. Use whichever search/filter/sort fields **the current UI provides**; open the PR to inspect details and verify.

For example, to find a timeout-fix PR in `checkout-api`, start in the **right repo**, pick the matching status, and search for `timeout`, key `PAY-218`, branch `hotfix/PAY-218-timeout`, or the PR number from a notification, depending on what the search bar supports.

**Do not assume** every Bitbucket screen shares identical Author/Reviewer/Branch filters. UIs evolve or render filters differently; when detailed filters are unavailable, use the REST API or a verified tracking sheet.

### 3.2. Your Review Work Queue

Atlassian guides reviewers to inspect **Pull requests to review** on the **Your work** dashboard. Here you focus on PRs where you have been asked to review.

- Open **Your work → Pull requests to review** (menu labels may vary).
- Check pending review requests, update timestamps, and associated repositories.
- Open a specific PR and review **Overview**, **Files changed**, **Commits**, build/status, and Tasks.
- If you were added as a reviewer yet do not see the PR, check Draft status, repo permissions, signed-in account, and review invitation notifications.

You can also browse the **Pull requests** page of workspace repositories to help teammates review PRs where you were **not yet added as a reviewer**. Viewing PRs does not grant permission to merge into protected branches.

Source: [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/).

### 3.3. Direct Links, Notifications, or Jira

A PR URL typically follows:

~~~text
https://bitbucket.org/<workspace>/<repository>/pull-requests/<id>
~~~

Hypothetical example:

~~~text
https://bitbucket.org/engineering-demo/checkout-api/pull-requests/42
~~~

When opening links from email, chat, or Jira, verify **workspace, repo, PR ID, and source/destination** before taking action. If the page fails to open, check your signed-in account and repo permissions; the PR may exist while the link recipient lacks view rights.

**Global Search ≠ PR List Search:** The top **Search Bitbucket** bar is documented by Atlassian for searching **files/repositories/code**, centering on source code. Never assume typing a PR title there replaces repository PR filtering. Use the Pull requests page, PR URL, review notifications, or the API suited to your goal.

Source: [Atlassian — Search in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/search-in-bitbucket-cloud/).

## 4. Workflow to Search, Filter, and Sort the PR List in the UI

Suppose a repository has several PRs:

| PR | Title | State | Target / Purpose |
| --- | --- | --- | --- |
| `#41` | `feat: add discount UI (APP-301)` | Open | Awaiting review into `develop`. |
| `#42` | `fix: prevent duplicate payment (PAY-218)` | Open | High-priority hotfix into `main`. |
| `#43` | `docs: update onboarding` | Draft | Not yet ready for formal review. |
| `#39` | `chore: dependency cleanup` | Merged | Inspect change history. |
| `#37` | `feat: replace payment API` | Declined | Reference closure rationale. |

This is **illustrative data** and does not assert real PRs exist.

### Step 1 — Select the Right Scope

Open the target repository. Across multi-repo systems, save exact workspace/repo slugs and bookmark them properly. Avoid filtering inside `catalog-api` when the issue lives in `checkout-api`; PR IDs and branch names frequently collide across repos.

### Step 2 — Choose Status

- **Open:** for daily review syncs, tracking PRs needing merge or blocked.
- **Draft:** for leads checking upcoming work not yet ready; turn on Draft in **Status filter** if hidden by default.
- **Merged:** for change audits, release notes, verifying commits and merge timestamps.
- **Declined:** for locating halted PRs, decision rationale, and replacement approaches.

If the UI allows multi-status selection, check returned items and individual status badges; never deduce counts from unapplied filters.

### Step 3 — Narrow by Content or People Involved

Using filter/search fields **available in the active UI**:

| Question | Data Used to Search | If UI Lacks Filter |
| --- | --- | --- |
| Where is the PR for issue `PAY-218`? | Title/description, Jira key, source branch name. | Follow Jira link or filter via API. |
| Which PRs target `main`? | Destination branch. | Check individual PR details or query API. |
| Who opened the PR with failing build? | Author + build/status. | Check author inside PR, combine with triage sheet. |
| Which PRs are assigned to me to review? | Reviewers / **Your work** queue. | Open dashboard or inspect assigned members on PRs. |
| Which PRs are stale with no response? | Updated/created date and activity. | Sort by time, inspect Overview and Tasks. |
| Which PRs merged last week? | State Merged + merge/closed timestamp. | Query API or release logs. |

Never enter secrets, tokens, or customer data into search fields or shared URLs. PR titles and branch names can also surface in emails and webhooks.

### Step 4 — Sort by Goal

Sort by **recently updated** for fast turnaround, or **least recently updated** to spot forgotten PRs. When the UI provides other sort options, choose based on the question at hand rather than defaults. Note:

- **Recently updated** might just be a new comment; it does not prove code was fixed.
- **Created long ago** does not mean stalled: a PR may be an intentional draft or a large agreed-upon effort.
- **Recently merged** differs from **recently created**; for release throughput reports, inspect actual merge timestamps.
- If the list is paginated, keep loading pages; the first page does not represent the entire backlog.

### Step 5 — Open the PR and Verify Real State

The list is only a gateway, never final proof to merge. Inside the PR, inspect:

1. **Source / Destination:** is merge direction right?
2. **Description:** purpose, Jira link, tests, out-of-scope edits?
3. **Files changed / Commits:** were new commits pushed after last review?
4. **Reviewers / approvals:** are reviewers still missing?
5. **Tasks / unresolved comments:** does the author still have open items?
6. **Build / Pipelines status:** are current tests pending, failed, or successful?
7. **Merge checks / branch restrictions:** does the PR qualify and does the user have merge rights?
8. **Draft / Ready:** has it been marked ready for review?

Source: [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/).

## 5. Identifying PRs Needing Immediate Action

A long PR page obscures **current status** vs. **next action**. Use a triage matrix:

| Signal | Action Required | Responsible Role |
| --- | --- | --- |
| Draft, not ready | Ask expected Ready timeline; do not pressure merge. | Author / work coordinator. |
| Open, no reviewers | Add qualified reviewers with repo access, or ask maintainer to assign. | Author / maintainer. |
| Reviewers gave feedback, tasks open | Author edits code, replies to threads, updates PR. | Author. |
| PR has new commits after approval | Re-check diff and approval reset policy. | Reviewer / maintainer. |
| Build/Pipelines failed | Open logs, diagnose code/infra/secret failure; fix and rerun per policy. | Author / CI owner. |
| Merge conflict | Sync branch, resolve conflicts, run tests, push commit. | Author / branch owner. |
| Checks pass, has merge permission | Confirm destination, then merge per repo strategy. | Authorized merger. |
| Duplicate/obsolete PR | Identify replacement PR, record reason, consider Decline per policy. | Author / maintainer. |
| PR Merged | Verify destination branch and release tracking; no longer awaiting review. | Release lead / tracker. |

### Prioritizing Across Many PRs

Reference priority order, adaptable to team rules:

1. **Production-impacting hotfixes/incidents** or active security vulnerabilities—still verify reviews and risk controls.
2. **PRs blocking a release** or blocking dependent PRs; inspect build/conflict status.
3. **PRs waiting on review past internal SLA** with prolonged silence.
4. **PRs nearly eligible to merge**, needing only minor action to finish.
5. **Draft/incomplete PRs**—track to unblock, do not count as immediate review backlog.

Never prioritize strictly by creation age. A major documentation update may stay open long without blocking releases, whereas a brand-new hotfix demands immediate review.

## 6. Managing Reviewers, Discussions, Tasks, and Draft Status

### 6.1. Coordinating Reviewers

When a PR lacks reviewers or an assigned reviewer switched teams:

- Inspect **Reviewers** on the PR and each person's actual ownership.
- Add or swap reviewers for people with matching domain knowledge and repo access.
- If the repo uses default reviewers or code owners, cross-check auto-suggested reviewers against current owners.
- When assistance is needed, comment and `@mention` the right person; avoid pinging the whole team repeatedly.

Per Atlassian docs, added reviewers can receive email when PRs are created/updated, commented on, approved, or merged; users can customize notification preferences. **Notifications do not replace review status**; inspect the PR to see if reviewers approved, requested changes, or left tasks.

### 6.2. Commenting, Creating Tasks, and Finishing Review

Reviewers can comment at the PR, file, or line level and create tasks requiring resolution. In the current review UI, multiple comments/tasks can be batched in a single **Start review → Finish Review** pass to avoid flooding teammates with emails.

When triaging:

1. Open **Overview → Activity**, check recent threads and related tasks.
2. Use **Activity feed** filters like **All activity, My comments, All comments, Tasks, Commits, Statuses** as needed.
3. Under **Files changed**, inspect unresolved comments and files modified since the last review.
4. Assign clear tasks to the author; after fixes, inspect new commits and respond to reviewers.
5. Never mark a task resolved merely to pass merge checks; reviewers must verify actual changes.

**Distinguish two filter types:** Filters inside the **Activity feed** or the **Filter files/Search changes** control on the Files changed tab only filter **content inside a single PR**, not the repository's PR list.

### 6.3. Handling Draft PRs

Draft PRs are for experimental work or early alignment not yet ready to merge.

1. In **Pull requests**, choose **Status filter → Draft** to display hidden drafts.
2. Open the draft PR, inspect its objective and remaining gaps.
3. Once the author completes initial checks, click **Mark as ready** to switch to ready-for-review status. Added reviewers receive notifications per settings.
4. If a standard Open PR needs further rework, open the PR actions menu (`…`) and select **Mark as draft** if supported.
5. Re-check status and list ordering after switching states.

Per Atlassian, reviewers can still comment on and approve drafts, and review states can carry over when marked Ready. Yet **drafts remain ineligible to merge** until transitioned to Ready. Never use an Open-only filter to conclude the team has no work in preparation.

Source: [Atlassian — Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/).

## 7. Managing Ready-to-Merge and Discontinued PRs

### 7.1. Open Does Not Mean Mergeable

Before allowing a merge, verify:

- **Review approvals:** meets count/reviewer policies.
- **Unresolved tasks:** required tasks resolved prior to merge.
- **Build statuses:** Pipelines or external CI has valid passing status on current commit.
- **Branch restrictions/merge checks:** repo/project policy permits the merger to merge.
- **Conflicts/branch behind:** whether source must sync with destination or resolve conflicts.
- **Draft:** converted to Ready for review if previously draft.

Some Bitbucket Cloud merge checks operate in **advisory/suggested** vs. **enforced/required** modes depending on plan/features. Thus, never assume a warning locks the Merge button. Teams must state their release standards and enforcement rules explicitly.

### 7.2. When an Old PR Is No Longer Needed

Superseded PRs should not linger Open forever. Yet **Decline** carries process weight and requires clear rationale:

1. Verify which PR replaced it, whether the task was canceled, or if the branch remains active.
2. Comment a concise explanation linking the replacement PR or related issue (if permitted).
3. With proper permission and ownership, choose **Decline** in the UI.
4. Confirm the PR transitions to Declined; update the work tracking sheet.
5. Never delete the source branch until verifying nobody else relies on or needs the commits.

**Declined is not Merged.** PR history remains valuable for understanding why a change did not enter the codebase. Never use Decline to dodge quality issues blocking a needed PR.

### 7.3. When a PR Is Merged

After merging, verify:

- PR displays **Merged**, right destination branch, and timestamp.
- Changes landed on destination; with **Squash**, the commit SHA differs from source commits.
- Whether the source branch was auto-deleted per config or is still needed by anyone.
- Builds/releases link appropriate PRs, commits, and tags.
- If the PR was a hotfix, whether the fix must be **backported/forward-ported** to development or other maintenance branches.

Merged PR counts show throughput of handled PRs, **not proof of production deployment**. Verify pipelines, artifacts, and release records when checking release status.

## 8. Advanced Search and Filtering with Bitbucket Cloud REST API

Across many repositories or recurring reports, the UI may lack every filter combination. Bitbucket Cloud REST API **v2.0** lists PRs and supports structured repository-level filtering/sorting via `state`, `q`, and `sort`.

> **When to use the API?** When you need PR lists by state, author, reviewer, destination branch, update time, or data-backed dashboards. Never use Bitbucket Data Center REST API `/rest/api/latest/...` on Cloud: the two products expose different endpoints.

### 8.1. Endpoint and Authentication

PR list endpoint:

~~~text
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests
~~~

Hypothetical repository example:

~~~text
https://api.bitbucket.org/2.0/repositories/engineering-demo/checkout-api/pullrequests
~~~

Requires repository view permission and the **`read:pullrequest:bitbucket`** scope when using scoped API tokens. Use organization-approved secret storage or authentication mechanisms. **Never paste tokens into URLs, public docs, or CI logs.**

### 8.2. Listing Open, Merged, and Declined PRs

Per official API docs, the endpoint **defaults to returning Open PRs**. To query one or multiple states, pass `state`—repeating `state` to fetch multiple:

~~~bash
# Token pre-populated in environment variable BB_API_TOKEN
# Read-only example; NEVER print token value to stdout.
curl --silent --show-error --fail \
  --header "Authorization: Bearer $BB_API_TOKEN" \
  --header "Accept: application/json" \
  --get "https://api.bitbucket.org/2.0/repositories/engineering-demo/checkout-api/pullrequests" \
  --data-urlencode "state=OPEN" \
  --data-urlencode "state=MERGED" \
  --data-urlencode "state=DECLINED"
~~~

This assumes `BB_API_TOKEN` is a **valid Bearer token accepted by the API** for your chosen auth method. For **Atlassian API tokens using HTTP Basic** or other credentials, adjust the `Authorization` mechanism per official docs for that token type; not every token string goes after `Bearer`. Never use `curl -v` if logs could expose auth headers.

API states are uppercase: `OPEN`, `MERGED`, `DECLINED`. **Draft** is a separate PR attribute; do not arbitrarily send `state=DRAFT` if the endpoint does not define `DRAFT` as a state value. Handle drafts via the returned draft field or UI filters.

### 8.3. Structured Filtering with `q=`

Example querying Open PRs targeting `main`:

~~~text
state = "OPEN" AND destination.branch.name = "main"
~~~

In Bash, rather than hand-concatenating URLs and risking encoding bugs, let `curl` encode parameters:

~~~bash
curl --silent --show-error --fail \
  --header "Authorization: Bearer $BB_API_TOKEN" \
  --header "Accept: application/json" \
  --get "https://api.bitbucket.org/2.0/repositories/engineering-demo/checkout-api/pullrequests" \
  --data-urlencode 'q=state = "OPEN" AND destination.branch.name = "main"' \
  --data-urlencode 'sort=-updated_on'
~~~

In Bitbucket's API, `-` before `updated_on` means **descending order**: recently active PRs come first. To find older un-updated PRs, try `sort=updated_on` for ascending order.

Additional filter expressions built on PR object structure:

~~~text
# Open PRs targeting develop
state = "OPEN" AND destination.branch.name = "develop"

# PRs whose title contains "timeout"
state = "OPEN" AND title ~ "timeout"

# PRs opened from a specific source branch
state = "OPEN" AND source.branch.name = "feature/APP-317-search"

# PRs created by a specific Atlassian identity (illustrative UUID)
state = "OPEN" AND author.uuid = "{00000000-0000-4000-8000-000000000001}"
~~~

Branch names and UUIDs are illustrative; use only real UUIDs for authorized lookups. The API supports filtering PR fields, though **not every expression is supported identically across endpoints**; on query errors, read API error messages and simplify expressions to isolate unsupported predicates.

**Personal data note:** Atlassian deprecated or restricted many legacy username-based queries. Prefer **UUIDs** when filtering authors reliably rather than nicknames/usernames, which can change or be disallowed in queries.

Sources: [Atlassian — REST API filtering and sorting](https://developer.atlassian.com/cloud/bitbucket/rest/intro/), [Atlassian — Pullrequests REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/).

### 8.4. Filtering by Reviewer: Verify Instead of Inferring From Email

The `reviewers` field in a PR object is a collection of invited reviewers. Some queries can target reviewer attributes via object syntax; general Atlassian docs show legacy nickname reviewer examples while also warning username filtering was deprecated due to privacy updates.

When building a new dashboard:

1. Inspect a sample response from a PR whose reviewers you already know.
2. Verify which user identifier the API currently supports (preferring UUID).
3. Test reviewer queries in a lab repo against **Your work → Pull requests to review**.
4. If no stable reviewer filter exists, query accessible PRs and **filter returned `reviewers` arrays client-side** by UUID.
5. Never send employee emails/UUID lists to unapproved analytics services.

### 8.5. Pagination and Result Limits

The API returns **paginated** results containing `values` and links like `next`. Abbreviated structural illustration:

~~~json
{
  "values": [
    {
      "id": 42,
      "title": "fix: prevent duplicate payment",
      "state": "OPEN",
      "draft": false,
      "updated_on": "2026-12-01T08:30:00+00:00"
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/example/repo/pullrequests?page=2"
}
~~~

This JSON **illustrates** structure only, not a real server response. Whenever `next` is present, continue following returned links **within the trusted domain/endpoint** until exhausted. Never assume the first page represents the entire backlog. For large dashboards, consider `pagelen` and `fields` to shrink payloads while handling rate limits/errors with proper retry logic.

### 8.6. Querying a User's PRs Across a Workspace

Bitbucket Cloud also offers **List workspace pull requests for a user**:

~~~text
GET /2.0/workspaces/{workspace}/pullrequests/{selected_user}
~~~

Per API documentation, this returns **PRs created by the selected user** inside the workspace, defaulting to Open PRs; `state`, filtering, and sorting are supported. It is **not** an endpoint aggregating all PRs from all authors across every workspace repository. For workspace-wide dashboards, query across accessible repositories and aggregate within proper scope.

Source: [Atlassian — Workspace REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/).

## 9. From PR List to Work Coordination Board

A shared tracking table saves the team from memorizing who is waiting on whom:

| Repo / PR | Type | Status | Next Actor | Waiting Reason | Next Step |
| --- | --- | --- | --- | --- | --- |
| `checkout-api/#42` | Hotfix | Open | Reviewer + release lead | Awaiting review and tests | Review diff, verify build, decide merge. |
| `checkout-api/#41` | Feature | Open | Author | Two open tasks | Fix, push, request re-review. |
| `checkout-api/#43` | Docs | Draft | Author | Docs incomplete | Finish and Mark as ready. |
| `checkout-api/#39` | Chore | Merged | Release lead | Awaiting release confirmation | Verify commit/tag/deploy; no re-review. |

This is an **example table**, not live data. Every row should link to the exact PR and name a clear owner.

### 9.1. 10–15 Minute Daily Triage Session

A concise team routine:

1. Pull Open and Draft PRs across critical repositories.
2. Flag hotfixes, release blockers, and PRs nearing review SLA limits.
3. For each PR, confirm **next actor**: author, reviewer, CI owner, or merger.
4. Check for failing builds, open tasks, conflicts, or wrong destinations.
5. Record decisions: review today, author edits, await conditions, convert to Draft, Decline with rationale, or merge per policy.
6. Verify state transitions the next day so the tracker stays current rather than becoming a stale notebook.

### 9.2. Metrics Worth Tracking

| Metric | Interpretation | Pitfall |
| --- | --- | --- |
| **Open PR count** | Active PR count broken down by repo/branch/priority. | Do not lump Draft and Ready together blindly. |
| **PR age** | Elapsed time since creation or Ready to current/closed, per goal. | Long-lived Draft PRs can be valid; never judge people by raw age alone. |
| **Time to first review** | Time from PR Ready to first reviewer response. | Measuring from Draft skews reviewer workload metrics. |
| **Time to merge** | Time from Ready/creation to merge per team convention. | Separate Declined PRs from Merged PRs. |
| **Build failure backlog** | PRs blocked from merge by failing builds. | Builds can fail due to infra, not always author errors. |
| **Unresolved tasks** | PRs with pending fix requests paired with priority. | Tasks may await technical decisions, not author neglect. |
| **Review workload** | PRs awaiting each reviewer and review states. | Reviewer may be off-hours, on leave, or lack access. |

Analyze trends by **team and work type**, avoiding raw review times as individual performance metrics. Complex, security-sensitive, or architectural PRs rightly demand deeper scrutiny.

## 10. Access Permissions and Security When Searching and Reporting

When compiling team PR lists, collect only data the active identity is **authorized to access**.

- **Read access** typically grants visibility into private repo PRs; comment/approve rights may depend on features and policy.
- **Write permission** on a repository does not automatically allow merging to all branches: **branch restrictions and merge checks** can limit actions.
- API tokens need narrow scopes, e.g., **`read:pullrequest:bitbucket`** for PR lists. **Never grant write scopes** just to build read-only reports.
- When displaying authors, reviewers, and statistics, protect account details per internal policy, using UUIDs or display names only as necessary.
- Never export **PR descriptions containing secrets**, comments, diffs, or API tokens to public spreadsheets or unapproved external systems.
- For automated CI/runner PR aggregators, use dedicated credentials and secret stores; never hard-code personal tokens in scripts committed to Git.
- Webhooks can update dashboards on PR events, provided you verify sender identity, payloads, retries, duplicate events, and reconcile against Bitbucket API state.

## 11. Troubleshooting Search and Filtering Issues

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Cannot find PR shared by teammate | Wrong repo open, wrong status selected, Draft hidden, or missing view access. | Open full link, verify workspace/repo/ID, Status filter, and signed-in account. |
| Search Bitbucket bar misses PR title | Global search targets code/repositories/files, not PR lists. | Return to repo Pull requests page or use API. |
| Draft missing from list | List hides Drafts by default. | **Status filter → Draft**. |
| PR updated recently yet still cannot merge | Open tasks, missing approvals, failing build, conflicts, or branch restrictions. | Open PR; check Overview, Reviewers, Tasks, Pipelines, checks. |
| PR shows Open though team says it closed | Another PR merged, stale view, or different filter. | Check PR URL, live state, and Activity. |
| Author sees PR, reviewer cannot | Reviewer uninvited, lacks repo permission, or PR is Draft. | Verify repo permissions, reviewer list, Draft/Ready state. |
| API returns only Open PRs | Endpoint defaults to Open. | Pass proper `state`; repeat `state` for multiple states. |
| API returns 401 | Missing/invalid credentials or expired token. | Verify auth type without printing token; use valid credential. |
| API returns 403/404 | Insufficient permissions, missing scope, or wrong workspace/repo path. | Check slug/permissions/scopes; do not assume repo was deleted. |
| API `q`/filter returns 400 | Invalid syntax, wrong field name, or bad value. | Test simple query, URL-encode `q`, verify schema and docs. |
| API PR count differs from UI | Differing state, draft, pagination, repo, permissions, or filters. | Compare query/state, follow `next` across all pages, check scope. |
| Username filtering fails | Legacy username filtering deprecated/restricted. | Verify UUID and schema or filter reviewers client-side. |
| Dashboard double-counts PRs | Same PR fetched across author, reviewer, and workspace queries. | Deduplicate using composite key `workspace/repo/id`. |
| PR flagged "stalled" despite being Draft | Backlog mixes Draft/Ready and miscalculates elapsed time. | Separate readiness states; inspect Activity and actual Ready timestamp. |

### A Subtle Error Example

A reviewer opens the Pull requests page, does not see `#43`, and concludes no documentation needs review. In fact, `#43` is a **Draft** and the status filter does not have Draft enabled. Once Drafts are revealed, the reviewer should simply check progress and ask when the author expects to click **Ready for review**, rather than flagging an "overdue review" as with ready PRs.

## 12. Practice Exercise — Clearing a Team PR Backlog

**Context:** Practice workspace `training-team` hosts private repository `commerce-api`. The instructor prepared safe sample PRs: a feature awaiting review, a high-priority hotfix, a draft, a merged PR, and a declined PR. Learners may modify data only inside the lab repo per granted permissions.

### Part A — Searching and Filtering via UI

1. Open the repository and **Pull requests** list.
2. View **Open, Draft, Merged, Declined** sequentially and note counts in each category at practice time.
3. Locate PRs by issue key, title, and ID given by the instructor; verify repo and source/destination.
4. Open **Your work → Pull requests to review** to find PRs assigned to your account; compare against the repository list.
5. On one PR, open **Overview/Activity** and try activity filters; open **Files changed** and use Filter files to locate a modified file. Explain why those two filters are **not** PR list filters.

### Part B — Triage and Action Decisions

1. For the hotfix PR, note review status, build, merge checks, conflicts, and authorized mergers.
2. For the feature PR, identify the next actor and reason.
3. For the draft, note why it is not Ready; the author may mark it Ready when permitted by the lab.
4. For the Merged PR, verify target commit/branch; for Declined, record closure rationale.
5. Build a table of **repo/PR, status, readiness, priority, owner, blocker, next action**.

### Part C — Read-Only API Cross-Check

If provided a read-only API credential:

1. Call `GET /repositories/{workspace}/{repo_slug}/pullrequests` with `state=OPEN`.
2. Try filtering `q=state = "OPEN" AND destination.branch.name = "main"` sorted by `sort=-updated_on`.
3. Query `MERGED` and `DECLINED` states; paginate through all `next` links.
4. Compare results against UI counts for the same repository, time, and status.
5. Ensure no tokens appear in reports, code samples, or commits.

If lacking API credentials, complete Parts A/B and record Part C as **NOT RUN – missing read-only credential**; never borrow a colleague's token.

### Sample Report Form

~~~text
Workspace / Repo: ...
Check timestamp: ...
Account/role used: ...
UI filters applied: ...
Open: ... / Draft: ... / Merged: ... / Declined: ...
PR ID / URL: ...
Source → Destination: ...
Author / Reviewers: ...
Draft or Ready: ...
Review / unresolved tasks: ...
Build / merge checks: ...
Priority / target deadline: ...
Next actor: ...
Next action and rationale: ...
API query tested (no tokens): ...
Verified API pagination: Yes / No / NOT RUN
Issues requiring admin support: ...
~~~

### Completion Rubric

| Criterion | Meets Standard When |
| --- | --- |
| **Scope** | Opens right repository without confusing PR IDs from other repos. |
| **Status filtering** | Distinguishes Open, Merged, Declined and displays Drafts properly. |
| **Searching** | Finds PRs via URL, title/issue/branch, or valid filters without misusing code search. |
| **Triage** | Identifies blockers and next actors for open PRs. |
| **Reviewing** | Knows how to inspect Activity, Files changed, tasks, review status, and builds. |
| **API** | Understands GET list, state, q, sort, pagination, and read-only scope. |
| **Security** | Never leaks tokens, secrets, private comments/diffs, or bypasses merge rights. |
| **Reporting** | Presents observed results, evidence, and action items without treating sample data as live facts. |

## 13. Takeaways

- Start in the **right repository → Pull requests**; use **Your work → Pull requests to review** to prioritize assigned reviews.
- **Open/Merged/Declined** are lifecycle states; **Draft** indicates unreadiness and may be hidden by default—enable **Status → Draft**.
- **Search Bitbucket** for code/repositories/files does not replace PR searching/filtering. **Activity/Files changed** filters also apply strictly **inside a single PR**.
- An Open PR can still be blocked by missing reviewers, unresolved tasks, build failures, branch restrictions, or merge checks. **Never merge merely because a PR appears in the list.**
- The Cloud REST API supports **state, q, sort, and pagination**; the list endpoint defaults to Open PRs. Inspect drafts separately and exhaust pagination before computing totals.
- Effective PR management means **assigning clear next steps, measuring status accurately, and preserving code review controls** rather than merely trying to shrink the Open PR count.

## Official References

- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/)
- [Atlassian — Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/)
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Atlassian — Search in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/search-in-bitbucket-cloud/)
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Atlassian — REST API: Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Atlassian — REST API: Filter and sort objects](https://developer.atlassian.com/cloud/bitbucket/rest/intro/)
- [Atlassian — REST API: Workspaces](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
