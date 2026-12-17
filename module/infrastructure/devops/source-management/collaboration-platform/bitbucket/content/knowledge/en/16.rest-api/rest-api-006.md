# Automating Comments, Tasks, Approvals, and Build Statuses

## 1. Learning Objectives

In development teams using **Bitbucket Cloud**, reviewing a pull request (PR) often involves repetitive tasks: flagging when a PR lacks a description, creating fix tasks from scan findings, reading task states, reporting build results from external CI tools, and tracking reviewer decisions. **Bitbucket Cloud REST API v2** lets you perform or query these actions in a structured way.

However, a script can post hundreds of duplicate comments, auto-resolve incomplete tasks, report a green build status on the **wrong commit**, or make it look like a reviewer approved code they never inspected. Therefore, the goal of automation is to **reduce mechanical effort and improve verifiability**, not replace human judgment or bypass merge checks.

This lesson belongs to the **REST API** chapter of the Bitbucket collaboration module, connecting workspaces, Git repositories, permissions, branches, pull requests, code reviews, Bitbucket Pipelines, webhooks, runners, and security.

After this lesson, you will be able to:

1. Identify the **comments, tasks, approvals, request changes, and commit build statuses** endpoints of Bitbucket Cloud REST API v2.
2. Select the right authentication method, scopes, and automation identity for each operation.
3. Post general comments, inline code comments, and verifiable tasks without spamming PRs.
4. Read/update tasks per policy, distinguishing **task RESOLVED** from **comment resolved**.
5. Understand that **approve/unapprove** and **request changes** APIs act on behalf of the currently authenticated identity; never forge reviews.
6. Create/update build statuses bound to the **exact commit SHA**, source branch, and job, preventing stale callbacks from overwriting current results.
7. Design webhook/CI workflows with idempotency, retries, rate-limit handling, auditing, and permission separation.
8. Perform lab exercises with read-only requests first, executing POST/PUT/DELETE only in test repos with explicit authorization.

> **Scope:** Guidance uses **Bitbucket Cloud** via `https://api.bitbucket.org/2.0`, not **Bitbucket Data Center/Server** `/rest/api/latest/...` endpoints. Workspace/repo/PR names, Jira keys, CI URLs, and commit SHAs are fictional; example code is **not executed automatically** in this lesson.

## 2. Safe Automation Flow

~~~mermaid
flowchart TD
    E["PR updated webhook or CI event"] --> Q["Receive event + verify origin"]
    Q --> GET["GET PR: state, source SHA, destination"]
    GET --> D{"Right repo, PR Open, SHA matches?"}
    D -- "No" --> STOP["Log skip/stale; never write wrong status"]
    D -- "Yes" --> CI["Run tests, lint, scan"]
    CI --> S["POST/PUT build status on exact commit"]
    CI --> F{"Findings requiring human action?"}
    F -- "Yes" --> CM["POST one comment with marker ID"]
    CM --> TASK["POST task when policy requires fix"]
    F -- "No" --> OK["Do not post a comment just to say everything is green"]
    TASK --> REV["Human reviewer inspects PR"]
    S --> REV
    OK --> REV
    REV --> A{"Review complete?"}
    A -- "Needs fixes" --> CHANGE["Request changes / tasks"]
    A -- "Passed" --> APPROVE["Approve using real reviewer identity"]
    APPROVE --> CHECKS["Merge checks + branch restrictions"]
    CHECKS --> M["Merge per permissions and policy"]
~~~

**Responsibility boundaries:**

| Action type | Automatable? | Guardrails to maintain |
| --- | --- | --- |
| Read PRs, comments, tasks, commit statuses | Yes; usually read-only. | Never read private repos outside permissions. |
| Post CI result comments | Yes, if team-approved and data verified. | Deduplicate; never put secrets in comments. |
| Create tasks from clear findings | Yes, while finding still applies to current source SHA. | Never mass-create noisy tasks. |
| Resolve tasks | Can be assisted via objective checks. | Never auto-resolve a reviewer's task just because a job turned green. |
| Post build statuses | Yes, a common automation use case. | Commit SHA, status key, job identity, and result must be accurate. |
| Approve/unapprove | Supported by API; use only for **decisions of an authorized identity**. | Never "auto-approve" on behalf of reviewers or count bots as experts. |
| Merge PR | API has a dedicated endpoint, **outside this lesson's default automation target**. | Only when merge checks/branch restrictions and release workflow permit. |

A bot comment saying "build green" and a **SUCCESSFUL** build status are two distinct data types. Comments aid communication; build statuses feed CI/merge checks per repo configuration. Never use comments as a substitute for actual build verification.

## 3. Preparation: Identity, Permissions, and Authentication

### 3.1. Four Identifier Groups Never to Confuse

Example fictional repo `engineering-demo/checkout-api` with PR `#57` from `feature/APP-317-search` into `main`:

| Value | Example | Meaning |
| --- | --- | --- |
| `workspace` | `engineering-demo` | Workspace identifier in API URLs. |
| `repo_slug` | `checkout-api` | Repository slug, not necessarily equal to display name. |
| `pull_request_id` | `57` | PR ID **within that repository**. |
| `commit` | Full SHA of source tip | Key for build status and Code Insights; **never use branch name instead of SHA**. |
| `comment_id` | `1234` | Comment ID created by the API. |
| `task_id` | `77` | Task ID created by the API. |
| `status key` | `security-gate` | Identifier key for a CI check on a commit. |

PR `#57` in another repository is a different PR; before POST or DELETE, always verify **workspace/repo/PR ID**, source/destination branches, and PR `state`.

