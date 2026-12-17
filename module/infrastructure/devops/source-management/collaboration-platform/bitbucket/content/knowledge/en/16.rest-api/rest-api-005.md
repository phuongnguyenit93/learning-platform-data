# Creating, Querying, and Updating Pull Requests with Bitbucket Cloud REST API

## Learning Objectives

After this lesson, you will be able to:

1. Identify the exact **Bitbucket Cloud REST API 2.0** endpoints to create, list, inspect details of, and update a **pull request (PR)** in a repository.
2. Use appropriate authentication, understand repository permissions and pull request read/write scopes; never place tokens in source code, PR descriptions, or logs.
3. Create a PR with **`POST`** using `title`, `source`, and `destination`; add `description`, `reviewers`, `draft`, or `close_source_branch` when supported.
4. Query PRs with **`GET`**, filter with `q`, sort with `sort`, iterate pagination, and read `id`, `state`, `source`, `destination`, `author`, `reviewers`, and `links`.
5. Update an **open** PR with **`PUT`**; distinguish metadata updates from pushing code, reviewing, approving, merging, and declining.
6. Write a safe automation workflow: verify current state, prevent duplicate PR creation, handle HTTP errors, verify post-operation results, and detect concurrent update risks.
7. Connect the PR API to **code review, merge checks, branch restrictions, Bitbucket Pipelines, webhooks, runners, and security** in a collaborative DevOps workflow.

This lesson belongs to the **REST API** chapter of the **COLLABORATION_BITBUCKET** module. Learners are managing Git collaboration in Bitbucket across workspaces, repositories, permissions, branches, pull requests, and code reviews. The API is useful when creating PRs from templates, building open-PR dashboards, updating descriptions from Jira work items, or integrating PRs into internal systems. **Automation never means bypassing reviewers or release controls.**

> **Scope:** Examples use **Bitbucket Cloud REST API v2.0** at `https://api.bitbucket.org/2.0`, **not** Bitbucket Data Center's `/rest/api/latest/projects/...` API. All illustrated workspaces/repos, branches, PR IDs, UUIDs, SHAs, and statuses are fictional. Paths, scopes, updatability, and error messages may vary by product/plan/permissions; verify against current Atlassian documentation before applying to live environments. **Only send POST/PUT requests in a sandbox or on approved resources.**

## 1. Where Does the REST API Help Manage Pull Requests?

### 1.1. Concrete Scenario

Suppose workspace `acme-engineering` has project `COMMERCE` and repository `checkout-api`. A developer pushes branch `feature/PAY-142-validate-quantity` and wants to propose merging into `main`.

In the Bitbucket UI, they click **Create pull request**. With the REST API, the equivalent can be performed with JSON and HTTPS:

```mermaid
flowchart TD
    A["Git: push feature branch"] --> B["POST /pullrequests<br/>Create PR in target repository"]
    B --> C["GET /pullrequests<br/>Monitor list/status"]
    C --> D["GET /pullrequests/{id}<br/>Read PR and revision"]
    D --> E["PUT /pullrequests/{id}<br/>Edit title/description if needed"]
    E --> F["Code review + Pipelines<br/>merge checks"]
    F --> G{"Meets policy conditions?"}
    G -- "No" --> H["Fix code or complete review"]
    H --> D
    G -- "Yes" --> I["Merge via permitted workflow"]
```

**POST creating a PR does not push the source branch for you**, and **PUT updating a PR description does not alter Git contents**. To change code, the developer must work in Git, push commits, and then re-review the new diff.

### 1.2. Cloud REST API Address

Base URL:

```text
https://api.bitbucket.org/2.0
```

Core operations:

| Purpose | HTTP method | Relative endpoint | Typical success |
| --- | --- | --- | --- |
| **List PRs** | `GET` | `/repositories/{workspace}/{repo_slug}/pullrequests` | `200 OK`, paginated JSON |
| **Create PR** | `POST` | `/repositories/{workspace}/{repo_slug}/pullrequests` | `201 Created`, PR JSON and usually `Location` header |
| **Read specific PR** | `GET` | `/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}` | `200 OK` |
| **Update PR** | `PUT` | `/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}` | `200 OK`, updated PR JSON |

**Do not confuse `pullrequests` with `pull-requests`**: Cloud v2 endpoints use `pullrequests` without a hyphen. In Cloud, `workspace` and `repo_slug` identify the repository; do not insert a Jira project key or repository UUID into URL positions that only accept workspace/slug per the API contract.

### 1.3. The Repository in the URL Is the Destination Repository

Suppose a PR pulls code from fork `mai-labs/checkout-api` and proposes merging into the upstream repository `acme-engineering/checkout-api`. The **create PR** call must target:

```text
POST /2.0/repositories/acme-engineering/checkout-api/pullrequests
```

**Do not** post to the fork's URL just because the source branch resides there. The JSON specifies the source repository inside `source.repository`. For same-repo PRs, only `source.branch.name` and the destination repository in the URL are needed.

## 2. Preparing Access Permissions and Authentication

### 2.1. Prerequisites

Before calling the API:

- A real repository exists, the source branch has been pushed, and the destination branch exists.
- The **workspace ID**, **repository slug**, and branch names are accurately identified.
- The account or service identity holds appropriate repository/PR permissions.
- The token has sufficient **scopes** for the intended operation; do not use an Admin account if limited rights suffice.
- The PR is intended for a sandbox repo or approved per workflow.
- Never use someone else's token; secrets must be legitimately provisioned and managed.

### 2.2. Permissions and Scopes

According to Atlassian Bitbucket Cloud documentation for PR endpoints:

| Operation | OAuth 2.0 / Connect scope | Documented Forge / Atlassian API token scopes |
| --- | --- | --- |
| `GET` list/detail | `pullrequest` | `read:pullrequest:bitbucket` |
| `POST` create | `pullrequest:write` | `read:pullrequest:bitbucket` and `write:pullrequest:bitbucket` |
| `PUT` update | `pullrequest:write` | `read:pullrequest:bitbucket` and `write:pullrequest:bitbucket` |

Scopes **do not automatically grant read/write access to every private repository**. The token's identity must still hold appropriate access rights. Related endpoints for commits/branches/build statuses may require additional scopes. Check your specific token type in the Authentication methods documentation.

### 2.3. Choosing the Right Authentication Method

Bitbucket Cloud has multiple credential types; **do not apply one authentication format to every token type**:

- **OAuth 2.0 access token** or issued access token supporting Bearer: use header `Authorization: Bearer <token>`.
- **Scoped Atlassian API token** per Atlassian guidance: can use **Basic authentication** with Atlassian email + API token under the appropriate auth contract.
- Workspace/repository tokens or app mechanisms may have distinct requirements; read the corresponding docs.

Examples below assume environment variable `BB_ACCESS_TOKEN` holds a **valid Bearer access token** loaded from a secret manager or CI environment. If you only have a Basic-style API token, **switch the auth method** instead of pasting a Basic token into a Bearer header and misdiagnosing errors.

