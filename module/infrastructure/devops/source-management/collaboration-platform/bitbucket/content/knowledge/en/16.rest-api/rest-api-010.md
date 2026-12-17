# Designing Automation with Pre-Mutation State Checks

A Bitbucket bot can receive a webhook, read a pull request (PR), and then **merge**, **edit metadata**, **delete a branch**, or **stop a pipeline**. These actions are convenient, yet error-prone if the bot merely receives a notification and immediately sends `POST`/`PUT`/`DELETE`: the PR may have been declined, someone else may have pushed a new commit, a review may have been withdrawn, the destination branch may have moved, a CI job may still be running, or the webhook event may have been delivered twice. The solution is designing **automation with pre-mutation state checks** (*read–check–write–verify*), combining server-side checks, concurrency handling, and audit logging.

This lesson belongs to the **REST API** chapter of the **COLLABORATION_BITBUCKET** module. Learners apply Bitbucket across workspace collaboration, Git repositories, permissions, branches, PR/code review, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls before releasing team code changes.

> **Important rule:** A `GET` returning "PR is mergeable" reflects **only the state at the moment of the read**. Before writing, the bot must verify the right repository/PR/commit and business preconditions; when sending a write command, **Bitbucket remains the final authority** based on permissions, Git conflicts, and active merge checks. **Never treat a preflight GET as a transaction lock, and never blindly retry a POST with side effects.**

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **read-only** REST API actions from **state-mutating** actions on Bitbucket.
2. Design a flow of **receive event → GET latest state → evaluate policy → dry-run → conditional write → verify**.
3. Check **PR state, draft, queued, source/destination branches, commit SHA, reviews, builds, and mergeability** before merging.
4. Call **Bitbucket Cloud REST API v2** to read PRs, branch refs, and the **`mergeability/checks`** endpoint.
5. Understand **TOCTOU (time-of-check to time-of-use)** limits, optimistic concurrency, and server-side safeguards.
6. Choose **idempotent/reconcile** strategies when webhooks arrive twice, APIs time out, or merges are queued.
7. Distinguish **Cloud 200/202/409** and merge queue processing; verify final state via task/status endpoints.
8. Design targeted checks for **PR metadata, branch deletion, Pipeline stopping, merge permissions, and branch restrictions**.
9. Distinguish **Bitbucket Data Center REST API** from Cloud, especially `version` and merge-check endpoints.
10. Create a safety checklist, run sandbox tests, and maintain audit/rollback tracking.

## 2. Architectural Pattern: Read – Check – Write – Verify

### 2.1. Why Not Mutate Immediately Upon Receiving an Event?

Suppose a system receives a `pullrequest:approved` webhook and is programmed "whenever approved, merge the PR." Between event generation and bot execution:

- New commits may have arrived on the **source branch**.
- Another reviewer may have selected **Request changes** or withdrawn approval.
- A security scan pipeline may have shifted from **SUCCESSFUL** to **FAILED**.
- The PR may have been **Merged**, **Declined**, or moved back to **Draft**.
- The **destination branch** may have changed, introducing new conflicts/merge checks.
- The bot account may no longer hold merge permission.

Thus, **a webhook is only a signal to re-check**, never a command to mutate the system.

### 2.2. Safe Flow Diagram

~~~mermaid
flowchart TD
    A["Webhook / schedule / user request"] --> B["Authenticate event, filter repository"]
    B --> C["Persist job durably and deduplicate"]
    C --> D["GET latest state from Bitbucket"]
    D --> E{"Right target, SHA, and policy?"}
    E -->|"No"| F["SKIPPED / BLOCKED + reason"]
    E -->|"Unclear"| G["Bounded RETRY_READ or escalate to human"]
    E -->|"Yes"| H["Dry-run / approval for risky actions"]
    H --> I{"Write permitted?"}
    I -->|"No"| F
    I -->|"Yes"| J["Write API with least privilege"]
    J --> K["Re-read state / task status"]
    K --> L{"Actual effect achieved?"}
    L -->|"Yes"| M["COMPLETED + audit"]
    L -->|"No"| N["PENDING / RECONCILE / ERROR"]
    N --> D
~~~

**Six design principles:**

1. **Read the true source of truth:** fetch PR state live from Bitbucket, not just from webhook payloads or caches.
2. **Compare expectations before writing:** confirm the exact repo, PR ID, target branch, and approved commit SHA.
3. **Distinguish "eligible under team policy" from "Bitbucket will accept the command":** bots may be stricter than server merge checks, but **never weaker than policy**.
4. **Minimize write privileges:** the bot token must hold only the required scopes/branch permissions.
5. **Prevent duplicates and races:** jobs need identity, idempotency, and concurrency handling.
6. **Verify post-conditions:** HTTP 200/202 does not always mean the final business outcome succeeded; re-read to verify.

## 3. Classifying Actions and Risk Levels

| API Group | Cloud Example | Impact | Recommended Design |
| --- | --- | --- | --- |
| **Read-only** | `GET /pullrequests/{id}` | Does not alter PR | Bounded retries, short caching where appropriate |
| **Read-only** | `GET /refs/branches/{name}` | Reads branch head SHA | Re-check immediately before critical actions |
| **Read-only** | `GET /pullrequests/{id}/mergeability/checks` | Reads mergeability check outcomes | Handle `status/required/blocking` and API errors clearly |
| **Create object** | `POST /pullrequests`, `POST /refs/branches` | Creates new PR/branch | Deduplicate by business key; handle uncertain outcomes |
| **Update** | `PUT /pullrequests/{id}` | Edits title, description, reviewers... | Read-before-write, avoid overwriting others, post-verify |
| **Review action** | `POST /approve`, `DELETE /approve` | Alters caller's review state | Verify exact account/commit and intent |
| **Merge** | `POST /pullrequests/{id}/merge` | Updates destination branch, may close source | Approvals, SHA pinning, merge checks, and task-status |
| **Close proposal** | `POST /decline` | Closes PR without merging | Requires clear decision; never use instead of Request changes |
| **Delete** | `DELETE /refs/branches/{name}` | Deletes remote branch | Branch allowlist, verify merged/unused, separate confirmation |
| **Stop run** | `POST /pipelines/{uuid}/stopPipeline` | Requests Pipeline stop | Check current state and permissions; do not treat 204 as instant stop |
| **Change policy** | `PUT/DELETE /branch-restrictions/{id}` | Alters branch protection | Admin workflow, before/after diff, change approval |

Paths in the table are **illustrative suffixes**, not full URLs; each endpoint has distinct methods, paths, scopes, and schemas. **Do not use `PUT` out of habit** on an API whose documentation only supports `POST`.

## 4. Cloud REST API, Data Center, and Authentication

### 4.1. Two Platforms with Different URLs and Schemas

| Item | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| API base URL | `https://api.bitbucket.org/2.0` | `https://<instance>/rest/api/latest` or specific version |
| Repo identifier | `{workspace}/{repo_slug}` | `{projectKey}/repos/{repositorySlug}` |
| Read PR | `GET /repositories/{w}/{r}/pullrequests/{id}` | `GET /projects/{p}/repos/{r}/pull-requests/{id}` |
| Check mergeability | `GET .../pullrequests/{id}/mergeability/checks` | `GET .../pull-requests/{id}/merge` |
| Execute merge | `POST .../pullrequests/{id}/merge` | `POST .../pull-requests/{id}/merge` |
| Conflict detection | SHA and policy; do not assume Cloud API has a `version` param like Data Center | PR has `version` field; update/merge APIs take version per endpoint |
| Async merge state | Cloud `202` + `Location` / task-status; merge queue if enabled | Varies by Data Center version/API; do not use Cloud task-status |
| Auth scheme | OAuth 2.0, repository/workspace tokens, API tokens by type | Personal access tokens or instance-supported mechanisms |