### 3.2. Choosing Credentials by Purpose

Bitbucket Cloud supports multiple authentication methods, including **OAuth 2.0 bearer tokens** and **Atlassian API tokens with HTTP Basic** per official guidance. You **cannot** place any arbitrary API token after `Authorization: Bearer` and assume it works.

Examples in this lesson use a valid **OAuth access token** issued to an application:

~~~bash
# Variables supplied via secure secret store/env, never hardcoded in source.
# BB_OAUTH_TOKEN, BB_WORKSPACE, BB_REPO, BB_PR_ID, BB_SOURCE_SHA
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO"
~~~

This `curl` example illustrates structure only. Repository endpoints may require **repository read scope** alongside PR scopes. If using an Atlassian API token via Basic, adhere to that token type's syntax and permissions; avoid passing credentials on the command line if process lists/logs might expose them.

**Never use `curl -v` in public logs** and never paste access tokens into issues, PRs, pipeline YAML, screenshots, or chat. In CI, keep tokens in secured variables/secret stores, restrict to trusted runners, and enforce lifetimes.

### 3.3. Scopes to Understand Accurately

Bitbucket Cloud has **two scope naming conventions** depending on app/token type:

| Activity | OAuth 2.0/Connect scope | Forge/API Token scope in Cloud documentation |
| --- | --- | --- |
| Read PRs, comments, tasks | `pullrequest` | `read:pullrequest:bitbucket` |
| Create comments, tasks; update tasks | `pullrequest` per corresponding endpoint docs | `read:pullrequest:bitbucket` per endpoint docs; still a mutating action. |
| Approve/unapprove, request changes | `pullrequest:write` | `write:pullrequest:bitbucket`; some endpoints also list `read:pullrequest:bitbucket`. |
| Read commit build status | `repository` | `read:repository:bitbucket` |
| Create/update commit build status | `repository` | `read:repository:bitbucket` per endpoint docs. |

A common point of confusion is that the scope named `read:pullrequest:bitbucket` **can still be used by Cloud APIs for creating comments/tasks**; that is current endpoint specification, **not a rule that the entire REST API only needs read permission to mutate data**. Beyond scopes, Bitbucket also evaluates repository permissions, identity, and operation-specific restrictions.

**Permission principle:** Carefully check scopes **by credential type and exact endpoint**; never grant `write:repository:bitbucket` or admin privileges merely to POST a comment. Approval must be treated as a **meaningful review action** executed only under the real approver's identity.

Source: [Bitbucket Cloud REST API — Authentication and scopes](https://developer.atlassian.com/cloud/bitbucket/rest/), [REST API intro](https://developer.atlassian.com/cloud/bitbucket/rest/intro/).

## 4. Bitbucket Cloud REST v2 Endpoint Handbook

The following URLs are prefixed with:

~~~text
BASE=https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}
PR={BASE}/pullrequests/{pull_request_id}
COMMIT={BASE}/commit/{commit}
~~~

| Action | HTTP | Relative path |
| --- | --- | --- |
| View a PR | `GET` | `/pullrequests/{id}` |
| List comments | `GET` | `/pullrequests/{id}/comments` |
| Post comment | `POST` | `/pullrequests/{id}/comments` |
| Read/edit a comment | `GET/PUT` | `/pullrequests/{id}/comments/{comment_id}` |
| List tasks | `GET` | `/pullrequests/{id}/tasks` |
| Create task | `POST` | `/pullrequests/{id}/tasks` |
| Read/edit task | `GET/PUT` | `/pullrequests/{id}/tasks/{task_id}` |
| Approve | `POST` | `/pullrequests/{id}/approve` |
| Withdraw own approval | `DELETE` | `/pullrequests/{id}/approve` |
| Request changes | `POST` | `/pullrequests/{id}/request-changes` |
| Withdraw own request changes | `DELETE` | `/pullrequests/{id}/request-changes` |
| View PR statuses | `GET` | `/pullrequests/{id}/statuses` |
| List commit statuses | `GET` | `/commit/{sha}/statuses` |
| Create build status | `POST` | `/commit/{sha}/statuses/build` |
| Read/edit build status by key | `GET/PUT` | `/commit/{sha}/statuses/build/{key}` |

Note **Cloud** uses `/pullrequests` (no hyphen), whereas PR UI URLs often contain `/pull-requests/`. Never turn UI URLs into API endpoints by ad-hoc string concatenation.

### 4.1. Checking the PR Before Writing

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID"
~~~

Check these fields in the response:

~~~json
{
  "id": 57,
  "state": "OPEN",
  "draft": false,
  "source": {
    "branch": { "name": "feature/APP-317-search" },
    "commit": { "hash": "SOURCE_SHA" }
  },
  "destination": {
    "branch": { "name": "main" },
    "commit": { "hash": "DESTINATION_SHA" }
  }
}
~~~

This JSON is an **abbreviated illustration**; `SOURCE_SHA`/`DESTINATION_SHA` are not valid SHAs. Real code must read the full object and check access rights, including `source.repository` when the PR originates from a fork.

### 4.2. Paginating Lists

Listing endpoints for comments, tasks, and statuses can return paginated objects with `values` and `next`. Do not stop on page one if a PR has extensive discussion.