### 2.4. Preparing Environment Variables in Bash

```bash
# Fictional workspace/repo; replace with an authorized sandbox.
export BB_WORKSPACE="acme-engineering"
export BB_REPO="checkout-api"
export BB_API="https://api.bitbucket.org/2.0"
export BB_PRS="${BB_API}/repositories/${BB_WORKSPACE}/${BB_REPO}/pullrequests"

# BB_ACCESS_TOKEN is loaded securely from environment/secret manager.
# NEVER write tokens directly in files, illustrative commands, or commits.
test -n "${BB_ACCESS_TOKEN:-}" || echo "Missing token in environment"
```

To verify read access:

```bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  "${BB_PRS}"
```

**Note:** `--fail-with-body` requires a sufficiently recent curl version; if unavailable, use `-fS` and inspect HTTP status safely. In Windows PowerShell, use `curl.exe` to avoid the `curl` alias in some versions; the environment variable is `$env:BB_ACCESS_TOKEN`.

### 2.5. Protecting Tokens and Data

- Never commit `.env` files containing credentials; use a secret manager or Pipelines **secured variables**.
- Do not enable `set -x` or log full HTTP Authorization headers.
- Do not pass tokens in URLs/query strings or copy raw requests containing secrets into Jira/PRs.
- When using Basic auth, avoid sharing commands containing tokens and consider process list exposure risks.
- Periodically rotate/revoke tokens; constrain scopes, repositories, lifetimes, and owners.
- Never treat a `403` as a reason to grant broader Admin rights; identify the actually missing permission.

## 3. Understanding the JSON Object of a Pull Request

### 3.1. Key Fields

| Field | Example | Meaning |
| --- | --- | --- |
| `id` | `84` | PR number **within the destination repository**. |
| `title` | `PAY-142 Validate quantity` | Title for reviewers. |
| `description` | Purpose, scope, tests, risks | Code review context; not a script. |
| `state` | `OPEN`, `MERGED`, `DECLINED` | Current PR state. |
| `draft` | `true/false` if field available | PR is a draft / not yet ready for review. |
| `source.branch.name` | `feature/PAY-142-validate-quantity` | Branch proposing changes. |
| `source.commit.hash` | Git SHA | Source revision at the time the PR was read. |
| `source.repository` | Same or different repo from destination | Identifies PRs coming from forks. |
| `destination.branch.name` | `main` | Branch receiving changes. |
| `destination.repository` | `acme-engineering/checkout-api` | Destination repository. |
| `author` | Account object | Author who created the PR. |
| `reviewers[]` | Invited accounts | Does not automatically prove sufficient approvals. |
| `created_on, updated_on` | ISO-8601 timestamps | Compare modification times; not an atomic concurrency lock. |
| `links.html.href` | PR page URL | Web UI link. |
| `links.self.href` | API URL | Access the resource via API. |

The schema may include additional fields such as `participants`, `close_source_branch`, and `merge_commit`. **Do not assume the list endpoint returns every detail field**: expensive fields, such as the reviewer list, may be omitted from collection responses even when present on the single-PR GET endpoint.

### 3.2. PR IDs Are Not Unique Across the Entire Workspace

Two repositories can both have PR `#84`:

```text
acme-engineering/checkout-api  PR #84
acme-engineering/catalog-web  PR #84
```

Store a PR using a composite key such as **`repository UUID + pullrequest.id`** when repository UUID is available, or at least full repository name + PR ID in the application. Never merge records solely because two PRs share the same number.

### 3.3. Source and Destination Must Not Be Swapped

```text
source      = feature/PAY-142-validate-quantity  # branch with changes
destination = main                               # branch to receive changes
```

If source and destination are swapped, the PR proposes merging in the **opposite direction**, possibly showing an unexpected diff. In automation, double-check both branches before POST/PUT.

### 3.4. A Snapshot Is Not an Immutable State

A PR's `source.commit.hash` can change when the author pushes commits or rebases. `destination.commit.hash` can also change when another PR is merged. Reviews, merge checks, Pipelines, and CI/CD actions must evaluate the **current revision**; JSON read a few minutes earlier may no longer reflect the latest state.

## 4. Creating a Pull Request with POST

### 4.1. Endpoint and Minimal Payload

```http
POST https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests
Content-Type: application/json
Accept: application/json
```

Per Atlassian documentation, the minimum required fields are **`title`** and **`source.branch.name`**. If `destination` is omitted, it defaults to the **destination repository's main branch** (`repository.mainbranch`), though automation should specify it explicitly to avoid merging into the wrong branch if the main branch changes.

JSON:

```json
{
  "title": "PAY-142 Fix checkout quantity validation",
  "source": {
    "branch": {
      "name": "feature/PAY-142-validate-quantity"
    }
  },
  "destination": {
    "branch": {
      "name": "main"
    }
  }
}
```

This body assumes both source and destination branches live in the PR's target repository. **You cannot create a PR from a branch that has not been pushed to Bitbucket using this endpoint alone.**

### 4.2. POST with curl

Learners can save the illustrative JSON to `pr-create.json` **in their own sandbox** and call:

```bash
# DO NOT run on a real repository without authorization.
curl --fail-with-body --silent --show-error \
  --request POST \
  --url "${BB_PRS}" \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  --data-binary @pr-create.json
```

On success, the server returns **`201 Created`** with the PR object and typically a `Location` header. Record **`id`, `state`, `links.html.href`**, source/destination, and creation timestamp. **Do not use `201` alone as proof that reviewers have reviewed the PR**.

### 4.3. Richer Request Body

```json
{
  "title": "PAY-142 Fix checkout quantity validation",
  "description": "Purpose: reject quantity <= 0.\nScope: validator, unit tests.\nTest: inspect actual Pipelines run and commit SHA.\nOut of scope: payment gateway.",
  "source": {
    "branch": {"name": "feature/PAY-142-validate-quantity"}
  },
  "destination": {
    "branch": {"name": "main"}
  },
  "reviewers": [
    {"uuid": "{11111111-1111-4111-8111-111111111111}"}
  ],
  "draft": true,
  "close_source_branch": false
}
```

Meaning of additional fields:

- `description`: purpose, scope, verification evidence, risks, Jira key.
- `reviewers`: array of **user objects**. Atlassian shows specifying reviewers by `uuid`; UUIDs must come from a valid system lookup, not display names.
- `draft`: creates a draft PR if the feature is supported in the environment.
- `close_source_branch`: specifies the intent to close the source branch **upon merge**; does not delete the branch at creation time.

Do not assume adding a reviewer means their approval is mandatory: mandatory requirements belong to **merge checks/required reviewers** and are configured separately.

### 4.4. PR from a Fork: Destination URL, Source JSON

With a source branch in fork `mai-labs/checkout-api` targeting `acme-engineering/checkout-api`, still POST to `BB_PRS` of the **destination repository**, specifying the source repository explicitly:

```json
{
  "title": "PAY-142 Improve validation from fork",
  "source": {
    "branch": {"name": "feature/PAY-142-validate-quantity"},
    "repository": {"full_name": "mai-labs/checkout-api"}
  },
  "destination": {
    "branch": {"name": "main"}
  }
}
```

Atlassian documentation specifies that when creating a PR from another repository, the **source repository** must be identified in the JSON because the POST URL always targets the **destination repository**. Also verify:

1. Does workspace policy permit fork/cross-repository PRs?
2. Does the token's identity have read access to both the source fork and destination?
3. Can reviewers read the diff and inspect the code?
4. Does CI allow PRs from forks, and does it **withhold secrets** from untrusted code?
5. Which repository's **branch restrictions and merge checks** govern the destination branch?

Never use a bot token with production privileges to automatically run code from public forks.

### 4.5. What the API Does Not Do When Creating a PR

A `201 Created` only indicates the PR resource was created. It does not mean:

- A Git branch was pushed or commits were merged.
- The PR was reviewed/approved.
- Bitbucket Pipelines ran tests.
- Merge checks passed or were enforced.
- The source branch was deleted immediately.
- A Jira work item became Done, or code was deployed to staging/production.

Those are separate steps, objects, or systems. Never equate **creating a PR via API** with **completing a change**.

## 5. Listing Pull Requests with GET

### 5.1. Fetching the List

```http
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests
Accept: application/json
```

Example:

```bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  "${BB_PRS}"
```

The result is a **paginated** object containing `values[]` (the PR list) and `next` when more pages exist. Fields such as `size`, `page`, or `previous` are not always present.

### 5.2. Illustrative JSON List Response

```json
{
  "pagelen": 2,
  "values": [
    {
      "type": "pullrequest",
      "id": 84,
      "title": "PAY-142 Fix checkout quantity validation",
      "state": "OPEN",
      "source": {
        "branch": {"name": "feature/PAY-142-validate-quantity"}
      },
      "destination": {
        "branch": {"name": "main"}
      },
      "links": {
        "html": {
          "href": "https://bitbucket.org/acme-engineering/checkout-api/pull-requests/84"
        }
      }
    },
    {
      "type": "pullrequest",
      "id": 83,
      "title": "PAY-130 Update order API docs",
      "state": "MERGED"
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api/pullrequests?page=2"
}
```

**This is illustrative JSON**; `pagelen:2` and page contents are not real data. Clients must treat `next` as an API-returned URL and **not assume `page=2` is always used**: some APIs use unpredictable cursors/iterators.

### 5.3. Filtering with `q`

Bitbucket Cloud API supports a query filtering language via parameter `q`. Example retrieving open PRs targeting `main`:

```bash
curl --fail-with-body --silent --show-error \
  --get \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  --data-urlencode 'q=state = "OPEN" AND destination.branch.name = "main"' \
  --data-urlencode 'sort=-updated_on' \
  --data-urlencode 'pagelen=20' \
  "${BB_PRS}"
```

`--data-urlencode` lets curl encode spaces, quotes, and special characters in `q`. Never concatenate unencoded user data into query strings. `sort=-updated_on` requests sorting by most recently updated according to API `sort` syntax.

Example filters:

```text
state = "OPEN"
state = "MERGED"
state = "DECLINED"
destination.branch.name = "main"
title ~ "PAY-142"
state = "OPEN" AND destination.branch.name = "main"
```

Fields and operators must match the actual resource schema. For accounts/authors, prefer **UUID/account ID** where supported by the API; username filtering has undergone privacy changes and should not be hardcoded as a stable key.

### 5.4. Pagination: Reading `values[]` and Following `next`

A dashboard tallying all open PRs **must not stop at the first page**. Principles:

1. GET the first page with appropriate filters and `pagelen`.
2. Process every element in `values[]`.
3. Extract the `next` URL if present.
4. Request that URL with **the same credentials**, after verifying it belongs to the trusted Bitbucket Cloud API.
5. Stop when `next` is absent.
6. Apply timeouts, bounded retries for transient errors, and handle data shifts between pages.

Python example using a Bearer access token loaded from the environment, read-only:

```python
import os
from urllib.parse import urlparse
import requests

token = os.environ["BB_ACCESS_TOKEN"]
workspace = "acme-engineering"
repo = "checkout-api"
base = "https://api.bitbucket.org/2.0"
url = f"{base}/repositories/{workspace}/{repo}/pullrequests"
session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {token}",
    "Accept": "application/json",
})

params = {
    "q": 'state = "OPEN"',
    "sort": "-updated_on",
    "pagelen": 20,
}

while url:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.netloc != "api.bitbucket.org":
        raise RuntimeError("Untrusted pagination URL")
    if not parsed.path.startswith("/2.0/repositories/"):
        raise RuntimeError("Unexpected pagination path")

    response = session.get(url, params=params, timeout=20)
    response.raise_for_status()
    data = response.json()

    for pr in data.get("values", []):
        print(pr.get("id"), pr.get("state"), pr.get("title"))

    url = data.get("next")
    params = None   # 'next' URL already includes subsequent page parameters
```

This sample covers one fictional repository only. To productionize, disable redirects to untrusted hosts (`requests` may follow redirects automatically), cap total pages, handle `429`, track seen cursors, and enforce token scopes. Avoid printing descriptions or emails/PII to logs unnecessarily.

### 5.5. Partial Responses with `fields`

To reduce dashboard payload size, request only specific fields:

```bash
curl --fail-with-body --silent --show-error \
  --get \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  --data-urlencode 'q=state = "OPEN"' \
  --data-urlencode 'fields=next,values.id,values.title,values.state,values.links.html.href' \
  "${BB_PRS}"
```

Per Bitbucket Cloud documentation, the API supports **`fields` projection**; for collections, retain `next` if pagination is needed. Some fields such as `reviewers` may be absent from collection responses by default; to see them in full, GET individual PRs or request appropriate fields when permitted by the API.

**Do not let response optimization cause an application to conclude "there are no reviewers" simply because the `reviewers` field was omitted.**

## 6. Reading Details of a Single Pull Request

### 6.1. GET by ID

Suppose PR number `84` in the destination repository:

```bash
export BB_PR_ID="84"

curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  "${BB_PRS}/${BB_PR_ID}"
```

A `200 OK` response contains the PR object. Inspect at minimum:

- `id`, `title`, `description`, `state`, `draft` if present.
- `source.repository`, `source.branch.name`, `source.commit.hash`.
- `destination.repository`, `destination.branch.name`, `destination.commit.hash`.
- `author`, `reviewers`, and details needed for auditing.
- `created_on`, `updated_on`, `links.html.href`.

### 6.2. Why GET Details Before PUT?