**Never** call `/2.0/repositories/...` on Data Center or `/rest/api/latest/projects/...` on Cloud. Even for the same "pull request" concept, JSON fields and permissions differ.

### 4.2. Tokens and Scopes

For Cloud examples using an **OAuth access token** or Bearer-capable access token:

~~~bash
# Read-only example; token must be injected from a secret manager
curl --fail-with-body --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/shop-team/checkout-api/pullrequests/42"
~~~

**Do not confuse token types:** an Atlassian account API token may use a different auth mechanism from a repository/workspace access token. Atlassian also requires OAuth 2.0 REST requests to use `api.bitbucket.org` with a Bearer access token starting **04/05/2026**. Pick the right method for your token type and official authentication docs.

Per Cloud REST API:

- **GET PR** and **GET mergeability/checks** require PR read permissions, e.g., OAuth/Connect scope `pullrequest`; Forge/scoped tokens require `read:pullrequest:bitbucket`.
- **POST merge** requires PR write permissions, e.g., `pullrequest:write` (OAuth/Connect) or the PR read/write scopes specified by the API.
- **GET branch** requires repository read permissions.
- **Modifying branch restrictions** requires repository admin permissions; never grant to an ordinary merge bot.
- **Posting build statuses** and **calling Pipelines** have dedicated scopes.

**Token scopes do not override repository permissions and branch restrictions.** A token with PR write scope whose account/app is forbidden from merging into `main` still cannot bypass those protections.

### 4.3. Protecting Credentials and Response Data

- Pass tokens via the **Authorization header** over HTTPS; never place tokens in query strings.
- Use a **dedicated bot token** with minimal scopes and a reasonable expiration.
- Never print tokens in CI logs or commit raw sensitive response headers to source repositories.
- Configure repository/destination branch allowlists on the **bot side**.
- Separate **read-only preflight** credentials from mutation credentials when your security model permits.
- Automation authorized to alter policies or merge requires audit trails and change-approval processes.

## 5. Pattern for Reading PR State Before Mutating

### 5.1. Fetching the PR and Checking Core Fields

Cloud API:

~~~text
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}
~~~

Example:

~~~bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer $BB_TOKEN" \
  -H "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/shop-team/checkout-api/pullrequests/42"
~~~

The PR object may include fields such as:

~~~json
{
  "id": 42,
  "title": "PAY-247: validate coupon expiry",
  "state": "OPEN",
  "draft": false,
  "queued": false,
  "source": {
    "repository": {"full_name": "shop-team/checkout-api"},
    "branch": {"name": "feature/PAY-247-discount"},
    "commit": {"hash": "1111111111111111111111111111111111111111"}
  },
  "destination": {
    "repository": {"full_name": "shop-team/checkout-api"},
    "branch": {"name": "main"},
    "commit": {"hash": "2222222222222222222222222222222222222222"}
  },
  "reviewers": [],
  "participants": []
}
~~~

This is **abbreviated mock JSON created for this lesson**, not a complete response. The 40-character hashes are placeholders, **not real commit SHAs**.

**Preconditions for PR 42:**

1. PR belongs to the **right repository**, ID, and authorized purpose.
2. `state === "OPEN"`; `MERGED` and `DECLINED` are terminal states and cannot be merged again.
3. `draft === false`; a Draft PR is not ready to merge.
4. `queued` indicates whether a merge operation is already pending; if `true`, follow the queue flow without starting a new merge job.
5. `source.branch.name` and `destination.branch.name` comply with policy.
6. **Source commit SHA** matches what reviewers/CI inspected. If the SHA changed, require **re-review**, never reusing approvals/builds from an old commit.
7. **Destination commit SHA** is re-read because `main` can move, affecting conflicts and merge results.

### 5.2. Pin Repository ID as Well, Not Just PR ID

PR `#42` in repository `A` is not PR `#42` in repository `B`. An identifier key should include:

~~~text
workspace ID / repository UUID / PR ID
source repo ID + source branch + source SHA
destination repo ID + destination branch + destination SHA
business request ID / approval record
~~~

Especially in fork workflows, **source repository can differ from destination repository**. Do not force the two repository fields to match if the team permits fork PRs; instead, match against an approved repo/fork allowlist.

## 6. Reading Branch Head to Prevent Using Stale Snapshots

Cloud:

~~~text
GET /2.0/repositories/{workspace}/{repo_slug}/refs/branches/{name}
~~~

Example reading `main`:

~~~bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/shop-team/checkout-api/refs/branches/main"
~~~

For branches containing `/`, such as `feature/PAY-247-discount`, URLs must be **properly percent-encoded** when placed in the path. In Node.js, use `encodeURIComponent(branchName)` rather than concatenating raw user input into the URL.

Fields to inspect:

~~~json
{
  "name": "main",
  "type": "branch",
  "target": {
    "hash": "2222222222222222222222222222222222222222"
  }
}
~~~

**Two simultaneous checks:**

- PR `source.commit.hash` and `destination.commit.hash` describe the snapshot attached to the PR.
- Branch ref `target.hash` describes the **current head** of that branch at the time of GET.

If the current head differs from the approved value, the bot must **stop, re-read the PR, and re-evaluate policy**, never merely updating `EXPECTED_SHA` in config to push it through. A new SHA could contain unreviewed code or break compatibility with the destination branch.

## 7. Reading Mergeability Checks Directly on Bitbucket Cloud

### 7.1. Key Preflight Endpoint

Atlassian Cloud REST API provides:

~~~text
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/mergeability/checks
~~~

Example:

~~~bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer $BB_TOKEN" \
  -H "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/shop-team/checkout-api/pullrequests/42/mergeability/checks"
~~~

This endpoint simulates the checks Bitbucket runs during a merge **without performing the merge**. Per official documentation, it can return:

| Check type | Purpose |
| --- | --- |
| `pullrequest_state_check` | Is the PR Open/Ready and eligible by lifecycle? |
| `current_user_permission_check` | Does the **API caller account** have permission to merge into destination? |
| `git_mergeability_check` | Can it merge cleanly in Git without conflicts? |
| `standard_merge_check` | Configured built-in branch restrictions/merge checks |
| `custom_pre_merge_check` | Enabled Forge custom pre-merge check results |
| `custom_on_merge_check` | Custom checks running at merge time, if any |
| `merge_queue_check` | Destination queue state when merge queue is enabled |

**Unconfigured checks may be completely absent** from the response; never interpret "no security check row present" as "security check passed."

### 7.2. Reading `status`, `required`, and `blocking`

The response is a collection `values[]`, each item having `type` and schema fields. Documentation states `blocking` indicates whether the check currently prevents merging, while `required` describes contextual obligation. Evaluate **`type`, `status`, `required`, `blocking`** alongside the actual schema.

**Simplified example, purely for explanation:**