~~~json
{
  "values": [
    { "id": 1234, "content": { "raw": "Review needed" } }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/example/repo/pullrequests/57/comments?page=2"
}
~~~

This is a **mock** response. When following `next`, use only URLs returned by Bitbucket and verify trusted domain/protocol; never forward Authorization headers to external domains. Handle `pagelen`, network errors, and rate limits for high-volume PR automation.

## 5. Automating Pull Request Comments

### 5.1. General Comment: One Actionable Message

Example: a bot checks that a lab PR lacks testing instructions. With an authorized identity, the Cloud payload has `content.raw`:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{"content":{"raw":"[quality-bot:docs-check] This PR does not list testing instructions. Please add the test command and actual results."}}' \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/comments"
~~~

On success, the endpoint returns the new comment, typically with `201 Created`, along with `id`, `content`, author, and links. Store the **comment ID** for traceability; never treat the response body as confirmation that the reviewer acted on the request.

**Do not spam:** On every PR update or webhook retry, never POST the exact same comment again. Before sending:

1. Read the PR's comments via `GET`, following all pagination.
2. Look for a namespaced marker, e.g., `[quality-bot:docs-check]` and **source SHA/policy version**.
3. If a matching comment already exists, update it if API and permissions allow, or skip.
4. If a new finding is genuinely distinct, create a new comment with a concise explanation and evidence link.
5. Do not comment "PASS" on every build if the build status already represents it cleanly.

### 5.2. When to Use Inline Comments?

Bitbucket supports posting comments on a specific file/line using the `inline` object, e.g., on a **modified** line in the PR:

~~~json
{
  "content": {
    "raw": "[quality-bot:auth-check] Verify authorization here and add tests for unauthorized users."
  },
  "inline": {
    "path": "src/auth/permissions.ts",
    "to": 42
  }
}
~~~

This is an **illustrative** payload; path and line must exist in the corresponding diff. Per the API, `inline.to` refers to the line in the **new** version and `inline.from` refers to the line in the **old** version. If both `from` and `to` are supplied, the API applies rules ignoring one side; to avoid misplaced comments, specify only **one** appropriate anchor.

After new commits arrive on the source branch, an inline comment can become **outdated** or shift display position. Verify the diff/source SHA before posting; if a reliable anchor cannot be determined, post a **general comment** citing file/path and a report link rather than guessing line numbers.

Source: [Atlassian Developer — Pullrequests API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) and [Atlassian Developer Community — Inline comments](https://community.developer.atlassian.com/t/api-post-endpoint-for-inline-pull-request-comments/60452).

### 5.3. Replying to an Existing Comment

A new comment can reference a **parent comment ID**, for example:

~~~json
{
  "content": {
    "raw": "Re-ran checks on the current commit; please inspect the CI logs in the PR."
  },
  "parent": {
    "id": 1234
  }
}
~~~

Never automatically reply "resolved" if the scanner has not re-run or code has not been fixed. Comment threads must preserve **reviewer context and source SHA**, and bots should carry a distinct identity/marker so readers separate them from human decisions.

### 5.4. Editing and Resolving Comments

Bitbucket Cloud provides `PUT /comments/{comment_id}` and discussion resolution endpoints `POST /comments/{comment_id}/resolve`, `DELETE /comments/{comment_id}/resolve`. However, **comment resolution is not task resolution**: do not call `PUT task` when the goal is merely closing a discussion, and do not equate a resolved comment with a completed task.

Never arbitrarily edit or delete other people's comments. Respect creator permissions and repo policies; keep audit trails when a bot amends an explanation or retracts inaccurate info.

## 6. Creating and Managing Tasks (PR Tasks)

### 6.1. How Do Tasks Differ from Comments?

A **comment** can be a question, observation, or suggestion. A **task** is an actionable work item that must be completed in the PR; if the team enables the "No unresolved tasks" merge check, open tasks can block merging.

| Situation | What to choose? | Why? |
| --- | --- | --- |
| CI reports successful build | Build status, not necessarily a comment. | Avoids spam. |
| Scanner finds a bug that must be fixed | Task + contextual comment if needed. | Clear action item and trackable state. |
| Reviewer asks why an algorithm was chosen | Comment. | Not necessarily a mandatory defect. |
| Missing required authorization test | Task. | Clear acceptance criterion. |
| Flaky test due to infrastructure | Incident/CI issue and comment if relevant. | Do not unfairly assign blame to author. |

### 6.2. Creating a Simple Task

Cloud endpoint:

~~~text
POST /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/tasks
~~~

Minimal payload:

~~~json
{
  "content": {
    "raw": "[quality-bot:authz-test] Add tests ensuring unauthorized users cannot read other users' orders."
  }
}
~~~

Bash example:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{"content":{"raw":"[quality-bot:authz-test] Add test for unauthorized account."}}' \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/tasks"
~~~

On success, the API returns `201 Created` and `task_id`. Never hardcode IDs in automation; **store the actual ID** from the response. A task can be linked to an existing comment via the `comment` field with a valid comment ID; useful when a reviewer already commented on a specific line.

### 6.3. Reading the Task List and a Single Task

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/tasks"
~~~

Reading a known task:

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/tasks/$BB_TASK_ID"
~~~

Per the Cloud API, tasks contain `id`, `content.raw`, `state`, creator, `resolved_on`/`resolved_by` when resolved, and an optional link to a comment. Rely strictly on data **fetched via GET from the server** to determine which tasks remain pending.

### 6.4. Conditionally Resolving Tasks

Cloud supports:

~~~text
PUT /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/tasks/{task_id}
~~~

To update a task, the API accepts `state` and `content`. Illustrative payload:

~~~json
{
  "state": "RESOLVED"
}
~~~

Before auto-resolving, verify:

1. The task was **created by the bot**, or the reviewer/owner explicitly **authorized** the bot to update it.
2. The latest test/scan result genuinely proves the **task's requirement** is satisfied.
3. The scan applies to the **current source commit SHA**, not a stale build.
4. No newer code changes invalidated the result.
5. Resolving is not being used to circumvent merge checks.

If the scanner cannot prove the issue was fixed, instead of auto-resolving, **post a comment updating the evidence** and ask a reviewer to confirm. Never delete tasks merely to lower blocker counts.

### 6.5. Task Deduplication

`POST /tasks` **creates a new task**; it is not inherently idempotent. Webhook retries can create duplicate tasks:

~~~text
Internal key:
workspace/repo/PR-ID + rule-id + issue-fingerprint + source-sha-policy
~~~

Before POSTing, read unresolved tasks and compare marker/rule, path, content, and commit if relevant. If already present, **update the existing task or skip**. When a new scan replaces an old finding, clearly mark the task obsolete rather than arbitrarily deleting evidence.

**Caution:** A naive rule "source SHA changed → create new task" can spawn multiple tasks for the same unfixed bug. Separate stable `finding fingerprint` from `scan revision` to decide whether to **keep a single open task** while the defect persists.

## 7. Approval APIs: Only the Authenticated Identity Is Recorded

### 7.1. What Does Approve Actually Do?

Cloud endpoint:

~~~text
POST /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/approve
~~~

Per Atlassian, this operation **approves the PR as the currently authenticated account** and returns a `participant` object reflecting that account's review decision. There is **no** `user_id` parameter to arbitrarily approve on someone else's behalf in this API.

Example **strictly for an assigned reviewer practicing on a lab PR**, after reading the diff:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $BB_REVIEWER_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/approve"
~~~

`BB_REVIEWER_OAUTH_TOKEN` must represent the **authorized reviewer themselves**, and the action must execute only upon **their approval decision**. Never store reviewer tokens in CI to auto-approve when unit tests pass; doing so falsifies a mechanical check as human review.

### 7.2. Withdrawing Your Own Approval

~~~text
DELETE /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/approve
~~~

Example on a lab PR:

~~~bash
curl --fail --silent --show-error \
  --request DELETE \
  --header "Authorization: Bearer $BB_REVIEWER_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/approve"
~~~

On success, the API typically returns **`204 No Content`**. This withdraws **the authenticated account's approval**, not another reviewer's approval.

### 7.3. Requesting Changes When a Reviewer Disagrees

In addition to approve, Cloud provides:

~~~text
POST   /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{id}/request-changes
DELETE /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{id}/request-changes
~~~

These endpoints record or withdraw **request changes for the current identity** per permissions. They do not replace creating **tasks explaining specific issues**. A reviewer may request changes and post comments or tasks; once the author fixes them, the reviewer inspects the new commit and withdraws request changes/approves **according to their actual decision**.

### 7.4. Rule Against Auto-Approving Based on CI

**Never implement a workflow like:** "If `security-scan` PASSED, the bot calls `/approve` with a reviewer token." The risks include:

- Expert code review and security threat modeling are bypassed.
- Approval is recorded under a real person's identity who never read the new commit.
- Source/destination changes after CI finishes may invalidate the approval.
- Reviewers can be held accountable for code they never inspected.
- Merge checks for **minimum approvals** and default reviewers have specific counting rules; never assume every bot approval counts.

**Proper alternative:** CI publishes build statuses and, where needed, evidence-backed comments/tasks; real human reviewers issue `approve`/`request-changes`. An app offering approve functionality acts purely as a technical interface to **record a decision already made by a human**, never to originate that decision.

## 8. Automating Commit Build Statuses

### 8.1. Build Status vs. Code Insights Report

| Object | Endpoint | Role |
| --- | --- | --- |
| **Commit build status** | `/commit/{sha}/statuses/build` | Records CI state on a commit, usable in merge checks. |
| **Code Insights report** | `/commit/{sha}/reports` | Records analysis reports and annotations, with its own `result`. |
| **PR comment** | `/pullrequests/{id}/comments` | Natural-language discussion, not a build gate. |
| **PR task** | `/pullrequests/{id}/tasks` | Actionable fix item with tracked resolution state. |

Do not confuse states:

~~~text
Build status: INPROGRESS / SUCCESSFUL / FAILED
Code Insights: PENDING / PASSED / FAILED
PR task: OPEN / RESOLVED
PR lifecycle: OPEN / MERGED / DECLINED
~~~

They belong to **different data models** and cannot be substituted for each other in JSON payloads.

### 8.2. POSTing Build Status to the Exact SHA

Cloud endpoint:

~~~text
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build
~~~

Example notifying that an external CI job started running on a verified source SHA:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --header "Authorization: Bearer $BB_CI_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{"key":"external-ci-tests","state":"INPROGRESS","name":"External CI tests","description":"Test run started","url":"https://ci.example.invalid/builds/219","refname":"feature/APP-317-search"}' \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_SOURCE_SHA/statuses/build"
~~~

`ci.example.invalid` is an **illustrative address**, not an active build server. In live use, supply a valid internal HTTPS build URL exposing only publishable info. `BB_SOURCE_SHA` must be the **SHA of the code actually tested by the job**, or the report must clearly indicate merge-result mode.

**Field meanings:**

- `key`: identifier for a status check, e.g., `external-ci-tests`. Namespace per team to avoid collisions.
- `state`: CI progress/outcome (`INPROGRESS`, `SUCCESSFUL`, `FAILED` in this example).
- `name`: display name.
- `description`: short description, never exposing secrets.
- `url`: link to the specific build run.
- `refname`: **source branch** to associate the status with PRs when needed, per Atlassian docs.

Atlassian specifies that to link a commit status to a PR, `refname` must be set to the **PR's source branch**. Do not pass `main` as `refname` when building a PR from `feature/APP-317-search`.

Source: [Bitbucket Cloud REST API — Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/).

### 8.3. Transitioning Status from Running to Final Result

The Cloud API supports updating by **`key` and SHA**:

~~~text
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}
~~~

Example when the job finishes successfully and the CI owner verified the right SHA:

~~~bash
curl --fail --silent --show-error \
  --request PUT \
  --header "Authorization: Bearer $BB_CI_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{"state":"SUCCESSFUL","name":"External CI tests","description":"All required tests passed on checked-out revision","url":"https://ci.example.invalid/builds/219","refname":"feature/APP-317-search"}' \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_SOURCE_SHA/statuses/build/external-ci-tests"
~~~

If tests fail, report `FAILED` with the accurate log/build link. **Never** report `SUCCESSFUL` merely because a runner exited 0 if the scanner/tests actually failed or result upload was incomplete.

### 8.4. Reading Statuses and Cross-Checking the PR

~~~bash
# All commit statuses for source SHA:
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_CI_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_SOURCE_SHA/statuses"

# Single status by key:
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_CI_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_SOURCE_SHA/statuses/build/external-ci-tests"
~~~

Further verification:

~~~text
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{id}/statuses
~~~

If a status exists on a commit yet fails to appear as expected on the PR, inspect **source SHA, source branch `refname`, source repository/fork, and PR state** instead of POSTing dozens of statuses under different keys.

### 8.5. Status Keys and Update Permissions

Per REST docs, **POST with the same `key` on the same commit can overwrite an older status**. Atlassian enforces a rule that **only the status creator (or a repository admin by exception) may edit/overwrite an existing status**. Therefore:

- The same status key should be managed by **one stable integration identity**.
- Do not let multiple bots/accounts compete to update the same `key`.
- When migrating integrations, plan controlled migration/new status keys.
- Never use admin rights to bypass ownership conflicts without investigating the root cause.
- On retry, match job ID/attempt and SHA so stale callbacks cannot overwrite newer results.

Source: [Atlassian — Updating commit status permissions](https://developer.atlassian.com/cloud/bitbucket/bitbucket-api-changes-commit-status/).

## 9. Preventing Build Results of Old Commits from Affecting New Commits

### 9.1. Race Condition Example

~~~text
09:00  PR source = A. CI job #100 starts testing A.
09:02  Author pushes commit B. PR source = B.
09:04  CI job #101 for B completes SUCCESSFUL.
09:07  Job #100 finishes later with FAILED for A.
~~~

**Right:** Job #100 updates status for **A**; job #101 updates status for **B**. Each commit retains its own evidence.

**Wrong:** Job #100 fetches the "latest branch tip" B at publish time and writes A's FAILED onto B, or a dashboard looks only at the **most recently finished job** and declares B failed. Similarly, posting comments/tasks on PR B from A's findings without checking applicability is unsafe.

### 9.2. Revision-Aware Model

A well-designed integration stores **immediately upon job enqueue**:

~~~text
workspace + repository + PR ID
source repository + source SHA
destination repository + destination SHA (if testing merge result)
job ID / attempt ID / status key
tool version + ruleset
analyzed commit/tree
~~~

After scanning:

1. Verify **artifacts and analyzed revision** belong to the real job.
2. Write build status to the **tested SHA**, not a tip looked up afterward.
3. If commenting/creating tasks, GET the PR to compare current source; if source changed, log results to history/audit **without creating stale blockers** on PR B.
4. If scanning a **merge result**, record both source/destination SHAs used; destination may change after the scan.
5. For retried jobs sharing `key`/SHA, allow only the valid job attempt to update status.

### 9.3. Minimal Pseudocode

~~~text
on_job_start(event):
    job.source_sha = event.source_sha
    job.destination_sha = event.destination_sha
    job.id = unique_build_id
    job.status_key = approved_status_key

scan(job.checked_out_tree)
result = actual_test_result()

if job.checked_out_tree != job.expected_tree:
    record("INVALID_INPUT")
    do_not_mark_success()
else:
    publish_build_status(commit=job.source_sha,
                         key=job.status_key,
                         state=result)

pr = get_current_pr()
if pr.source.commit.hash != job.source_sha:
    record("STALE_FOR_CURRENT_PR")
    do_not_create_new_pr_task_from_old_finding()
else:
    update_bot_comment_or_task_if_policy_allows()
~~~

This pseudocode illustrates **team policy**, not a built-in SDK function. If analyzing a merge result, comparisons must include destination SHA and tree type; do not blindly enforce `HEAD = source SHA` on every PR pipeline.

## 10. Webhooks, Pipelines, Runners, and Duplicate Prevention

### 10.1. Pipeline Design

A typical CI flow comprises:

~~~text
PR created/updated -> trigger Pipelines or webhook
 -> GET PR + source SHA
 -> run tests/security scan
 -> POST/PUT status by SHA
 -> if findings: deduplicated comment/task
 -> reviewer inspects and decides
 -> merge checks verify builds/approvals/tasks
~~~

In Bitbucket Pipelines, variables such as `BITBUCKET_COMMIT`, `BITBUCKET_WORKSPACE`, `BITBUCKET_REPO_SLUG`, `BITBUCKET_PR_ID`, and `BITBUCKET_PR_DESTINATION_COMMIT` bind jobs to revisions. PR pipelines may test the **post-merge simulated tree**, so also record the **actually tested commit/tree** and destination used.

### 10.2. Webhooks Do Not Always Arrive Exactly Once

Webhooks can be redelivered after timeouts or arrive out of order. Receivers should:

1. Authenticate webhook origin using a Bitbucket-supported mechanism and verify the repository is permitted.
2. Build keys from `workspace/repo/event-id/PR-id/source-sha` or equivalent verified data.
3. Re-read the latest PR state before write operations.
4. Never blindly retry POST comment/task without knowing whether the prior request succeeded.
5. Use queues with backoff for transient errors and dead-letter/audit queues for persistent failures.
6. Never write secrets or entire private diffs/comments into webhook logs.

### 10.3. Per-API Idempotency

| Action | Retry risk | Mitigation |
| --- | --- | --- |
| `GET PR/comments/tasks/status` | Low write risk, but pagination/rate limits apply. | Short conditional caching; always re-read for merge decisions. |
| `POST comment` | Creates duplicate identical comments. | Use markers + look up existing comments before POST; store ID. |
| `POST task` | Creates duplicate tasks. | Fingerprint findings and inspect existing tasks. |
| `PUT task` | Resolves wrong task if finding changed. | GET task, check ID/owner/source SHA and policy before PUT. |
| `POST approve` | Records decision under authenticated identity. | Only humans decide; never auto-retry to accumulate approvals. |
| `POST/PUT build status` | Overwrites newer job's result. | Key on SHA/key/job attempt and enforce creator ownership. |

**Idempotency is more than avoiding HTTP errors:** A request may succeed on the server while the client times out before receiving the response. For POST comment/task, **GET to check for existing artifacts** before retrying; when uncertain, choose conditional updates rather than spamming duplicates.

## 11. Privacy and Safety When Bots Write to PRs

### 11.1. Separating Bot and Reviewer Identities

Maintain:

- **CI bot** using its own token scoped solely to publishing build statuses and comments/tasks as needed; never use a reviewer's personal token.
- **Human reviewers** using organization-authenticated identities to approve/request changes; never place their tokens in CI.
- **Repo/project admins** managing branch restrictions, merge checks, and permissions; never use admin tokens for routine jobs.
- **Webhook receivers** authorized to ingest events and call permitted APIs only, never carrying production deploy privileges.

### 11.2. Never Leaking Data

| Data | Protection |
| --- | --- |
| OAuth/API tokens | Secret store, rotation, absent from `curl -v`/screenshots/logs. |
| Scanner logs | Link to access-controlled pages; never paste stack traces containing PII/secrets into comments. |
| Security findings | Include detail appropriate for repo viewers; avoid leaking exploit secrets or customer data. |
| Fork PRs | Never run untrusted code on runners holding production secrets. |
| Bot comments | Include source SHA, policy ID, and evidence link; avoid phrasing that sounds like a human reviewed the code. |
| Approve rights | Ensure actions originate from real reviewers; never share identities/digital signatures. |
| Build statuses | Report actual outcomes only; never force SUCCESSFUL to pass a merge check. |

### 11.3. Merge Enforcement Requires More Than Bots

**Branch restrictions** can disallow direct pushes to `main`. **Merge checks** evaluate approvals, unresolved tasks, successful builds, and other rules. Whether Bitbucket Cloud **enforces** checks depends on plan and configuration; on some plans, checks only warn/advise.

Do not assume a PR with a "CI passed" comment or resolved tasks means Bitbucket will **block every improper merge**. Verify enforcement in a lab repo, restrict direct pushes, and enforce responsible human reviews.

## 12. Distinguishing Valid API Requests from Operation Outcomes

### 12.1. HTTP Response Codes to Know

| HTTP | Common meaning | Handling |
| --- | --- | --- |
| `200 OK` | Read/update/approve succeeded depending on endpoint. | Verify body, `id`, `state`, and SHA. |
| `201 Created` | New comment/task/status created. | Store ID, location, or key if returned. |
| `204 No Content` | DELETE approval/request changes succeeded. | Do not try parsing JSON from empty body. |
| `400 Bad Request` | Payload fails schema, state, line anchor, or required field rules. | Read error, fix request; do not endlessly retry identical payload. |
| `401 Unauthorized` | Wrong/expired/unauthenticated credential. | Check token type; never log tokens. |
| `403 Forbidden` | Missing permission/scope or disallowed action. | Check actor and scopes; never escalate to admin token to bypass. |
| `404 Not Found` | Wrong repo/ID/SHA, missing resource, or hidden by permissions. | Verify path, workspace, fork, and account. |
| `409 Conflict` | Resource state or concurrent update conflict, depending on endpoint. | Re-GET resource and reconcile before retrying. |
| `429 Too Many Requests` | Rate limit. | Respect Retry-After if present; backoff and limit concurrency. |
| `5xx` | Server or network error. | Retry with backoff, checking idempotency before re-POSTing. |

Not every endpoint returns the exact same set of HTTP codes; this table is a **diagnostic guide** and must be verified against specific endpoint responses and documentation.

### 12.2. Verify JSON Instead of Only Checking HTTP Status

After `GET PR`, check `state=OPEN`, `source.commit.hash`, and `destination.branch.name`. After `POST comment`, store comment `id`. After `POST task`, store task `id/state`. After `POST approve`, check that `participant.user` matches the intended actor. After `PUT build status`, re-GET by **commit SHA and key** to confirm `state`, `refname`, and `url`.

If the API returns 200 for the wrong repo or PR, the operation is still functionally broken. Never skip verifying inputs against responses.

## 13. Setting Operational Standards for Automation

### 13.1. Sample Rule Set

| Rule ID | Trigger | Bot action | Error-prevention guard |
| --- | --- | --- | --- |
| `docs-required` | Open PR with API changes. | Comment requesting docs/test description if missing. | Post at most one comment per PR+rule while finding holds. |
| `authz-test` | Scanner detects missing authz test. | Create task with source SHA and evidence. | Check current findings; avoid duplicate tasks. |
| `external-ci-tests` | CI job starts/ends. | POST INPROGRESS, PUT SUCCESSFUL/FAILED. | Exact SHA, key, build attempt, and actor. |
| `review-needed` | PR Ready, missing reviewers. | Notify or comment per policy. | Never auto-approve on behalf of reviewers. |
| `stale-ci-result` | PR source tip changed. | Discard old result, require re-run. | Compare source SHA before declaring current. |

### 13.2. Metrics to Track

- **Duplicate comments/tasks per PR:** measures noise from webhooks/retries.
- **Wrong-commit status incidents:** tracks reports attached to the wrong SHA.
- **Time to first actionable review:** checks whether bots route PRs to the right people.
- **Task false positive rate:** are tasks obsolete or misreported by scanners?
- **CI freshness lag:** elapsed time from new push to final status on the right SHA.
- **Rate-limit/error counts:** spots integrations lacking backoff or permissions.
- **Unauthorized write attempts:** monitors scope/permission errors to prevent reckless privilege creep.

Never use "number of bot comments posted" as a success KPI; the goal is **low noise, clear evidence, and intact controls**.

### 13.3. Checklist for Releasing a New Bot

1. Run **read-only** in a lab repo to verify endpoints and responses.
2. Provision dedicated least-privilege credentials with owner and rotation.
3. Enable **dry-run** logging intended requests without POSTing.
4. Enable write permissions for the lab repo only once approved.
5. Test duplicate webhooks, network timeouts, and commit A→B transitions mid-job.
6. Test 401/403/404/429/5xx in a controlled environment; never induce incidents in production.
7. Inspect the Bitbucket UI to confirm comments/tasks/statuses render accurately after each request.
8. Record audit logs: request ID if present, event source, PR/SHA, action, actor, and result.
9. Confirm branch restrictions and merge checks remain respected.
10. Build a rollback/killswitch to halt the bot if it spams or publishes inaccurate statuses.

## 14. Common Troubleshooting Table

| Symptom | Possible cause | Resolution direction |
| --- | --- | --- |
| API returns 401 | Using Basic API token as Bearer, or expired token. | Identify credential type, fix auth, never log secrets. |
| API returns 403 on approve | Missing `pullrequest:write` or user lacks review access. | Check actor/scopes; never impersonate others. |
| Comment POST succeeds but invisible on target PR | Wrong workspace/repo/PR ID or looking at wrong tab. | Re-GET PR, GET comments on exact path, verify comment ID. |
| Inline comment appears at top/bottom instead of line | Wrong `inline.from/to`, line outside diff. | Verify file/diff, use single-side anchor, inspect comment response. |
| Webhook creates multiple identical comments | Retries, multiple workers, missing idempotency. | Markers, GET before POST, store comment ID, key by rule/fingerprint. |
| Task resolved even though bug remains | Bot looked only at green status or stale commit results. | Check source SHA and evidence; human confirmation before resolving. |
| Task does not appear under comment | Payload linked wrong comment ID or created standalone task. | GET comment/task, inspect task's `comment` field. |
| Bot approval not counted as expected | Invalid account/role/merge checks; bots cannot replace real reviewers. | Read participant/merge checks; require genuine human review. |
| Author pushed new commits after approval | Approval reset workflow or review needs update. | Inspect latest diff, ask reviewer to re-review. |
| Build status POSTed but not visible on PR | Wrong SHA or `refname`, confused source fork/repo. | Compare PR source commit and status path. |
| PUT status rejected | Status created by different actor; wrong scope/permissions. | Use consistent integration identity or governed migration path. |
| Old job overwrote new job's status | Shared SHA/key without checking attempt ID. | Lock job and update rights; reject stale callbacks. |
| Green pipeline yet red Code Insights | Two separate result/gate systems. | Check each report/check individually; never equate statuses. |
| Merge check only warns | Enforcement disabled or unsupported by plan. | Check policy/plan; never claim PR is blocked. |
| Pagination causes bot to miss old tasks | Reading only first page of `/tasks` or `/comments`. | Follow `next` with safe bounds and proper permissions. |
| 429/timeout triggers spam | Retrying POST without checking whether creation succeeded. | Backoff and idempotency checks before retrying. |
| Fork PR fails to fetch right source commit | Script always reads same-named branch in destination repo. | Use PR's `source.repository` and `source.commit.hash`. |
| Logs contain tokens or sensitive data | Printed `Authorization` headers, scanner payloads, or diffs. | Revoke/rotate secrets, restrict logs, remediate exposed data. |

## 15. Hands-On Exercise: CI Bot Assisting Reviewers Without Auto-Approving

### 15.1. Environment

Private **lab** repository `training-team/checkout-lab`, fictional PR `#57` from `feature/APP-317-review` into `main`. Instructor grants **read-only** access for inspection and, if approved, a **dedicated bot credential** restricted to comment/task/status operations in the lab repo. A real reviewer uses their own account to practice approve/unapprove.

Never run labs against production repos. If lacking write permissions, complete **GET/dry-run** steps and record `NOT RUN — no authorized write credential`.

### Part A — Explore PR and Existing Data

1. GET the PR and record `state`, `source.branch.name`, `source.commit.hash`, and `destination.branch.name`.
2. GET comments/tasks/statuses, handling `next` where present.
3. Inspect the bot user and its granted permissions per API documentation.
4. Build a table of planned operations; mark which are read-only and which mutate state.

### Part B — Non-Duplicate Comments and Tasks

1. In the lab repo, simulate a PR missing testing instructions.
2. Bot POSTs a comment `[quality-bot:docs-check]` with clear instructions.
3. GET comments and store comment ID; replay the same mock webhook/event and confirm the bot **creates no duplicate**.
4. Create a task `[quality-bot:authz-test]` if lab code genuinely lacks authorization tests.
5. Record task ID and `state`; once the author finishes, an assigned person verifies tests before PUTting `RESOLVED`.

### Part C — Build Status on the Exact SHA

1. Capture full SHA **A** of the PR.
2. POST build status `external-ci-tests` with `INPROGRESS` and `refname` matching the source branch.
3. Run lab tests or use prepared real CI results.
4. PUT `SUCCESSFUL` or `FAILED` based on real results; re-GET status on **A**.
5. Push a new commit **B** in the lab; explain why A's status does not prove B.
6. Re-run tests on B and record status on **B**, without overwriting A's status.

### Part D — Intentional Approval

1. Reviewer opens the PR and reads the latest diff, comments, tasks, and CI.
2. If not ready, reviewer uses **Request changes** with appropriate rationale/tasks.
3. If ready, reviewer **personally decides** whether to approve.
4. In an authorized lab, the reviewer may call `POST /approve` with their own identity, then GET the PR to confirm `participant`.
5. To withdraw approval, the reviewer calls `DELETE /approve` using that same identity.
6. Confirm that a bot posting build statuses **never generates an approval**.

### Part E — Verify and Report

1. View the PR in Bitbucket to confirm comments, tasks, reviewers, and build statuses.
2. Cross-check branch restrictions/merge checks against PR state.
3. Simulate job A's callback arriving after job B and explain how the bot avoids posting the wrong status.
4. Mark actions `NOT RUN` if lacking live write permissions.
5. Propose at least one improvement to idempotency, logging, or permission isolation.

### Report Template

~~~text
Workspace/repository/PR: ...
Source -> Destination: ...
Source SHA A / B: ...
Bot identity / credential type / scopes: ...
API GET PR/comments/tasks/statuses: PASS / FAIL / NOT RUN
Comment marker and comment ID: ...
Duplicate webhook test result: ...
Task ID / state / resolution evidence: ...
Build status key / SHA / refname: ...
Actual CI result, build URL: ...
Reviewer identity and decision: ...
Approve/unapprove API: PASS / FAIL / NOT RUN
Merge checks and branch restrictions: ...
HTTP errors/rate limits (if any): ...
Secret or sensitive data risks: ...
Audit log / owner / next steps: ...
~~~

### Evaluation Rubric

| Criterion | Passing standard |
| --- | --- |
| **Endpoints** | Distinguishes Cloud REST v2 comments, tasks, approvals, and statuses. |
| **Permissions** | Uses appropriate scopes/credentials without sharing reviewer tokens. |
| **Comments** | POSTs useful comments in lab and prevents retry duplicates. |
| **Tasks** | Tasks have ID/owner and become RESOLVED only with evidence. |
| **Approvals** | Approvals reflect the authenticated identity's decision, never auto-generated from green CI. |
| **Build statuses** | Accurate SHA, key, refname, job, and real outcome. |
| **Races/idempotency** | Never lets job A post status/comments onto source B. |
| **Merge controls** | Never uses bots to bypass reviews, merge checks, or branch restrictions. |
| **Traceability** | Includes requests, responses, IDs, and empirical results; marks NOT RUN honestly. |

## 16. Key Takeaways

- **Bitbucket Cloud REST API v2** provides dedicated endpoint groups for **PR comments, tasks, approve/unapprove, request changes, and commit statuses**.
- Creating comments/tasks with `POST` can cause **duplicates** on webhook retries; use markers, fingerprints, pre-write checks, and store IDs.
- Task `RESOLVED` is not comment resolved status; never mark tasks complete without fix evidence.
- `POST /approve` and `POST /request-changes` record the **authenticated account's** decision, not authority to approve on behalf of others.
- **Build statuses bind to commit SHAs**; `refname` should be the source branch when linking to a PR. Never write job A's outcome onto SHA B.
- `POST` with the same status key can overwrite an older status on a commit; restrict update rights by **creator/admin**, alongside job ID and attempt ID.
- Code Insights reports, commit build statuses, PR tasks, approvals, and merge checks are **distinct**; one green layer never replaces the full review workflow.
- Enforce **least privilege, secret stores, auditing, idempotency, retry/backoff, and branch restrictions** so automation never weakens release safety.

## Official Reference Documentation

- [Atlassian Developer — Bitbucket Cloud REST API: Pullrequests (comments, tasks, approve)](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Atlassian Developer — Bitbucket Cloud REST API: Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/)
- [Atlassian Developer — Bitbucket Cloud REST API: Authentication, scopes](https://developer.atlassian.com/cloud/bitbucket/rest/)
- [Atlassian Developer — Bitbucket Cloud REST API: Introduction, filtering, pagination](https://developer.atlassian.com/cloud/bitbucket/rest/intro/)
- [Atlassian Developer — Updating commit status permissions](https://developer.atlassian.com/cloud/bitbucket/bitbucket-api-changes-commit-status/)
- [Atlassian Support — Mention a user in PR comment via API](https://support.atlassian.com/bitbucket-cloud/kb/how-to-tag-a-user-in-a-comment-using-pull-request-api-in-bitbucket-cloud/)
- [Atlassian Support — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/)
- [Atlassian Support — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian Support — Variables and secrets in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian Support — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian Support — Event payloads for webhooks](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [Atlassian Developer — Code Insights Reports API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/)