Suppose an automation reads the list, sees PR `84` is still `OPEN`, and wants to update its description. Meanwhile, someone else might have merged the PR or changed its destination branch. Calling **GET /pullrequests/84** immediately before updating reduces the risk of modifying a PR in the wrong state.

Record:

```text
Repository: acme-engineering/checkout-api
PR ID:      84
State:      OPEN
Source:     feature/PAY-142-validate-quantity @ <source_SHA>
Target:     main @ <destination_SHA>
Updated:    <updated_on ISO-8601>
Reviewers:  <account list from response>
```

These fields are **values that must be read live**, never filled in as "OPEN" or "tests green" from stale memory.

### 6.3. PR Links vs. Data Content

`links.html.href` lets users open the UI; `links.self.href` is the API path if returned. Both must be interpreted within the **right repository context and permissions**. Do not assume an HTML URL can be called directly as an API or that a URL from an external payload is safe for a server to fetch blindly.

### 6.4. Reading Commits/Diff to Verify a PR

The API exposes related endpoints:

```text
GET /pullrequests/{id}/commits
GET /pullrequests/{id}/diff
GET /pullrequests/{id}/diffstat
GET /pullrequests/{id}/activity
GET /pullrequests/{id}/statuses
```

Before concluding a PR was tested and reviewed at the right revision, inspect these endpoints or the Bitbucket/Pipelines UI. **Reading PR metadata via GET does not replace reading the diff and CI run.**

## 7. Updating a Pull Request with PUT

### 7.1. Right Method, Right State

Bitbucket Cloud uses:

```http
PUT https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}
Content-Type: application/json
Accept: application/json
```

Atlassian documentation states: **only open (`OPEN`) PRs can be updated via this endpoint**. Do not use this PUT to reopen a merged PR or to self-"approve"/"merge" a PR.

### 7.2. Updating Title and Description

Suppose an authorized user updates PR `84`'s description after a feedback round. The body contains only the fields to modify:

```json
{
  "title": "PAY-142 Validate quantity and cover edge cases",
  "description": "Purpose: reject negative/zero quantities.\nScope: order-validator and unit tests.\nTest: latest pipeline run must be verified before merge.\nRisk: impacts legacy clients sending quantity=0."
}
```

Example using `pr-update.json` in a **sandbox**:

```bash
# Re-verify PR is still OPEN and matches the right repo/branch before running.
curl --fail-with-body --silent --show-error \
  --request PUT \
  --url "${BB_PRS}/${BB_PR_ID}" \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  --data-binary @pr-update.json
```

A successful response is `200 OK` with the updated PR object. Re-read `title`/`description` **and the fields you did not intend to change** to confirm no unintended side effects occurred.

**Semantics note:** Do not assume every nested field, reviewer array, or `null` value behaves like JSON Merge Patch `PATCH`. When modifying complex fields, verify the endpoint contract and test in a sandbox; the example above intentionally alters only simple text fields.

### 7.3. Updating the Destination Branch

If the PR needs to switch from `main` to `release/1.4` by team decision, send the `destination` object if permitted by the endpoint and permissions at that time:

```json
{
  "destination": {
    "branch": {
      "name": "release/1.4"
    }
  }
}
```

**Changing the destination branch can alter the entire diff, merge conditions, eligible reviewers, and Pipelines.** Only perform this after approval, GET before/after, re-inspect commits/diff, and notify reviewers. Never change destination branches to circumvent `main`'s branch restrictions.

### 7.4. Updating Reviewers

When modifying reviewers, the `reviewers` field takes a list of **user objects**. Example object format:

```json
{
  "reviewers": [
    {"uuid": "{11111111-1111-4111-8111-111111111111}"},
    {"uuid": "{22222222-2222-4222-8222-222222222222}"}
  ]
}
```

**Do not run this pattern on a real PR without verifying list-update semantics:** sending `reviewers` may overwrite the **entire list** rather than "appending one person" as desired. Read existing reviewers, preserve mandatory ones, check default/required reviewers, test in a sandbox, and GET again after PUT.

Do not attempt to manipulate `participants`/`approval` by sending reviewer JSON. Approvals and comments are separate code-review resources/events.

### 7.5. Difference from Modifying Code and Closing PRs

| Desired outcome | Appropriate mechanism |
| --- | --- |
| Edit title, description, or PR branch per endpoint capability | `PUT /pullrequests/{id}` |
| Edit a code file on the feature branch | Git commit + push, PR updates its diff |
| Invite reviewers properly | Reviewer field/PR settings, verify permissions |
| Post review comments or tasks | Dedicated comments/tasks endpoints |
| Approve/Unapprove | Dedicated review approval endpoints, authorized user |
| Request changes | Dedicated review endpoint |
| Decline PR | `POST /pullrequests/{id}/decline` |
| Merge PR | `POST /pullrequests/{id}/merge` with required permissions and checks |

**PUT is not an API to "set arbitrary `state`".** Never write scripts sending `{"state":"MERGED"}` expecting a merge; merging has its own endpoint, policies, and consequences.

## 8. Handling Concurrent Updates and Preventing Duplicates

### 8.1. Two Automations May Edit the Same PR

Scenario:

1. Bot A runs GET on PR `84`, sees the old description.
2. The author manually updates the description and adds testing instructions.
3. Bot A uses its stale data to PUT, accidentally **overwriting** the new information.

The API may not provide the locking mechanism your application expects. **Do not assume `If-Match`/ETag overwrite protection is supported unless explicitly documented by the endpoint.**

### 8.2. Risk-Reduction Workflow

- Give each bot **a clearly delimited section** in the description if possible, instead of rewriting the whole body.
- Run GET immediately before PUT and confirm `state=OPEN`, repo, source/destination, and `updated_on`.
- If data differs from the snapshot the bot used for computation, **abort or recompute** the change.
- Send only updatable fields; avoid sending full objects containing server-managed fields.
- After PUT, run GET again to verify; if another person's edits were overwritten, halt automation and notify the owner.
- Log correlation ID, PR ID, old/new metadata, and actor/automation without logging tokens.
- For critical tasks, use a **single writer/queue** or internal coordination mechanism.

Comparing `updated_on` via GET before PUT only **reduces** risk; it does not turn the operation into an atomic compare-and-swap. Use proper coordination if multiple clients update concurrently.

### 8.3. Preventing Duplicate PRs for One Source/Destination

`POST` creates a resource; resending after a network error may create a duplicate PR or return a business error depending on Bitbucket policy. **Never assume POST is inherently idempotent.**

Workflow:

1. Define a business key such as **destination repository + source repository + source branch + destination branch + Jira target**.
2. Before POST, GET **currently OPEN** PRs filtered by source/destination.
3. If a matching PR exists, reuse it instead of creating another.
4. If POST times out, **GET again** before retrying; the server may have succeeded while the response was lost.
5. If multiple jobs can run concurrently, use an internal lock/queue.
6. Store the PR ID and URL returned by the server; never guess the next ID.

Reference filter example:

```text
state = "OPEN" AND source.branch.name = "feature/PAY-142-validate-quantity"
  AND destination.branch.name = "main"
```

When working cross-repository, match `source.repository.full_name`/UUID as well, not just branch name, since forks can share branch names.

### 8.4. Never Alter PR Contents to Mask CI Failures

Automation should update only fields **within its scope of responsibility**, such as PR descriptions or bot-managed labels if supported. When Pipelines fail, scripts must never strip build links or swap destination branches to make merge checks appear green.

## 9. Reading Responses, HTTP Statuses, and Handling Errors

### 9.1. Common Status Table

| HTTP status | Common meaning | Diagnostic direction |
| --- | --- | --- |
| `200 OK` | GET/PUT succeeded | Verify returned JSON matches expected PR/repo/fields. |
| `201 Created` | POST created PR | Capture PR ID, Location/link, and re-GET if needed. |
| `400 Bad Request` | Invalid JSON/field/branch | Inspect `error.message`, `error.fields`, and error details. |
| `401 Unauthorized` | Invalid auth, expired/missing token | Check **token type**, Bearer/Basic method, and expiry. |
| `403 Forbidden` | Insufficient permission/scope or blocked by policy | Verify repo access, scopes, and branch/repo policies. |
| `404 Not Found` | Wrong URL/repo/PR ID or resource hidden by permissions | Verify workspace/slug/ID and private repo access. |
| `409 Conflict` | Conflicting state or action in certain flows | Re-GET state/branch/PR; do not blindly retry. |
| `429 Too Many Requests` | Rate limit exceeded | Read `Retry-After` if present, apply bounded backoff. |
| `5xx` | Server error or transient outage | Log correlation info, retry **safely** after verifying POST/PUT effect. |

There is no guarantee every endpoint returns every status in this table. Business errors may use other statuses depending on context; **read the actual status code and body** rather than relying solely on guesses.

### 9.2. Standard Bitbucket Cloud Error Response

Per REST 2.0 documentation, many errors return JSON:

```json
{
  "type": "error",
  "error": {
    "message": "Bad request",
    "fields": {
      "source": ["The source branch is invalid."]
    },
    "detail": "Check the source branch and repository.",
    "id": "sample-correlation-id"
  }
}
```

This is an illustrative example; `message`/`fields`/`detail`/`id` may appear depending on the API and situation. **Do not assume `error.fields.source` is always present**; parsers must handle optional fields.

### 9.3. Inspecting HTTP Status and Response Body with curl

```bash
# Read-only command to inspect status and JSON:
curl --silent --show-error \
  --output /dev/null \
  --write-out "HTTP=%{http_code}\n" \
  -H "Authorization: Bearer ${BB_ACCESS_TOKEN}" \
  "${BB_PRS}/${BB_PR_ID}"
```

When debugging, save **secret-sanitized** responses and check `Content-Type`/status. Never use `curl -v` in public CI logs, as it may expose headers/credentials depending on version/configuration.

### 9.4. Retries Must Depend on Method

- **GET** is generally safe to retry on transient network errors, with bounded attempts, timeouts, and backoff.
- **POST create PR** has side effects. If a request times out, **GET to see if the PR already exists** before resending.
- **PUT update PR** can overwrite metadata edited by someone else. On timeout, re-GET the current version before deciding whether to PUT again.
- **429**: honor rate-limit info and `Retry-After` when returned; avoid aggressive loops.
- **401/403**: do not hammer retries with the same credentials and do not escalate permissions indiscriminately.

### 9.5. Ordered Error Analysis Checklist

1. Is the URL truly `api.bitbucket.org/2.0` for **Cloud**, not Data Center?
2. Do workspace and repo slug match the **destination repository**?
3. Does Bearer or Basic auth match the token type in use?
4. Does the account hold repository permissions and scopes for the endpoint?
5. Is the source branch pushed, does the destination exist, and are fork flows permitted?
6. Does JSON include `Content-Type: application/json` and valid field structures?
7. Is the PR still `OPEN` during PUT, or already merged/declined?
8. Did another automation create or update the PR while the request ran?
9. Was there a rate limit, timeout, or network issue?
10. After fixing the error, re-GET to confirm the **actual resource**; never rely on a gut feeling that a command "went through".

## 10. Review and Merge Endpoints: Know Them, Do Not Misuse Them

### 10.1. Updating PR Metadata Is Not Approval

Cloud REST documentation lists separate operations:

| Purpose | Related endpoint | What to verify |
| --- | --- | --- |
| Read activity | `GET /pullrequests/{id}/activity` | Timeline of comments, approvals, changes. |
| Read commits | `GET /pullrequests/{id}/commits` | Commits belonging to the PR at current revision. |
| Read diff | `GET /pullrequests/{id}/diff` | Actual code diff needing review. |
| Read diffstat | `GET /pullrequests/{id}/diffstat` | Which files changed and how much. |
| Read statuses | `GET /pullrequests/{id}/statuses` | Related build/commit statuses. |
| Check mergeability | `GET /pullrequests/{id}/mergeability/checks` | Available checks/merge conditions per configuration. |
| Add comment | `POST /pullrequests/{id}/comments` | Meaningful review feedback, appropriate permissions. |
| Approve | `POST /pullrequests/{id}/approve` | Reviewer action, **not** description editing. |
| Unapprove | `DELETE /pullrequests/{id}/approve` | Separate review action. |
| Request changes | `POST /pullrequests/{id}/request-changes` | Signal requiring changes; policy depends on system. |
| Decline | `POST /pullrequests/{id}/decline` | Close PR via decline flow, not merge. |
| Merge | `POST /pullrequests/{id}/merge` | Merge per permissions/strategy and merge checks. |

Paths in the table are **suffixes after `/repositories/{workspace}/{repo_slug}`**, shown for API identification only without execution examples for approve/merge because those actions carry distinct accountability and authorization.

### 10.2. Merge Checks and Branch Restrictions

Before merging, a team may require:

- Appropriate reviewers and approval count per policy.
- Zero unresolved blocking tasks.
- Bitbucket Pipelines or commit status passing for the **verified revision**.
- No conflicts and target branch permitting merges.
- Appropriate merge strategy: merge commit, squash, or fast-forward per repository.
- Proper permissions for the person/automation merging into `main`.

**Creating or updating a PR via REST API does not bypass these controls.** Whether a merge check warns or blocks depends on plan/features; verify actual policies and enforcement.

### 10.3. Default Reviewers Are Not Required Approvals

`reviewers[]` in POST can invite initial reviewers, but does not guarantee:

1. They still have access to the private repository.
2. They have reviewed the diff of the **current source SHA**.
3. They have approved.
4. Their approval is mandatory for the destination branch.
5. The PR is eligible to merge.

Do not swap reviewer lists by display name or remove blocking reviewers just to make a PUT succeed. Separate **invited people** from **merge eligibility requirements**.