~~~json
{
  "values": [
    {
      "type": "pullrequest_state_check",
      "status": "PASSED",
      "required": true,
      "blocking": false
    },
    {
      "type": "current_user_permission_check",
      "status": "PASSED",
      "required": true,
      "blocking": false
    },
    {
      "type": "standard_merge_check",
      "status": "FAILED",
      "required": true,
      "blocking": true
    }
  ]
}
~~~

**Do not hardcode that every response contains only these three items** or impose an illustrative shape onto new schemas. Beyond `FAILED`, a check may be unknown or still computing. If the bot does not recognize a status, **fail closed** for high-risk actions.

### 7.3. Never Treat the Response as an Atomic Guarantee

Atlassian explicitly notes:

- `mergeability/checks` **is not the entirety** of conditions evaluated during an actual merge; certain constraints can only be evaluated at merge time.
- If **custom merge checks** are configured yet results cannot be retrieved, the API may return **500**.
- A **queued** PR may return only PR state and queue checks without recomputing every other check.
- Absence of `merge_queue_check` when no queue is configured is normal.
- A **failed** check is not necessarily **blocking** if it is **recommended**.

Therefore: **GET 200 does not mean the PR is eligible to merge**. The bot must evaluate every check and organizational policy, while still letting **POST merge** enforce server-side guards.

### 7.4. What Else to Check Beyond Mergeability?

Before sensitive merge actions, also read:

~~~text
GET /repositories/{workspace}/{repo_slug}/pullrequests/{id}/statuses
GET /repositories/{workspace}/{repo_slug}/pullrequests/{id}/activity
GET /repositories/{workspace}/{repo_slug}/pullrequests/{id}/commits
GET /repositories/{workspace}/{repo_slug}/branch-restrictions
~~~

- `statuses` returns commit/build statuses associated with the PR. Check the status of the **latest commit**, not an old build.
- `activity` holds comments, approvals, and change requests to explain decisions.
- `commits` lists PR history; deleted branches can affect commit listings.
- `branch-restrictions` helps audit branch configuration, though a merge-only bot should not modify policies.

**Do not use `reviewers.length` as approval count**, nor `task_count` as unresolved task count: read actual review/task states or corresponding mergeability checks.

## 8. Merge Checks Are Policies, Not Absolute Blocks on Every Plan

In Bitbucket Cloud:

- Free/Standard may **show warnings** for approvals, unresolved tasks, and build status.
- Premium provides **Prevent a merge with unresolved merge checks** to enforce blocking when rules fail, if enabled.
- Premium **does not auto-enforce** merely because a workspace upgraded.
- Custom Forge checks can be marked `required` on Premium.
- Branch restrictions limit **push/merge permissions** and must be configured separately.

| Case | UI/REST presentation | Correct bot behavior |
| --- | --- | --- |
| PR Open, Ready, missing 2 approvals | Standard check may only warn | **Do not merge** if team policy requires 2 approvals, even if server does not enforce |
| Premium, required successful build failed | Check blocks per configuration | **Do not merge**; investigate CI |
| PR Draft | Not ready to merge | Do not automatically mark Ready to skip review |
| PR has Changes requested | A reviewer objected | Require resolution; do not rely on total approval count |
| Source SHA changed | Code differs from approved version | Stop and re-review/re-test |
| Destination `main` changed | New base may introduce conflicts | Re-evaluate Git mergeability and CI policy |
| Missing Forge security check required by policy | Check may be unconfigured | Report **POLICY_MISSING**, never treat as PASSED |
| Bot lacks merge permission | `current_user_permission_check` fails | Report missing permission; never auto-escalate |

**Operational rule:** organizational policy can be stricter than built-in merge checks; if the product/plan only warns, **the bot itself must refuse the action**, while admins protect branches and bot permissions to prevent bypasses.

## 9. **Read-Only** Preflight Example in Node.js

The following example is **illustrative documentation**, running on Node.js with `fetch` (Node.js 18+). It performs **GET only**, never merges, never edits the PR, and contains no hidden write paths. Targets are supplied via environment variables rather than copied from untrusted webhooks.

### 9.1. Execution Requirements

~~~text
BB_TOKEN                 = Read-only PR/repository Bearer token
BB_WORKSPACE             = shop-team
BB_REPO                  = checkout-api
BB_PR_ID                 = 42
EXPECTED_SOURCE_BRANCH   = feature/PAY-247-discount
EXPECTED_SOURCE_SHA      = 40-char reviewed SHA
EXPECTED_DEST_BRANCH     = main
EXPECTED_DEST_SHA        = Destination branch SHA approved at planning time
~~~

Variables prefixed with `EXPECTED` must come from a separate approval/decision record; **never populate them from a webhook SHA and treat it as approved**. In practice, also include repository UUID and source repository ID for forks.

### 9.2. `preflight.mjs` Code

~~~javascript
// Node.js 18+. GET ONLY; no write API calls.
const requiredEnv = [
  "BB_TOKEN", "BB_WORKSPACE", "BB_REPO", "BB_PR_ID",
  "EXPECTED_SOURCE_BRANCH", "EXPECTED_SOURCE_SHA",
  "EXPECTED_DEST_BRANCH", "EXPECTED_DEST_SHA"
];
for (const name of requiredEnv) {
  if (!process.env[name]) throw new Error("Missing variable: " + name);
}

const token = process.env.BB_TOKEN;
const workspace = encodeURIComponent(process.env.BB_WORKSPACE);
const repo = encodeURIComponent(process.env.BB_REPO);
const id = Number(process.env.BB_PR_ID);
if (!Number.isInteger(id) || id < 1) throw new Error("Invalid PR id");

const origin = "https://api.bitbucket.org";
const base = "/2.0/repositories/" + workspace + "/" + repo;
const prPath = base + "/pullrequests/" + id;

async function getJson(path) {
  // Only allow requests to the exact Bitbucket Cloud API origin.
  const url = new URL(path, origin);
  if (url.origin !== origin || !url.pathname.startsWith("/2.0/")) {
    throw new Error("Unexpected API URL");
  }
  const resp = await fetch(url, {
    method: "GET",
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json"
    },
    redirect: "error",
    signal: AbortSignal.timeout(10000)
  });
  if (!resp.ok) {
    throw new Error("GET failed: HTTP " + resp.status);
  }
  return resp.json();
}

function requireMatch(actual, expected, label) {
  if (actual !== expected) {
    throw new Error("Preflight mismatch: " + label);
  }
}

async function main() {
  const pr = await getJson(prPath);
  requireMatch(pr.id, id, "PR id");
  requireMatch(pr.state, "OPEN", "PR state");
  requireMatch(pr.draft, false, "PR draft flag");
  if (pr.queued === true) throw new Error("PR already queued");
  requireMatch(
    pr.source?.branch?.name,
    process.env.EXPECTED_SOURCE_BRANCH,
    "source branch"
  );
  requireMatch(
    pr.destination?.branch?.name,
    process.env.EXPECTED_DEST_BRANCH,
    "destination branch"
  );
  requireMatch(
    pr.source?.commit?.hash,
    process.env.EXPECTED_SOURCE_SHA,
    "source SHA"
  );
  requireMatch(
    pr.destination?.commit?.hash,
    process.env.EXPECTED_DEST_SHA,
    "PR destination SHA"
  );

  // Verify current destination HEAD ref.
  const branchPath = base + "/refs/branches/" +
    encodeURIComponent(process.env.EXPECTED_DEST_BRANCH);
  const branch = await getJson(branchPath);
  requireMatch(
    branch.target?.hash,
    process.env.EXPECTED_DEST_SHA,
    "current destination HEAD"
  );

  // Inspect Bitbucket's current mergeability state.
  const checks = await getJson(prPath + "/mergeability/checks");
  if (!Array.isArray(checks.values) || checks.values.length === 0) {
    throw new Error("Mergeability response missing checks");
  }
  const essential = new Set([
    "pullrequest_state_check",
    "current_user_permission_check",
    "git_mergeability_check"
  ]);
  const presentTypes = new Set(checks.values.map((c) => c.type));
  for (const type of essential) {
    if (!presentTypes.has(type)) {
      throw new Error("Expected mergeability check missing: " + type);
    }
  }

  // STRICT illustrative policy: reject any check not PASSED,
  // even advisory warnings. Add organization-specific policy checks too.
  const notPassed = checks.values.filter((c) => c.status !== "PASSED");
  if (notPassed.length > 0) {
    console.log("Checks requiring attention:", notPassed.map((c) => ({
      type: c.type,
      status: c.status,
      required: c.required,
      blocking: c.blocking
    })));
    throw new Error("Preflight not approved by conservative policy");
  }

  console.log(JSON.stringify({
    decision: "READ_ONLY_PREFLIGHT_PASSED",
    pr: id,
    sourceSha: pr.source?.commit?.hash,
    destinationSha: branch.target?.hash,
    checks: checks.values.length,
    warning: "No mutation performed; conditions can change"
  }, null, 2));
}

main().catch((err) => {
  console.error("PRECHECK_BLOCKED:", err.message);
  process.exitCode = 2;
});
~~~

**Understanding the code:**

- The code sends no `POST`/`PUT`/`DELETE`, making it safer to test with read-only tokens.
- It intentionally requires specific **core checks to exist**, then requires every check to return `PASSED`. This is a **conservative illustrative policy stricter than the server**, not a contract that "every repository always has that exact check set."
- With **merge queue/queued** PRs, some checks are not evaluated; the code intentionally halts and defers to a dedicated queue workflow.
- Some conditions sit outside mergeability; production implementations must also read policies, approvals, specific CI statuses, and match **target repo UUID**, especially with forks.
- `redirect: "error"` prevents tokens from accidentally leaking to another origin via redirects during GET.
- If the endpoint is unavailable in your instance/account context, **never assume checks passed**; consult product documentation for the right reading mechanism.

### 9.3. Running in a Practice Environment

Run with organization-provisioned environment variables. Example in Bash:

~~~bash
export BB_WORKSPACE="shop-team"
export BB_REPO="checkout-api"
export BB_PR_ID="42"
export EXPECTED_SOURCE_BRANCH="feature/PAY-247-discount"
export EXPECTED_DEST_BRANCH="main"

# Enter exact 40-char SHAs from the approval record; never copy mock values.
export EXPECTED_SOURCE_SHA="<approved-source-sha>"
export EXPECTED_DEST_SHA="<approved-destination-sha>"

# BB_TOKEN must be injected by a secret manager; never type real tokens into docs.
node preflight.mjs
~~~

**Never use `<...>` placeholders verbatim as real data.** If variables are missing or SHAs mismatch, the script exits non-zero without altering Bitbucket. CI jobs should record failure reasons in token-stripped logs.

## 10. When May POST Merge Be Called?

### 10.1. External Approval Conditions Outside the Script

Do not append `fetch(..., {method:"POST"})` to the bottom of `preflight.mjs`. Maintain a **separate job/phase** with:

1. **Change request ID** and approval decision authorizing the merge (who, which PR, which SHA).
2. Fixed allowlist of **approved repositories/destination branches**.
3. Least-privilege write token scoped exclusively to the write job.
4. **Immediate re-check before POST**, never reusing a preflight result cached minutes earlier.
5. Guard preventing **two workers from merging the same PR**.
6. Post-verification for `200`, `202`, `409`, timeouts, or network failures.

### 10.2. Cloud Endpoint and Payload

~~~text
POST /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}/merge
~~~

Illustrative payload for **`merge_commit` strategy**:

~~~json
{
  "type": "pullrequest",
  "merge_strategy": "merge_commit",
  "close_source_branch": false,
  "message": "Merge PAY-247 after approved checks"
}
~~~

**Call only in test repositories or for approved actions.** The API allows selecting a merge strategy per repository settings; options such as `squash`, `rebase_merge`, or others depend on branch settings. Never hardcode a strategy disabled by admins.

Example **`curl` performs a real WRITE** — never run against a production PR just to inspect output:

~~~bash
# ONLY EXECUTE AFTER LATEST PRECHECK PASSES AND AUTHORIZATION IS GRANTED.
curl --fail-with-body --silent --show-error \
  --request POST \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests/$BB_PR_ID/merge" \
  --header "Authorization: Bearer $BB_WRITE_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{
    "type": "pullrequest",
    "merge_strategy": "merge_commit",
    "close_source_branch": false,
    "message": "Merge after approved checks"
  }'
~~~

In production, send `POST` via a **controlled write function** with request logging, a per-PR lock, and status handling. **Never use default `curl --retry` on POST merge** as it can resend when the prior outcome is unknown.

### 10.3. Cloud Merge Responses Are Not Just 200

Per Cloud REST API:

| HTTP result | Meaning | Bot action |
| --- | --- | --- |
| `200 OK` | API reports synchronous merge completion | Re-read PR; verify `state=MERGED` and merge commit |
| `202 Accepted` | Asynchronous merge or PR entered **merge queue** | Extract URL from `Location` header, **poll task-status** per docs |
| `400 Bad Request` | Invalid request/payload/strategy or rejected condition | Do not retry verbatim; inspect detailed error |
| `401/403` | Missing authentication or permission | Stop; never self-escalate permissions |
| `409 Conflict` | State/condition changed or contention | **Re-GET PR/checks**; never force-retry merge |
| `503` / timeout | Uncertain whether merge occurred | **Reconcile state before retrying** |

When the destination has an **active merge queue**, Cloud returns `202` and a `Location` pointing to task-status **even when querying `async=false`**. Resending `POST merge` for an already-queued PR may return the same task path; however, never rely on that to design blind retries across all environments.

### 10.4. Polling Task-Status and Verifying Final State

Format:

~~~text
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{id}/merge/task-status/{task_id}
~~~

Response may be:

~~~json
{
  "task_status": "PENDING",
  "links": {
    "self": {
      "href": "https://api.bitbucket.org/2.0/repositories/shop-team/checkout-api/pullrequests/42/merge/task-status/example-task-id"
    }
  }
}
~~~

Or upon completion:

~~~json
{
  "task_status": "SUCCESS",
  "merge_result": {
    "id": 42,
    "state": "MERGED"
  }
}
~~~

**Important:** `202` does not mean merged. A prolonged `PENDING` or expired task ID requires investigation; per Cloud documentation, **unknown/expired task IDs may return PENDING**, so never poll forever. Always cap poll count and job timeout, and re-read `GET PR`; if still ambiguous, transition to **RECONCILE/NEEDS_ATTENTION**, never reporting false success.

## 11. Concurrency Races (TOCTOU) and Risk Mitigation

### 11.1. The Gap Between GET and POST