## 11. Integrating the PR API with Git, Jira, Pipelines, and Webhooks

### 11.1. A Trustworthy Traceability Chain

```mermaid
flowchart TD
    J["Jira PAY-142<br/>requirements + criteria"] --> G["Git branch/commit<br/>feature/PAY-142-..."]
    G --> A["POST: create PR"]
    A --> B["GET: check status,<br/>diff, commits, and reviewers"]
    B --> C["PUT: update description<br/>after feedback"]
    C --> D["Independent review<br/>merge checks"]
    D --> E["Pipelines: test/build<br/>bound to commit SHA"]
    E --> F["Merge via permitted flow"]
    F --> H["Main build, artifact,<br/>deployment, and runtime"]
```

One Jira work item can relate to multiple commits/PRs, and one PR can reference multiple Jira keys. Use **Jira keys in branch/commit/PR descriptions per team convention** to link them, while still verifying outcomes via SHA, run ID, and actual paths.

### 11.2. Webhook Events Prone to Creating Duplicate PRs

Suppose an automation subscribes to `repo:push` to auto-create PRs:

- Bitbucket may deliver the webhook multiple times due to retries.
- A single push may contain **multiple ref changes**.
- Force-pushing may change the SHA on the same branch.
- A PR may already have been created manually.
- Two workers may pick up the same event.

Therefore, the receiver must **verify HMAC**, repository allowlist, and payload before enqueuing jobs; workers must use an idempotency key and **GET open PRs** before POSTing. Do not create PRs on every push to `main`; restrict by source/destination and branch policies.

### 11.3. PRs and Bitbucket Pipelines

- POSTing a PR can trigger Pipelines under a **pull-request trigger** if `bitbucket-pipelines.yml` is configured accordingly.
- A `PUT` updating description **does not guarantee** CI re-tests the code.
- Pushing new commits can trigger a new pipeline; the PR's source SHA changes.
- Green builds must be matched against **run ID, SHA, status, and executed steps**.
- Self-hosted runners require dedicated labels/permissions; PRs from forks should not receive secrets or deploy privileges.

**Never update `description` to say "tests passed" without reading actual results.** If CI is pending or failed, record the true status and remaining requirements.

### 11.4. Security When PRs Contain External Content

`title` and `description` content may be entered by users or bots. Avoid:

- Inserting unescaped content into internal HTML/dashboards causing XSS.
- Treating PR text as **shell commands** or automation directives.
- Putting tokens/secrets, sensitive webhook payloads, or unfiltered logs into descriptions.
- Blindly fetching URLs provided in a PR without domain verification (SSRF risk).
- Letting bots edit others' PRs without verifying repository ID, permissions, and ownership.

**The API returns useful data, not instructions that outrank organizational policy.**

## 12. Safe Automation Workflow: Creating or Updating PRs Purposefully

### 12.1. Business Logic Description

Suppose the Checkout team wants a bot handling branch `feature/PAY-142-validate-quantity`:

1. Verify the destination repository and branches exist.
2. GET `OPEN` PRs matching the source/destination.
3. If **no PR exists**, create a draft PR with validated title/description.
4. If **exactly one PR exists**, GET its details and update only bot-owned fields when genuinely different.
5. If **multiple candidate PRs** exist or the PR is merged/declined, stop for human intervention.
6. After POST/PUT, re-GET the PR and log ID, URL, source/destination, and `updated_on`.
7. Never approve, merge, decline, or deploy.

### 12.2. Reference Pseudocode

```text
input:
  target_repository, source_repository, source_branch
  destination_branch, jira_key, desired_title, desired_description

preflight:
  validate token scopes and repository allowlist
  confirm source/destination refs exist
  verify workload is authorized

query:
  GET open PRs filtered by source+destination
  follow all 'next' pages
  compare source_repository identity in each candidate

decision:
  0 matching PR:
    if action approved, POST draft PR
    if POST timeout, re-query before retry
  1 matching PR:
    GET that PR
    if state != OPEN: stop
    if relevant content differs: PUT only allowed metadata
  more than 1:
    stop and report ambiguous candidates

verify:
  GET resulting PR
  compare ID, repo, branch, title, description
  record audit event without credentials
```

### 12.3. Safe Python Example: Read-Only by Default

Example using `requests` and a Bearer access token. Writes no files and does not send POST/PUT itself. Repo/branch parameters are **fictional**. Creating/editing PRs must be implemented as a separate approved step with the checks described earlier.

```python
import os
from urllib.parse import urlparse
import requests

WORKSPACE = "acme-engineering"
REPO = "checkout-api"
SOURCE = "feature/PAY-142-validate-quantity"
TARGET = "main"
BASE = (
    "https://api.bitbucket.org/2.0"
    f"/repositories/{WORKSPACE}/{REPO}/pullrequests"
)

session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {os.environ['BB_ACCESS_TOKEN']}",
    "Accept": "application/json",
})

def get_pages(url, params=None, maximum=50):
    for _ in range(maximum):
        parsed = urlparse(url)
        if (parsed.scheme != "https"
                or parsed.netloc != "api.bitbucket.org"
                or not parsed.path.startswith(
                    f"/2.0/repositories/{WORKSPACE}/{REPO}/pullrequests")):
            raise ValueError("Unexpected URL")
        # Disable redirects to avoid forwarding Authorization to another host.
        response = session.get(
            url, params=params, timeout=20, allow_redirects=False
        )
        response.raise_for_status()
        page = response.json()
        for obj in page.get("values", []):
            yield obj
        url = page.get("next")
        params = None
        if not url:
            return
    raise RuntimeError("Reached pagination safety limit")

filter_expr = (
    'state = "OPEN" AND '
    f'source.branch.name = "{SOURCE}" AND '
    f'destination.branch.name = "{TARGET}"'
)

candidates = list(get_pages(
    BASE,
    params={"q": filter_expr, "pagelen": 20},
))
for pr in candidates:
    print(pr["id"], pr.get("state"), pr.get("title"))

print("DRY RUN: no pull request was created or changed")
```

**Example limitations:** A real bot must escape/validate inputs before building the `q` filter, verify source repository (especially forks), cap result counts, retry `429` with backoff, and use concurrency locks. A read-only script **does not grant permissions** or replace code review.

### 12.4. When Should You Not Auto-Create a PR?

- Source/destination or owning repository is uncertain.
- Source branch has no valid commits or has not been pushed.
- Draft/default reviewer behavior has unverified policy implications.
- Jira ticket is unapproved or contains sensitive data.
- Branch CI fails prerequisites required by policy.
- An existing PR is found and automation cannot confirm it shares the same goal.
- Token is overly broad or lacks authorization for the private repository.

Good automation **stops when uncertain**, rather than guessing and creating or altering someone else's PR.

## 13. Case Study: Creating a PR from Jira and Updating After Feedback

### 13.1. Context

The Checkout team maintains private repository `acme-engineering/checkout-api`. Jira work item `PAY-142` requires rejecting `quantity <= 0` before saving an order. Branch `feature/PAY-142-validate-quantity` has been pushed to remote by a developer, and the team wants to create a PR via REST API instead of the UI.

**Goal:** Obtain a PR targeting `main`, with proper reviewers, verification evidence in the description, and zero duplicate PRs on webhook retries.

### 13.2. Step 1 — Git and Repository Preflight

The developer verifies with Git:

```bash
git status -sb
git remote -v
git fetch origin
git branch -a
git log -1 --format="%H %s" origin/feature/PAY-142-validate-quantity
git log -1 --format="%H %s" origin/main
```

If the remote ref does not exist yet, push with authorized credentials. Never use POST create PR as a substitute for `git push`.

### 13.3. Step 2 — Check That No PR Exists Yet

The bot GETs open PRs, filters by source/destination, and **iterates through all pages**. If PR `#84` already exists for that source/target, reuse it; do not create `#85` simply because a webhook retried.

If the source is a fork, match `source.repository` against the real fork identity. If two matching PRs exist or state is unclear, stop and escalate to a maintainer.

### 13.4. Step 3 — POST a Draft PR

Proposed JSON:

```json
{
  "title": "PAY-142 Validate checkout quantity",
  "description": "Purpose: reject negative/zero quantity.\nScope: order validator and tests.\nReview: verify API error contract.\nCI: not yet PASS, awaiting latest run.",
  "source": {
    "branch": {"name": "feature/PAY-142-validate-quantity"}
  },
  "destination": {
    "branch": {"name": "main"}
  },
  "draft": true,
  "close_source_branch": false
}
```

When the server returns `201`, the bot saves the PR ID/URL and re-GETs it. The author can take the PR out of draft mode per workflow once tests and description are complete.

### 13.5. Step 4 — Receiving Feedback

A reviewer requests tests for `-1`, `0`, and non-integer inputs. The author edits code and pushes a new commit; the PR diff updates automatically as the source branch moves. The bot **does not need to POST a new PR**. To update the test description:

1. GET the saved PR ID and confirm `OPEN`.
2. Check the new source SHA and new pipeline run.
3. Compare current description with the bot's section, preserving human-written content.
4. PUT valid title/description if permitted.
5. Re-GET the PR and verify no other content was lost.
6. Prompt reviewers to inspect the new diff; never treat old approvals as proof the new code was reviewed.

### 13.6. Step 5 — PR Ready

Once the developer confirms required tests ran and reviewers inspect the new source SHA:

- Read PR status and reviews.
- Read build/Pipelines runs matched to the exact SHA.
- Check merge checks and branch restrictions.
- Only authorized personnel execute **merge via a separate flow**.
- Post-merge, verify target commit, `main` build, and deployment; **REST PUT is never used to change `state` to MERGED**.

### 13.7. Evaluating the Outcome

| Question | Required evidence |
| --- | --- |
| Was the right PR created? | `201` + GET confirming ID, source/destination, title. |
| Was a duplicate created? | GET of all candidate PRs before/after POST. |
| Was the description updated properly? | `200` + GET comparing before/after; no other content lost. |
| Was the new code reviewed? | Reviews/timeline and current source SHA, not just reviewer list. |
| Did tests pass? | Pipelines run/commit status matching the revision. |
| Is the code in production? | Separate deployment and runtime evidence, not inferred from PR Merged. |

## 14. Controlled Hands-On Practice

**Lab context:** Sandbox workspace `devops-lab`, repository `pr-api-practice`, and two branches `main`, `feature/SHOP-27-input-check`. Learners have valid Bitbucket Cloud accounts. If lacking write permissions, perform the lab **read-only / simulating POST/PUT**, and never borrow someone else's credentials.

### Part A — Exploring the REST API

1. Identify the host and PR list endpoint for the sandbox repository.
2. Write a curl GET command using an access token with read access.
3. Explain how `read:pullrequest:bitbucket` differs from `write:pullrequest:bitbucket`.
4. Build a table of fields you will read from a PR: `id`, `state`, `source`, `destination`, `author`, `reviewers`.
5. Distinguish GET collection from GET single PR; explain why collections may omit detail fields.

### Part B — Designing POST

1. Ensure branch `feature/SHOP-27-input-check` exists on the sandbox remote.
2. Author JSON with `title`, `description`, `source.branch.name`, `destination.branch.name`.
3. Add `draft=true` if supported by workflow and explain its meaning.
4. Permissions permitting, add reviewers by real provisioned UUID; never invent fake identities in live operations.
5. Before POST, GET open PRs to check for duplicates.
6. **Only when authorized**, POST to the sandbox repository.
7. Record actual HTTP status, PR ID, URL, and re-GET to verify.

### Part C — Querying and Pagination

1. GET the PR list filtered by `state = "OPEN"`.
2. Add filter `destination.branch.name = "main"`.
3. Sort `-updated_on` and set a small `pagelen` to observe pagination.
4. If the response has `next`, follow that URL until exhausted, avoiding double-counting.
5. Try `fields` to fetch `id`/`state`/`title`, while keeping `next`.
6. If the list lacks detailed reviewers, use GET PR ID to verify.

### Part D — PUT PR Description

1. Choose an `OPEN` PR you are authorized to edit in the sandbox.
2. GET and record `title`, `description`, `updated_on`, source/destination, and reviewers before editing.
3. Author JSON updating the test description, **without changing code via REST metadata**.
4. If authorized, PUT to the exact PR ID.
5. Re-GET and compare the new description and fields you did not intend to change.
6. Discuss what happens if someone else edits the description between GET and PUT.

### Part E — Error Scenarios

The instructor provides four hypothetical scenarios:

- **Scenario 1:** POST returns 401 — which token type, and is the auth method right?
- **Scenario 2:** POST returns 400 — `source.branch.name` is wrong or the branch does not exist yet.
- **Scenario 3:** PUT errors because the PR is already `MERGED` — why not automatically recreate the PR?
- **Scenario 4:** POST times out — why must you re-GET before retrying?

Learners record likely causes, data to inspect, and safe remediation. Never weaken repository permissions or branch restrictions merely to make a test pass.

### Part F — DevOps Integration Review

1. Does PR creation automatically run a pipeline? What conditions apply in `bitbucket-pipelines.yml`?
2. Are reviewers added via API guaranteed to be mandatory approvers?
3. If the source SHA changes after a push, are prior CI results still sufficient?
4. Why must a bot never use `PUT {"state":"MERGED"}`?
5. When receiving webhook retries, what key/idempotency avoids creating duplicate PRs?
6. For a PR from a fork, which repository goes in the URL vs. the `source` JSON?

### Acceptance Criteria