~~~mermaid
sequenceDiagram
    participant A as Bot A
    participant B as Bitbucket Cloud
    participant U as Developer B
    A->>B: GET PR (source SHA = X)
    A->>B: GET mergeability/checks (PASSED)
    U->>B: Push source SHA = Y
    A->>B: POST merge (intending to merge X)
    B-->>A: Evaluates conditions and handles per current state
    A->>B: GET PR to reconcile outcome
~~~

The window between the final check and the write command is **TOCTOU**. One GET cannot freeze a branch across the entire network round-trip.

### 11.2. Mitigation Measures

1. **Pin SHAs:** approval records store source/destination SHAs; re-check immediately before POST.
2. **Enable server-side merge checks:** approvals, successful builds on last commit, tasks, Changes requested, custom required checks.
3. **Enable reset approvals** when the source branch changes, if Cloud plan/branch settings allow and risk warrants it.
4. **Restrict direct pushes** to `main`, since local merges pushed directly bypass PR merge checks.
5. **Per-resource mutex/lease:** prevent two bot workers in your system from acting on the same PR/branch concurrently.
6. **Separate approvers from executors** for risky actions; confirmation records must bind to SHA.
7. **Post-verify + reconciliation:** after POST, re-read the PR and inspect the actual merge commit/branch head.

**Never claim `GET mergeability/checks` locked the PR or acts as compare-and-swap.** It is an informational read, not an atomic conditional write.

### 11.3. ETag and If-Match: Use Only If Supported by the Endpoint

HTTP provides conditional mechanisms like `ETag` and `If-Match`, yet **not every Bitbucket Cloud POST/PUT** documents support for them. Never attach an `If-Match` header and claim it prevents stale writes unless that Cloud endpoint explicitly defines those semantics.

If a specific API supports **version, ETag, or conditional updates**, use the exact documented field/header and handle `409/412`. If **unsupported**, combine:

- Snapshot comparison immediately prior to write.
- Server permissions and enforced merge checks.
- Application-side locks/queues.
- Result verification and compensating actions if needed.

This is a core automation design boundary, not a `curl` or network speed issue.

## 12. Idempotency: Duplicate Events Must Not Mutate Twice

### 12.1. Why Can Webhooks and Scheduled Jobs Run Repeatedly?

- Bitbucket may redeliver webhooks after delivery failures.
- Consumers/queues may replay jobs after crashes.
- One PR can legitimately emit multiple update events.
- Users may trigger a manual run while a bot is already processing.
- A prior POST may have succeeded while the client timed out before receiving the response.

**Idempotent behavior** means re-running the same **business intent** causes no unintended extra side effects.

### 12.2. Job Data Pattern

~~~json
{
  "job_key": "shop-team/checkout-api:PR-42:merge:source-sha-X",
  "action": "MERGE_PR",
  "repository": "shop-team/checkout-api",
  "pr_id": 42,
  "expected_source_sha": "1111111111111111111111111111111111111111",
  "expected_destination_sha": "2222222222222222222222222222222222222222",
  "decision_id": "approval-2026-247",
  "state": "PLANNED"
}
~~~

This structure is an **application-managed illustration**, not a Bitbucket API schema. In production, a unique constraint on `job_key` or a record lock prevents creating two jobs for the same intent.

### 12.3. State Machine for Automation

~~~text
NEW
  -> VALIDATING
  -> BLOCKED (conditions unmet)
  -> READY (SHA, policy, and approvals match)
  -> SUBMITTED (mutation command sent)
  -> PENDING (merge/task queue unfinished)
  -> COMPLETED (re-read verified effect achieved)
  -> RECONCILE (uncertain outcome, re-read before retry)
  -> FAILED (confirmed error, stop auto-writing)
~~~

A `RECONCILE` job **is not a reason to send another POST**. For example, on merge timeout: read the current PR first. If already `MERGED` with the right commit, mark `COMPLETED`; if still `OPEN` and queued, poll the queue; if SHA or permissions changed, transition to `BLOCKED`/re-evaluate.

### 12.4. Webhook Event ≠ Business Operation

Webhook header IDs help correlate requests, yet idempotency keys should reflect the **target object and intent**:

~~~text
repo UUID + PR id + action + expected source SHA + decision id
~~~

Do not use `PR ID` alone because a PR can have multiple revisions and multiple valid actions. Do not rely solely on `X-Request-UUID` because the same event may be re-sent or triggered from another source; a correlation key does not protect all business side effects by itself.

## 13. Other Mutating Operations Also Need State Checks

### 13.1. Updating PR Metadata

**Scenario:** a bot adds a "CI report" line to the PR description. If it reads the description at 9:00 and sends `PUT` at 9:05, the author may have edited acceptance criteria in between. The bot risks overwriting valid edits.

**Approach:**

1. `GET PR`, reading title/description/reviewers and `updated_on`.
2. Compute **only the intended delta**; never copy the whole received object into an uncontrolled PUT body.
3. Re-read right before writing and compare against the initial snapshot.
4. If metadata changed, **abort or merge contents using explicit rules**, never blind-overwriting.
5. Use the update API per Atlassian's documented schema, permissions, and concurrency behavior.
6. `GET PR` post-check on the bot-edited portion, preserving before/after audit records.

**Prefer dedicated app properties/comments** if the goal is merely storing bot status rather than editing human-owned PR descriptions. When posting comments, prevent duplicate comments.

### 13.2. Creating Branches Safely

**Scenario:** a bot creates `release/2026-12` if it does not already exist.

1. `GET /refs/branches/release%2F2026-12`.
2. If `200`, compare base SHA/ownership: an existing branch **does not mean** the bot should overwrite it.
3. If `404`, distinguish "branch does not exist" from insufficient token permissions or wrong repository; verify the repo via GET.
4. Confirm the base branch/commit exists and belongs to an authorized repo.
5. `POST /refs/branches` with schema-valid JSON, handling conflicts if someone created the branch concurrently.
6. Re-GET the branch and verify head SHA/branch name after creation.

**Never force-update** a branch solely upon receiving `409`/"already exists". For release branches, a duplicate creation can be treated as "already done" **only when** contents and policy are genuinely equivalent.

### 13.3. Deleting Branches After Merge

This is a **high-risk** task. Do not simply check "branch older than 30 days" and send `DELETE`:

- Branch matches an **allowed deletion pattern**, never `main`, `develop`, or active release/hotfix branches.
- Verify the associated PR is **MERGED** and no other open PR uses that branch.
- Compare the current branch head SHA against the SHA approved for cleanup.
- Confirm no deployment, runner, or other task still depends on the ref.
- If the repository uses forks, submodules, tags, or retention policies, verify those constraints.
- Provide a **dry-run/report** to owners before bulk deletions.

**TOCTOU note:** Cloud branch DELETE must not be assumed to support "delete only if HEAD is still SHA X" unless the endpoint explicitly documents such conditional deletion. Without reliable conditional delete, restrict permissions and consider human-approved cleanup for sensitive branches.

### 13.4. Stopping Pipelines Only While Running

Cloud REST API:

~~~text
GET  /2.0/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}
POST /2.0/repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/stopPipeline
~~~

Per Atlassian documentation, POST stop returns **204 No Content** once it has **dispatched the stop signal**. `204` does not prove all steps stopped immediately.

**Before stopping:**

1. Read the pipeline by `uuid`, repository, target SHA, branch, and current state.
2. Confirm the pipeline is bot-managed/permitted to stop; a production deployment pipeline should not be stopped by an arbitrary PR webhook.
3. If already completed/stopped, **do not send another stop**; return "no action needed."
4. If still running, call `stopPipeline` per permissions, then poll `GET pipeline` to verify.
5. On `400`/`409` or timeout, re-check state before repeating.

**Self-hosted runners** may lag in reporting state when disconnected; inspect actual job/step logs and operational runbooks.

### 13.5. Changing Branch Restrictions and Merge Policies

A bot with repository admin rights can modify or delete branch restrictions. Before doing so:

- Read **all existing rules**, rule types, branch patterns, groups, and project/workspace inheritance.
- Compare expected state; never overwrite rules recently updated by another admin.
- Require out-of-band approval and a rollback plan.
- Post-verify saved rules and test on a sandbox PR.
- Never disable **Prevent a merge with unresolved merge checks** merely to push one PR through.

**Separate policy-admin bots from PR-merge bots** so no single account can both relax policies and merge its own PRs.

## 14. Pagination, Partial Responses, and Safe List Filtering

Cloud REST API returns paginated collections, for example:

~~~json
{
  "pagelen": 2,
  "values": [
    {"id": 41, "state": "OPEN"},
    {"id": 42, "state": "OPEN"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/shop-team/checkout-api/pullrequests?page=2"
}
~~~

**Never assume the first page is the entire result set.** When cleaning up branches, checking open tasks, or detecting duplicate PRs, missing subsequent pages can lead to wrong deletions or merges.

Per Atlassian documentation:

- Follow the **`next` field as an opaque URL**; never compute `page + 1` or guess cursor structure.
- Stop when `next` is absent, or upon hitting a defined safety cap.
- For API-returned URLs, **validate hostname/origin** before sending the Authorization header; never forward tokens to unfamiliar hosts.
- Use API-supported filters/queries, but never treat filters as an authorization boundary.
- If using **partial responses/`fields`**, never strip fields needed for policy checks just to save bandwidth.

Pseudocode example:

~~~text
url = initial list URL
while url exists:
  verify URL belongs to trusted Bitbucket API
  GET url with appropriate token
  validate response.values and schema
  process each item by stable key
  url = response.next (opaque)
  if maxPages/maxItems exceeded or error -> STOP/NEEDS_ATTENTION
~~~

**A list mutating during pagination** can yield duplicates or skipped items if ordering shifts. Use unique keys, checkpoints/reconciliation, or proper snapshots; never treat one scan as proof that state stays frozen forever.

## 15. Rate Limits, Timeouts, and Retries

Bitbucket Cloud enforces **API request limits** varying by resource type, authentication, and scaled rate limit eligibility; exact numbers can change. When throttled, you may receive `429 Too Many Requests`.

| Scenario | Handling principle |
| --- | --- |
| GET 429 | Bounded backoff with jitter; honor rate-limit/`Retry-After` headers if present |
| GET 503/timeout | Bounded retries when appropriate, track total elapsed time |
| POST/PUT/DELETE 409 | **Never retry immediately**; re-read object and identify conflict |
| POST merge timeout | **Uncertain whether write succeeded**; GET PR/task status first |
| POST create branch timeout | GET branch by name, compare SHA/metadata before deciding |
| API 401/403 | Stop and notify owner; never automatically switch to a stronger token |
| API 404 | Distinguish nonexistent object from restricted permissions or wrong path |
| API 500 reading mergeability | May mean custom check/merge queue unreachable; **never treat as PASSED** |

**Exponential backoff + jitter** prevents thundering herds of bots. Yet for **non-idempotent mutations**, backoff cannot answer **whether the first write succeeded**. The right workflow is **reconciling business state before retrying**.

### Never Choose Infinite Retries

An automation needs:

- Explicit max retry count and deadline.
- Distinction between **transient errors** and **permanent/policy errors**.
- Dead-letter queue or **NEEDS_ATTENTION** state for operator review.
- Correlation logs with `job_id`, `PR id`, `source SHA`, `HTTP status`, and request ID (if present).
- No spamming PR comments or creating duplicate Jira tickets on each retry.

## 16. HTTP Statuses and Post-Verification Decisions

| HTTP status | Possible meaning in Bitbucket Cloud | What to do |
| --- | --- | --- |
| `200 OK` | GET succeeded, update succeeded, or synchronous merge | Inspect body; if mutation, GET to verify post-conditions |
| `201 Created` | New object created | Record ID/location, re-GET by ID |
| `202 Accepted` | Action accepted but **not yet complete** | Read `Location`/task status, bounded polling |
| `204 No Content` | Action accepted with empty body | Re-GET object; do not parse empty JSON body |
| `400 Bad Request` | Bad input, invalid rule/method/payload | Fix request; do not retry verbatim |
| `401 Unauthorized` | Missing/expired/wrongly authenticated token | Stop, fix credential |
| `403 Forbidden` | Lacks required permission | Notify owner; do not bypass |
| `404 Not Found` | Wrong ID/path, nonexistent, or hidden by permissions | Verify target safely |
| `409 Conflict` | State changed or contention | Re-read, decide again |
| `412 Precondition Failed` | If endpoint supports conditional requests and condition failed | Re-read; never drop precondition blindly |
| `429 Too Many Requests` | Rate limit exceeded | Retry GET with backoff; mutations need idempotency check |
| `5xx` | Bitbucket/proxy/integration failure | Stop or reconcile; do not assume mutation definitely failed |

An API may return **endpoint-specific status codes** absent from this table; always check the endpoint's documentation and actual error body. **Never swallow exceptions and let the bot continue to the next write step.**

## 17. Bitbucket Data Center: Using `version` and Instance-Specific Merge Checks

Bitbucket Data Center REST API interfaces with an **organization-managed instance**. Common endpoints:

~~~text
GET  https://<instance>/rest/api/latest/projects/{projectKey}/repos/{repositorySlug}/pull-requests/{prId}
GET  https://<instance>/rest/api/latest/projects/{projectKey}/repos/{repositorySlug}/pull-requests/{prId}/merge
POST https://<instance>/rest/api/latest/projects/{projectKey}/repos/{repositorySlug}/pull-requests/{prId}/merge
~~~

### 17.1. GET Mergeability on Data Center

Per Atlassian documentation, `GET .../pull-requests/{id}/merge` **tests whether a PR can merge**, detecting **Git conflicts** or **merge check vetoes**.

The response may contain:

~~~json
{
  "outcome": "CLEAN",
  "conflicted": false,
  "vetoes": []
}
~~~

This is an **illustrative** result. Do not check only `outcome`; inspect `conflicted` and `vetoes[]` since a check/plugin can block merging even when the Git diff has zero conflicts.

### 17.2. The `version` Field Helps Control Contention

Data Center PRs carry a `version` field, and update/merge REST operations may accept `version` in the body or query per version-specific documentation.

**Illustrative schema** example when POSTing a merge on a test instance:

~~~json
{
  "version": 7,
  "strategyId": "squash",
  "message": "Merge PAY-247 after approved checks",
  "autoMerge": false
}
~~~

**Never hardcode `version=7`**: fetch the current version from `GET PR` and verify policies before POST. `409 Conflict` may indicate a stale version; never retry by blindly swapping in the newest version and ignoring what just changed. **Re-read and re-evaluate.**

Depending on the Data Center version, the merge body may include `autoMerge` or other properties; consult the exact REST reference for your instance version. **Cloud does not use this exact `version` pattern.**

### 17.3. Additional Differences

- Data Center permissions like **REPO_READ** and **REPO_WRITE** differ from scoped Cloud API tokens.
- Application Links, personal access tokens, and auditing may be configured by Data Center admins.
- Merge check plugins/custom policies can add custom vetoes.
- Data Center uses `GET merge` to test mergeability; **Cloud uses `GET mergeability/checks`**.
- If an instance uses a proxy, internal port, or self-signed TLS, configure the trust store/CA properly instead of disabling TLS verification.
- Some Data Center REST APIs do not support Cloud-style Forge/OAuth2 app access; follow instance documentation.

## 18. Practice Scenario: PR Approved, Then Source SHA Changes

**Context:** the Payments team owns PR `#42` in repo `shop-team/checkout-api`. Team rules:

~~~text
Target: main (protected branch)
Minimum approvals: 2 from eligible reviewers
No changes requested: true
No unresolved tasks: true
Successful builds on last commit: >= 1
Security scan: zero unwaived Critical findings
Cloud plan: Premium, enforced merge checks enabled
Bot action: merge only after approval record bound to source SHA
~~~

### Timeline

| Time | Event | State |
| --- | --- | --- |
| 09:00 | Reviewers approve PR | `source SHA = A`, build A green |
| 09:01 | Bot creates job recording `expected SHA = A` | `NEW` |
| 09:02 | Developer pushes new commit | `source SHA = B` |
| 09:03 | Bot runs GET PR | `state=OPEN` yet source SHA = B |
| 09:03 | Bot compares | **B ≠ A** → `BLOCKED_SOURCE_CHANGED` |
| 09:04 | Bot notifies team | Requests re-review/re-test of B; does not send POST merge |
| 09:20 | Reviewers inspect B and issue new approvals | New decision record created |
| 09:21 | Bot runs GET PR + refs + mergeability | Verifies SHA B and valid checks |
| 09:21+ | Approved job can send POST merge | Post-verify task/status required |

### Why Not Check Approval Count Alone?

Because approvals may be retained or reset depending on settings; **what reviewers actually inspected** was **SHA A**. A bot checking only "at least 2 approvals" might mistakenly assume commit B is approved. **Binding approval records to SHA** and enabling approval-reset policies prevent this flaw.

### What If Two Bots Simultaneously See the PR Is Eligible?

1. Both workers run GET and see the PR is OPEN.
2. Both prepare to send POST merge.
3. Your bot system should enforce a **per-PR lock/job key** so only one worker writes.
4. If another request was already sent, the second worker transitions to `RECONCILE`, runs GET PR, and checks task/queue status.
5. `409` or `202` is handled per real state; never merge a second time just because "we didn't see 200 last time."

## 19. Sandbox Automation Test Matrix

| Scenario | GET Snapshot | Right Decision | Verification |
| --- | --- | --- | --- |
| PR Open, Ready, right SHA, checks pass | `OPEN`, `draft=false` | `READY/ALLOW` per policy | Write only when approved |
| PR Draft | `draft=true` | `BLOCKED_DRAFT` | Never auto-mark Ready |
| PR Declined | `state=DECLINED` | `SKIPPED_CLOSED` | Never POST merge |
| PR Merged | `state=MERGED` | `ALREADY_DONE` after check | Never re-POST |
| Source SHA differs from decision | SHA B instead of A | `BLOCKED_SOURCE_CHANGED` | Reject approval A |
| Destination SHA changed | Main head moved | `RECHECK_BASE` | Re-evaluate conflicts/CI |
| Missing required custom check | Check absent from list | `POLICY_MISSING` | Never treat missing as pass |
| Failed advisory check required by team policy | `FAILED`, possibly non-blocking | `BLOCKED_POLICY` | Bot stricter than server |
| Bot lacks merge permission | Permission check fails | `BLOCKED_PERMISSION` | Never auto-grant permission |
| API mergeability returns 500 | Unable to read checks | `RETRY_READ/NEEDS_ATTENTION` | Never send POST |
| POST merge returns 202 | Task pending/queued | `PENDING` | Poll Location + GET PR |
| POST merge times out | Uncertain outcome | `RECONCILE` | GET before retrying |
| Two jobs for same PR | Same business key | One writes, one deduplicates | Audit one mutation |
| Pipeline already completed | `GET Pipeline` terminal state | `NOOP` | Do not stop again |
| Branch already exists | `GET Branch 200` | `NOOP` or conflict if SHA differs | Never force-update |
| Branch slated for deletion has open PR | PR list shows active use | `BLOCKED_IN_USE` | Never DELETE |

Never run **real merges, branch deletions, or production pipeline stops** merely to complete an exercise. Use read-only tokens for most checks; when testing mutations, run in a **sandbox** with authorized credentials and reversible scenarios.

## 20. Monitoring Operations and Incident Response

### 20.1. Secret-Free Audit Log Pattern

~~~json
{
  "job_id": "merge-shop-team-checkout-api-pr42-shaA",
  "action": "MERGE_PR",
  "decision": "BLOCKED_SOURCE_CHANGED",
  "workspace": "shop-team",
  "repository": "checkout-api",
  "pr_id": 42,
  "expected_source_sha": "1111111111111111111111111111111111111111",
  "observed_source_sha": "3333333333333333333333333333333333333333",
  "http_status": 200,
  "mutation_attempted": false,
  "reason": "Source changed after approval"
}
~~~

When an actual mutation occurs, also log:

- Actor/service account and approval ID (never log tokens).
- Timestamps for **before GET**, **decision**, **mutation**, and **after GET**.
- PR ID, repo UUID, source/destination SHAs, and merge strategy.
- API endpoint/method and status code, plus `Location`/task ID on `202`.
- `COMPLETED` or `RECONCILE` status from post-verification.
- Links to sanitized CI/job logs and failure alert channels.

### 20.2. Valuable Alerts to Configure

- Multiple jobs stuck in `RECONCILE`.
- Repeated `403` errors or missing scopes.
- Spikes in `409` due to concurrent contention.
- Mergeability returning `500` because custom checks/queues are unreachable.
- Jobs frequently encountering stale source SHAs (approval workflow may lack revision binding).
- Tokens unexpectedly used to edit branch restrictions.
- Increasing API `429` or `5xx` degrading reliability.
- Jobs executing writes without **post-verification**.

**Never write full private PR payloads, raw Authorization headers, access tokens, or runner secrets into audit logs.** Logs also require access controls, retention, and redaction per policy.

## 21. Common Mental Traps

| Mistake | Why is it dangerous? | Right approach |
| --- | --- | --- |
| "Webhook says PR approved → merge immediately" | Event may be stale; PR/CI may have changed | GET PR/checks, pin SHA |
| "GET returns 200 → eligible to merge" | 200 only means the read succeeded | Parse state, mergeability, and policy |
| "Two approvals → safe to merge" | Tasks, Changes requested, builds, or permissions can still block | Check every condition |
| "Red warning means API will reject merge" | Cloud Free/Standard checks may only warn | Enforce policy in bot; protect branches |
| "Mergeability PASSED → SHA cannot change" | TOCTOU: new commits can be pushed | Re-check, server enforcement, post-verify |
| "POST timed out → definitely didn't merge" | Mutation may have executed | Re-GET, inspect queue/task |
| "`202` means finished" | Merely accepted/queued | Poll task-status, GET PR |
| "`If-Match` protects every API" | Endpoint may lack conditional write support | Follow each endpoint's contract |
| "Check missing means check passed" | Check may be unconfigured | Require check presence per policy |
| "Any single SUCCESSFUL build is enough" | Specific security gate may not have run | Verify exact commit/build key |
| "404 always means branch missing" | Could be wrong path/permission | Verify repository/permissions |
| "Retry every 5xx with the same POST" | Duplicate mutations or stale writes | Reconcile before retrying |
| "Server merge checks block direct pushes" | Git push follows a separate path | Branch Write restrictions |
| "Cloud API and Data Center are identical" | URLs, schemas, and versions differ | Use platform-specific docs |
| "Pipeline stop 204 means steps halted" | Only means stop signal was sent | Poll actual status |

## 22. Self-Check Questions

1. **Why isn't a webhook event enough to authorize a merge?** Because events can arrive late/duplicated and PR/branch/CI state can change afterward.
2. **Which Cloud endpoint shows mergeability checks before merging?** `GET /2.0/repositories/{w}/{r}/pullrequests/{id}/mergeability/checks`.
3. **What are the core checks inside mergeability?** PR state, caller permissions, Git mergeability; plus optional standard/custom checks and queue status.
4. **Why store the source SHA bound to an approval?** To avoid merging newer commits that reviewers never inspected.
5. **Does `GET mergeability/checks` lock the PR until POST?** No.
6. **What if GET checks lacks a Forge security check required by policy?** Report missing policy/configuration; never treat as passed.
7. **What if Cloud POST merge returns 202?** Follow `Location`, poll `merge/task-status/{taskId}`, and GET the PR to confirm.
8. **What if POST merge times out?** Do not resend immediately; GET PR/task status to classify the outcome before retrying.
9. **Why handle destination branch changes?** They can introduce conflicts, change the merge result, or invalidate CI conditions.
10. **What does `GET /refs/branches/main` tell you?** The branch's current head SHA, unlike historical webhook data.
11. **Does Cloud Standard guarantee failed build checks block merges?** No; built-in checks may only warn.
12. **Can `If-Match` prevent stale writes on every Cloud endpoint?** No; only when explicitly supported by the endpoint.
13. **On Data Center, which API reads mergeability?** `GET /rest/api/latest/projects/{p}/repos/{r}/pull-requests/{id}/merge`.
14. **Which Data Center PR field helps control contention?** `version`, used per the endpoint contract.
15. **When deleting a branch, is checking branch age enough?** No; verify PR usage, SHA, policies, and permissions.
16. **Does a 204 from pipeline stop prove steps halted immediately?** No; poll status.
17. **Why must pagination follow `next`?** Because pagination URLs are opaque and do not always use predictable page numbers.
18. **What should an idempotency key be built from?** Repo, PR/branch ID, action, expected SHA, and decision ID.

## 23. Pre-Execution Checklist for Mutating Automation

**Data source and state**

- [ ] Correct workspace, repository UUID, PR ID, and access permissions.
- [ ] Latest `GET PR` confirmed `OPEN`, `draft=false`, and not queued.
- [ ] Source/destination branches and SHAs match the approval decision.
- [ ] Checked current branch HEADs and confirmed no unexpected changes.
- [ ] `GET mergeability/checks` succeeded; core checks and mandatory policy checks are present.
- [ ] Verified CI/builds on last commit, Changes requested, approvals, and tasks per requirements.
- [ ] Cloud Free/Standard/Premium behavior and merge checks properly understood.

**Permissions and concurrency**

- [ ] Bot uses least-privilege token scopes, never a shared admin token.
- [ ] Destination branch has branch restrictions blocking unauthorized direct pushes.
- [ ] Decision/approval records are pinned to **source SHA**.
- [ ] Preflight is re-read immediately prior to mutation.
- [ ] No assumptions about ETag/If-Match/version outside the endpoint contract.
- [ ] Per-PR/per-branch locks and business idempotency keys are enforced.
- [ ] Dry-run and separate approval exist for merge/delete/policy changes.

**API invocation and post-verification**

- [ ] Correct HTTP method, endpoint, payload, and merge strategy for the platform.
- [ ] `200/201/202/204` handled according to their distinct semantics.
- [ ] On `202`, read Location/task status instead of marking COMPLETED immediately.
- [ ] On `409`/timeout/5xx, re-read before retrying mutations.
- [ ] After writing, GET verifies final state and commit/branch.
- [ ] Every job has auditing, deadlines, retry budgets, and alerts.
- [ ] No tokens/secrets or private data leaked in logs.

## 24. Summary and Reference Documentation

**Safe automation is not merely a sequence of REST API calls returning 2xx.** It is a **real-time state-driven decision workflow** consisting of:

1. **Read:** accurately fetch target objects, PR state, draft flag, SHAs, refs, CI, and mergeability.
2. **Check:** cross-check against approval records, permissions, branch constraints, and policies.
3. **Write:** execute mutations only when authorized, with deduplication and contention controls.
4. **Verify:** re-GET final state; handle merge queues, pending/timeouts, and reconciliation.

On **Bitbucket Cloud**, `GET .../mergeability/checks` is a critical pre-merge inspection tool, yet remains a **snapshot rather than a transaction**. On **Data Center**, `GET .../pull-requests/{id}/merge` and the `version` field provide distinct controls. On both platforms, **server-side merge checks, branch permissions, CI, reviewer states, and audit logs** remain essential layers of defense.

**Official Atlassian sources verified:**

1. [Bitbucket Cloud REST API — Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) — GET PR, merge, `mergeability/checks`, task-status, activity, and statuses.
2. [Bitbucket Cloud REST API — Refs](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-refs/) — reading/creating/deleting branches and target commit hashes.
3. [Bitbucket Cloud REST API — Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/) — SHA-bound build statuses.
4. [Bitbucket Cloud REST API — Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/) — GET Pipeline, `stopPipeline`, and step statuses.
5. [Bitbucket Cloud REST API — Branch restrictions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/) — reading/updating rules and admin permissions.
6. [Bitbucket Cloud REST API — Authentication methods and Pagination](https://developer.atlassian.com/cloud/bitbucket/rest/intro/) — tokens, scopes, `next` links, and partial responses.
7. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Cloud Free/Standard warnings and Premium enforcement.
8. [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — merge checklist, states, and merge strategies.
9. [Atlassian — API request limits](https://support.atlassian.com/bitbucket-cloud/docs/api-request-limits/) — API resources, pagination, and rate limit handling.
10. [Atlassian — Why a PR merged despite failing enforced checks](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/) — risks of local merges/direct pushes bypassing PR checks.
11. [Bitbucket Data Center REST API 11.0 — Pull Requests](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-pull-requests/) — GET PR, GET merge test, POST merge, version, and review states.
12. [Atlassian — Manage webhooks, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/) — webhooks as sync signals and security requirements.

*Point-in-time note:* Content was compiled and verified against Atlassian REST APIs in **December 2026**. Endpoints, scopes, merge queues, status names, and plan-gated features may evolve. **Never test POST merge, DELETE branch, or branch restriction changes in production repositories** solely for practice; verify in a sandbox and follow change-approval policies before any write action.