| Criterion | Passing indicator |
| --- | --- |
| Right Cloud API | Uses `api.bitbucket.org/2.0` host and `pullrequests`. |
| Safe authentication | Correct token type/scope/permissions, no leaked credentials. |
| Proper PR creation | Has title, source, destination, right target repo; authorized POST. |
| Complete querying | Uses `GET` list/detail, `q`/`sort`, `next` pagination. |
| Controlled updates | Only PUTs OPEN PRs, checks before/after, avoids overwrites. |
| Deduplication | GET before POST, re-queries on timeout, handles concurrent jobs. |
| Code review | Does not equate reviewer list with approval or PR creation with merge. |
| CI/CD | Cross-checks source SHA, pipeline runs, and deployment permissions. |
| Audit | Includes PR ID/link, HTTP status, timestamp, and real or simulated outcome notes. |

## 15. Common Mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Using `/rest/api/latest/projects/...` on Bitbucket Cloud | Wrong API and schema | Use Cloud `/2.0/repositories/.../pullrequests`. |
| Putting the source fork repository in the URL | PR created against wrong destination | URL must be destination; source repo goes in JSON. |
| Creating PR before pushing branch | 400/invalid branch | Push source ref, then confirm branch exists. |
| Omitting destination | PR targets unintended default branch | Specify destination branch explicitly in automation. |
| Passing display names for reviewers | Wrong person selected, privacy violation | Use valid UUIDs where supported by the API. |
| Assuming `201` = sufficient approvals | Bypassed code review | Inspect reviewers, approval/merge checks, and CI separately. |
| Reading only the first page of GET list | Missed PRs | Follow `next` until exhausted. |
| Assuming absent `reviewers` in list means zero reviewers | Inaccurate reporting | GET individual PR or request appropriate `fields`. |
| Concatenating `q` without URL encoding | Broken query or wrong filter | Use `--data-urlencode`/HTTP client params. |
| PUTting full object from stale read | Overwrites descriptions/reviewers | Send only needed fields; compare latest data. |
| PUTting a Merged PR | State error | Only PUT `OPEN` PRs; never try reopening via state. |
| Immediately re-POSTing after timeout | Duplicate PRs | GET to check before retrying; use idempotency. |
| Assuming PUT metadata alters code | PR lacks Git changes | Use Git commit/push separately. |
| Treating `403` as reason to grant Admin | Over-privileged access | Check scopes, repo access, and policies. |
| Disabling merge checks when a bot errors | Risk of merging unreviewed code to main | Address the underlying blocking condition. |
| Logging tokens, raw descriptions, or sensitive data | Secret/PII leak | Secret manager, masking, and minimal logging. |
| Using stranger-supplied API URLs as fetch targets | SSRF/exfiltration risk | Allowlist host/path and restrict redirects. |

## 16. Self-Check Questions

**1. What is the Cloud endpoint to create a PR?**  
`POST https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests`, where the repository in the URL is the PR **destination**.

**2. What are the two minimal fields in a PR creation JSON?**  
`title` and `source.branch.name`. `destination.branch.name` can also be specified to explicitly pick the target branch.

**3. If destination is omitted, what does Bitbucket Cloud default to?**  
The destination repository's main branch (`repository.mainbranch`) per PR creation docs; automation should still declare it explicitly.

**4. When creating a PR from a fork, where does the source repository go?**  
Inside `source.repository` in the JSON; the POST URL always targets the destination repository.

**5. Does `reviewers[]` guarantee sufficient approvals to merge?**  
No. It is an invited list; approvals and merge checks are separate mechanisms.

**6. Why might both `read:pullrequest:bitbucket` and `write:pullrequest:bitbucket` be needed for write tokens per documentation?**  
API token scopes may require both; scopes also do not replace repository permissions of the token's identity.

**7. How do you retrieve every PR in a repository?**  
GET the collection, read `values[]`, and follow `next` URLs until exhausted, not just the first page.

**8. What are `q` and `sort` used for?**  
`q` filters records by supported fields/expressions; `sort` orders results, e.g., `-updated_on`.

**9. Why must `fields` retain `next` when filtering responses?**  
Because dropping the next-page URL prevents the app from fetching all results.

**10. When can a PR be updated with PUT?**  
Per the Cloud API, only **open PRs** can be updated; permissions and altered fields must also be valid.

**11. Does PUTting title/description create a new commit?**  
No. PR metadata is separate from Git code; modifying code requires commit/push.

**12. Why must updating reviewers via PUT be tested carefully?**  
Because it is an account list and the operation may replace the whole list, accidentally dropping required reviewers.

**13. Can you merge a PR with `PUT {"state":"MERGED"}`?**  
No. Merging has its own endpoint `POST /pullrequests/{id}/merge`, governed by permissions and merge checks.

**14. What should you do if POST times out?**  
Re-GET to verify whether the PR was already created; do not blindly re-POST since the first request may have succeeded on the server.

**15. Why shouldn't you use PR ID alone as a key in a centralized database?**  
Because PR IDs are scoped per repository; combine repository identity with PR ID.

**16. Is an OPEN PR with an older green pipeline definitely ready to merge?**  
No. Verify current source SHA, reviewers/approvals, merge checks, permissions, and build status matching the target revision.

**17. Why validate `next` URLs before calling them automatically?**  
To avoid sending credentials to untrusted hosts via URLs/redirects; allow only valid API URLs.

**18. When should automation stop instead of modifying a PR?**  
When repo/branch is unclear, permissions are missing, multiple candidate PRs exist, state is invalid, content changed concurrently, or CI/security policies are unmet.

## References

1. [Bitbucket Cloud REST API — Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/) — Endpoints to create, list, get, update, and related review/merge actions.
2. [Bitbucket Cloud REST API — Introduction](https://developer.atlassian.com/cloud/bitbucket/rest/intro/) — `q`, `sort`, `fields`, pagination, JSON structure, and API conventions.
3. [Bitbucket Cloud REST API — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#authentication) — Authentication/token guidance, choosing the right credential type.
4. [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) — PR configuration, merge strategies, and related conditions.
5. [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Merge checks and merge controls.
6. [Use pull requests for code review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/) — Reviewer roles and PR lifecycle.
7. [Bitbucket Cloud REST API — Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/) — Reading repositories, refs, and related permissions when preparing PRs.

## Summary

Bitbucket Cloud REST API v2.0 enables **POST creating**, **GET listing/reading**, and **PUT updating** pull requests in a destination repository. Creating a PR requires at minimum **`title`** and **`source.branch.name`**; automation should specify **`destination`** explicitly to prevent targeting the wrong branch. When querying, handle **`q`, `sort`, `fields`, and `next` pagination**; when updating, act only on **open PRs**, re-read current data, avoid concurrent overwrites, and verify results after PUT. Tokens must match the required type/scopes, hold valid repository permissions, and remain secret. Finally, **the PR API does not replace Git push, code review, merge checks, Pipelines, or deployment**: releasable code must be verified by commit SHA, reviewers, CI, and dedicated merge/release workflows. Following these principles lets teams automate Bitbucket collaboration **with traceability and safety**.
