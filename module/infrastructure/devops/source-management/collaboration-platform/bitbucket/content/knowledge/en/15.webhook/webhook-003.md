# Reading Payload Structures, Event Types, and Resource Identifiers in Bitbucket Webhooks

## Learning Objectives

After this lesson, the learner will be able to:

1. Identify the Bitbucket Cloud webhook delivery flow via **HTTP POST**: target URL, HTTP headers, and **JSON payload** content.
2. Distinguish **event key**, **hook UUID**, **request UUID**, and business identifiers such as **repository UUID, pull request ID, branch name, commit SHA, and actor UUID**.
3. Read and interpret data for `repo:push`, `pullrequest:created`, `pullrequest:updated`, `pullrequest:fulfilled`, approval, comment, and build status events.
4. Safely handle **missing fields, `null`, empty arrays, truncated data (`truncated`)**, or version-dependent changes; never assume a push updates only one branch.
5. Verify webhook origin via **HMAC signatures over the raw request body**, classify events before processing, and apply **idempotency** on retries.
6. Use verified data to connect Git repositories, branches, PRs, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and release workflows in a controlled manner.
7. Test webhooks using request history and sandbox payloads, and diagnose structural, permission, security, and identity errors.

This lesson belongs to the **Webhook** chapter of the **COLLABORATION_BITBUCKET** module. In Bitbucket, workspaces, repositories, branches, and pull requests are the sources of collaboration events; external systems can use webhooks to notify teams, sync Jira, update dashboards, or trigger CI/CD. However, receiving an HTTP request **is not enough to conclude that a change has been reviewed, merged, tested, or deployed successfully**: that depends on the **event type, identified target, and verification evidence**.

> **Scope:** Focuses on **Bitbucket Cloud repository webhooks** and related REST APIs. Forge, Connect, Bitbucket Data Center, or third-party integration webhooks may use different event names, structures, or authentication mechanisms. The JSON examples below are **condensed to teach how to read them**, not full mandatory schemas; URLs, UUIDs, SHAs, accounts, and states are all illustrative data.

## 1. How Do Webhooks Transmit Information?

A webhook is an **event-driven notification** mechanism: you register a receiving URL and the events to listen for; when a matching event occurs, Bitbucket Cloud sends an HTTP POST containing data describing the event.

Example: the Checkout team wants to send notifications to an internal review system when a new PR is created, or send a signal to CI when commits are pushed to a feature branch.

```mermaid
flowchart LR
    A["Bitbucket Cloud<br/>repo / PR / review"] --> B["Webhook subscription<br/>URL + event keys + secret"]
    B -- "HTTP POST headers + JSON" --> C["Webhook receiver"]
    C --> D{"Verify HMAC<br/>and classify event"}
    D -- "Invalid" --> E["Reject + log safely"]
    D -- "Valid" --> F["Check repo/branch/PR<br/>and deduplicate"]
    F --> G["Queue / CI / notify / audit"]
    G --> H["Verify state<br/>via API and CI/CD"]
```

A webhook subscription typically includes:

| Component | Example | Function |
| --- | --- | --- |
| **Subject** | Repository `acme-lab/checkout-api` | Event source monitored by the webhook configuration. |
| **URL** | `https://hooks.example.internal/bitbucket` | Receiving HTTPS endpoint. Illustrative URL; the endpoint must be reachable by Bitbucket. |
| **Event keys** | `repo:push`, `pullrequest:created` | Set of events to deliver. |
| **Secret** | Random secret stored in a secret manager | Used to verify the HMAC of the request body. |
| **Active status** | Enabled/disabled | Controls whether the subscription emits events. |

**A webhook is not a full copy of the repository** and does not replace the REST API when current state is needed. A payload is **an event snapshot at emission time**, and may be incomplete, truncated, or delayed.

### 1.1. Push, PR, and Deployment Are Not Equivalent

- `repo:push`: one or more Git refs were pushed/updated; **does not mean a PR was merged**.
- `pullrequest:created`: a PR was created; **does not prove it was reviewed or tested**.
- `pullrequest:approved`: a single approval action occurred; **does not prove all merge checks passed**.
- `pullrequest:fulfilled`: the PR was merged in Bitbucket; **does not prove production was updated**.
- `repo:commit_status_updated`: a commit's build/status was updated; **not a general-purpose deployment webhook**.
- `pipeline:span_created`: a Pipelines OpenTelemetry trace event when supported/configured, **not the same schema** as `repo:push`.

Because a single user action can emit **multiple events**, the receiving system must handle each event type independently and never rely on strict ordering between them.

## 2. Dissecting an HTTP Webhook Request

An actual request has **two logical parts**:

1. **HTTP headers** — describe the event key, webhook subscription, request, attempt number, and signature.
2. **JSON body** — contains business data such as `actor`, `repository`, `push`, or `pullrequest`.

Illustrative example:

```http
POST /bitbucket/webhook HTTP/1.1
Host: hooks.example.internal
Content-Type: application/json
X-Event-Key: repo:push
X-Hook-UUID: {11111111-1111-4111-8111-111111111111}
X-Request-UUID: {22222222-2222-4222-8222-222222222222}
X-Attempt-Number: 1
X-Hub-Signature: sha256=<digest-hex-computed-from-raw-body>

{"actor": {"uuid": "{...}"},
 "repository": {"uuid": "{...}", "full_name": "acme-lab/checkout-api"},
 "push": {"changes": []}}
```

This is an **illustrative request**; the placeholder `<digest-hex-computed-from-raw-body>` cannot be used as a valid signature. For webhooks with a secret, the HMAC must be computed over the **exact JSON bytes received**, not over re-ordered or pretty-printed JSON.

### 2.1. Table of HTTP Headers to Understand

| Header | Meaning | Used to |
| --- | --- | --- |
| `X-Event-Key` | Event type code, e.g., `repo:push` | Select the appropriate logic/schema. |
| `X-Hook-UUID` | UUID of the **webhook subscription** that fired | Identify which webhook configuration sent it; select the right secret/tenant. |
| `X-Request-UUID` | UUID of the webhook delivery request | Logging/correlation and analyzing deliveries/retries. |
| `X-Attempt-Number` | Number of times Bitbucket has tried sending the payload | Identify retries and measure delivery failures. |
| `X-Hub-Signature` | HMAC formatted as `method=hex-digest`, currently `sha256` | Verify the request if a secret is configured on the webhook. |
| `Content-Type` | Usually `application/json` | Identify the body format and choose a safe parser. |

Per the event payloads documentation, the four headers `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, and `X-Attempt-Number` are included in deliveries; `X-Hub-Signature` **is generated only when the webhook has a secret configured**.

**Never use `X-Event-Key` in place of authentication.** Any HTTP client can set this header arbitrarily. Verify the signature and restrict webhooks to authorized repositories/tenants before triggering tasks.

### 2.2. Three UUIDs with Different Meanings

| Identifier | Layer | Does it answer "which source code changed"? |
| --- | --- | --- |
| `X-Hook-UUID` | Webhook configuration | No. One hook can emit many event types and deliveries. |
| `X-Request-UUID` | HTTP delivery/request | No. Helps track deliveries and retries. |
| `repository.uuid` | Git repository | Identifies **which repo**, though branch and commit SHA are still needed. |
| `actor.uuid` | Account that triggered the event | Does not identify code; used for identity auditing. |
| `pullrequest.id` | PR within a repository | Must be paired with the repository to uniquely identify a PR. |

**Do not confuse request UUID with PR ID or commit hash.** In particular, retried events can carry the same business content with different HTTP traces; do not rely solely on request UUID to ensure a business job runs only once.

### 2.3. HTTP Status and Delivery Lifecycle

The receiver should return a **2xx** response after verifying the signature and **persisting/enqueuing the event safely**. Heavy work (builds, multiple API calls, deployments) should be delegated to a separate worker.

Atlassian notes in its troubleshooting guide:

- A webhook request **times out after about 10 seconds** if no response is received.
- For **5xx** responses, Bitbucket may retry **up to two more times**; the `X-Attempt-Number` header helps analyze attempts.
- Oversized deliveries may not be sent: the troubleshooting docs specify a **256 KB** payload threshold.
- These details are subject to change; verify current documentation and request logs at operation time.

**Do not treat retries as an absolute "exactly once" guarantee.** Design an idempotent receiver and implement reconciliation for lost events.

## 3. Reading the Main Event Key Groups

Bitbucket Cloud events use an **identifier string** consisting of a resource prefix and an action. The `X-Event-Key` header is the classification source; **never infer the event type solely from which JSON fields are present**.

| Event key | When emitted | Notable data |
| --- | --- | --- |
| `repo:push` | A push updates Git refs | `actor`, `repository`, `push.changes[]`. |
| `repo:fork` | A fork is created | `actor`, repo, and fork info. |
| `repo:updated` | Repository metadata is edited | `repository` and event metadata. |
| `repo:commit_status_created` | Commit/build status is created | `commit_status` and related commit/repository. |
| `repo:commit_status_updated` | Commit/build status changes | `commit_status` with current state. |
| `pullrequest:created` | New PR | `pullrequest`, `actor`, `repository`. |
| `pullrequest:updated` | PR updated | `pullrequest` and current details. |
| `pullrequest:approved` | Reviewer approves | `approval` and PR. |
| `pullrequest:unapproved` | Approval removed | `approval` and PR. |
| `pullrequest:changes_request_created` | Reviewer requests changes | `changes_request`, PR. |
| `pullrequest:changes_request_removed` | Change request removed | `changes_request`, PR. |
| `pullrequest:fulfilled` | PR was **merged** | PR, repo, and actor. |
| `pullrequest:rejected` | PR was **declined** | PR, repo, and actor. |
| `pullrequest:comment_created` | New comment posted | `comment`, PR, and repo. |
| `pullrequest:comment_updated` | Comment edited | `comment`, PR, and repo. |
| `pullrequest:comment_deleted` | Comment deleted | `comment`, PR, and repo. |
| `pullrequest:comment_resolved` | Comment resolved (if event available) | `comment`, PR, and repo. |
| `pullrequest:comment_reopened` | Comment reopened (if event available) | `comment`, PR, and repo. |
| `issue:created` / `issue:updated` | Bitbucket repository issue tracker | `issue`, repo, and actor; **not a Jira issue webhook**. |
| `pipeline:span_created` | Pipelines OpenTelemetry trace when configured | OTel JSON Protobuf payload, schema differs from PR/push. |

The list may be updated over time. Not all events are enabled by default in a webhook. Valid events can be inspected via REST `GET /2.0/hook_events/{subject_type}` or selected under triggers in **Repository settings → Webhooks** per permissions.

**Especially easy to confuse:** Bitbucket uses `pullrequest:fulfilled` for **Merged**, not `pullrequest:merged`; and `pullrequest:rejected` for **Declined**, not `pullrequest:declined`. UI labels and event keys do not always match verbatim.

### 3.1. Do Not Confuse Commit Status with Deployment

`repo:commit_status_created` and `repo:commit_status_updated` are **build/commit statuses** posted by Bitbucket or a CI tool. Reading the status may show `SUCCESSFUL`, `FAILED`, `INPROGRESS`, or other states depending on schema.

They are **not certification** that a service has been deployed to production. If a deployment system needs to track releases, it must combine artifact details, pipeline runs, environments, and actual deployment records. Some features emit Pipelines OTel traces via `pipeline:span_created`; never parse this event as a regular `commit_status` JSON.

### 3.2. Different Business Meanings Across PR Events

- **Created**: PR opened, can notify reviewers.
- **Updated**: PR metadata or state changed, may require re-reading the current diff.
- **Approved / unapproved**: reviewer changed their review decision; does not mean all checks passed.
- **Changes request created/removed**: signal that edits are needed; distinct from a regular comment.
- **Fulfilled**: PR has been merged; can update release dashboards, does not deploy automatically.
- **Rejected**: PR was declined/closed; must not be treated as merged.
- **Comment events**: used to sync discussions, tasks, or audits; minimize PII exposure.

Process only events that the system **subscribed to and is authorized for**; handle unknown events safely by logging the type without triggering deployments.

## 4. Resource Identifiers: Choosing the Right Key

A webhook can contain many "id", "name", "uuid", and "hash" fields. Reading the right field prevents misassociating repos or PRs when different workspaces share similar slug names.

| Resource | Useful field | How to interpret |
| --- | --- | --- |
| Workspace | `repository.workspace.uuid` or available workspace info | Organizational scope owning the repo. |
| Repository | `repository.uuid` | Stable key to identify a repo across slug/name renames. |
| Repository locator | `repository.full_name` | Human-readable `workspace_slug/repo_slug` string, can change on rename/transfer. |
| Repository web URL | `repository.links.html.href` | UI link; **do not use alone as a long-term key**. |
| User/actor | `actor.uuid`, `actor.account_id` when present | Account identity; supported fields vary by actor/payload type. |
| User display name | `actor.display_name` | Display only; can change, collide, or be absent. |
| Git branch | `push.changes[i].new.name` or `pullrequest.source.branch.name` | Ref name; can be updated or deleted. |
| Git commit | `target.hash` or `pullrequest.source.commit.hash` | SHA of a specific Git revision. |
| Pull request | `pullrequest.id` **paired with destination repository** | ID meaningful within a single repository, not a globally unique key. |
| Comment | `comment.id` with repo/PR | Identifies a comment within its context. |
| Delivery | `X-Request-UUID` with `X-Hook-UUID` | Tracks HTTP requests; distinct from business entities. |

### 4.1. Why Not Use `pullrequest.id` Alone?

Two different repositories can both have PR `#42`:

```text
acme-lab/checkout-api       #42
acme-lab/catalog-web        #42
```

A proper application key typically combines **`repository.uuid` + `pullrequest.id`**, not just the number `42`. For cross-repository PRs from forks, check `pullrequest.source.repository` and `pullrequest.destination.repository` to see where **source differs from destination**.

### 4.2. Actor Is Not Necessarily the Commit or PR Author

In `repo:push`, `actor` is the **account that initiated the push**, not necessarily the author of every commit. In a PR:

- `actor`: the user who performed the **triggering action** (created, updated, approved, merged, etc.).
- `pullrequest.author`: the creator of the PR.
- `pullrequest.reviewers[]`: list of PR reviewers at payload time.
- `commit.author`: commit author identity recorded in Git.

**Never use display name for authorization**, and do not treat a push by a bot as proof that the bot authored all the code. Use UUID/account ID when present, and query actual permissions from an authoritative system.

### 4.3. Branch Name Is Not Commit SHA

`feature/PAY-142-validate-order` can move from SHA A to SHA B after a push or rebase. The commit SHA identifies the exact revision. If a webhook triggers a job, store the **SHA from the payload** and pin the job to that revision instead of having a delayed worker read `main` after it has moved.

**The same branch name can exist in multiple repositories/forks.** Combine repo identity + ref name + target SHA when storing branch state.

## 5. Reading `repo:push` Properly

`repo:push` is the most important example for understanding **ref changes**. The body typically contains:

```text
actor
repository
push
└── changes[]                 # May contain multiple refs
    ├── old                   # Ref before push or null
    ├── new                   # Ref after push or null
    ├── created               # bool
    ├── closed                # bool
    ├── forced                # bool
    ├── commits[]             # May be capped
    ├── truncated             # bool
    └── links                 # API/HTML/diff URLs if present
```

### 5.1. Condensed Example Payload

```json
{
  "actor": {
    "type": "user",
    "uuid": "{33333333-3333-4333-8333-333333333333}",
    "display_name": "Dev QA"
  },
  "repository": {
    "type": "repository",
    "uuid": "{44444444-4444-4444-8444-444444444444}",
    "full_name": "acme-lab/checkout-api",
    "name": "checkout-api"
  },
  "push": {
    "changes": [
      {
        "old": {
          "type": "branch",
          "name": "feature/PAY-142-validate-order",
          "target": {"type": "commit", "hash": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}
        },
        "new": {
          "type": "branch",
          "name": "feature/PAY-142-validate-order",
          "target": {"type": "commit", "hash": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}
        },
        "created": false,
        "closed": false,
        "forced": false,
        "commits": [
          {
            "type": "commit",
            "hash": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "message": "PAY-142 Validate positive quantity"
          }
        ],
        "truncated": false
      }
    ]
  }
}
```

Repeated-character SHAs and UUIDs are for instructional use only. This example intentionally **omits many fields** found in real payloads, such as `links`, commit metadata, workspace, and actor details.

### 5.2. Layer-by-Layer Reading Guide

1. The `X-Event-Key: repo:push` header indicates this is a Git push notification.
2. `repository.uuid` identifies the repository; `full_name` assists display and path checks.
3. `actor.uuid` is the account that pushed, not the commit author name.
4. `push.changes` is an **array**: iterate through all elements, not just `[0]`.
5. `old.target.hash` and `new.target.hash` describe the before/after state of the ref when present.
6. `new.type` and `new.name` indicate the branch/tag/ref updated.
7. `created`, `closed`, and `forced` provide context for creation, deletion, or force-push.
8. `commits` contains only a subset of commits included in the payload; **do not treat it as the complete list**.
9. `truncated` indicates the commit list was cut off; if all commits are needed, query the appropriate API.

### 5.3. Branch Creation, Deletion, and Force Push

| Scenario | Common indicators | Handling |
| --- | --- | --- |
| Pushing new commits to an existing branch | Same `old`/`new` name, `created=false`, `closed=false` | Extract new SHA; process job for the right branch/SHA. |
| Creating a branch | `created=true`, `old` may be `null` | Do not access `old.target.hash` if `old=null`. |
| Deleting a branch | `closed=true`, `new` may be `null` | Do not trigger a build on a nonexistent `new.target.hash`. |
| Force push/rebase | `forced=true` | Flag history rewrite; re-read revision/PR before running checks. |
| Push updating multiple refs | `changes` contains multiple items | Process each ref independently; do not attribute all changes to one branch. |
| Large commit push | `truncated=true` | Fetch complete data via REST API when authorized. |

Per Atlassian documentation, the `commits` array inside each `changes[]` entry holds **at most the 5 most recent commits** and may include commits from the ref's existing history when a new branch is created. Therefore, **never use `commits.length` as the count of newly pushed commits**. Even when `truncated=false`, understand the ref change semantics before compiling accurate metrics.

### 5.4. Do Not Confuse Tags with Branches

When `new.type` is `tag` instead of `branch`, the release flow may differ. Verify:

- Ref type and name, not just a name like `v1.2.3`.
- Commit/tag target and tag signature verification if required by policy.
- Release tag policy, tag push permissions, and CI triggers.
- Ref update history if a tag was moved.

Never trigger a production deployment just because a ref starts with `release/` or `v`; verify **exact ref type, exact repository, permissions, CI status, and approvals**.

## 6. Reading Pull Request Payloads

The PR event family uses `pullrequest` as its primary object, along with top-level `actor` and `repository`. Key fields:

```text
actor                        # User who performed the action
repository                   # Destination repository of the PR/event
pullrequest
├── id                       # PR number within the repository
├── title, description, state
├── draft                    # When supported by payload/feature
├── author                   # User who created the PR
├── source
│   ├── branch.name
│   ├── commit.hash
│   └── repository           # May be a fork
├── destination
│   ├── branch.name
│   ├── commit.hash
│   └── repository
├── merge_commit             # May be null/absent depending on state
├── reviewers[], participants[]
├── created_on, updated_on
└── links                    # API and HTML
```

### 6.1. Condensed `pullrequest:created` Payload

```json
{
  "actor": {
    "uuid": "{55555555-5555-4555-8555-555555555555}",
    "display_name": "Developer A"
  },
  "repository": {
    "uuid": "{66666666-6666-4666-8666-666666666666}",
    "full_name": "acme-lab/checkout-api"
  },
  "pullrequest": {
    "id": 42,
    "title": "PAY-142 Reject non-positive quantity",
    "description": "Validation and unit tests",
    "state": "OPEN",
    "draft": false,
    "author": {"uuid": "{55555555-5555-4555-8555-555555555555}"},
    "source": {
      "branch": {"name": "feature/PAY-142-validate-order"},
      "commit": {"hash": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"},
      "repository": {
        "uuid": "{66666666-6666-4666-8666-666666666666}",
        "full_name": "acme-lab/checkout-api"
      }
    },
    "destination": {
      "branch": {"name": "main"},
      "commit": {"hash": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"},
      "repository": {
        "uuid": "{66666666-6666-4666-8666-666666666666}",
        "full_name": "acme-lab/checkout-api"
      }
    },
    "reviewers": [],
    "participants": [],
    "links": {
      "html": {"href": "https://bitbucket.org/acme-lab/checkout-api/pull-requests/42"}
    }
  }
}
```

The payload above is a **trimmed illustration**, not a sample suitable for HMAC verification against a real Bitbucket event. Repeated-character SHAs are used to make source and destination easy to distinguish.

### 6.2. Identifying Which PR, From Where to Where

1. Take the top-level `repository.uuid` as the repository receiving the PR.
2. Combine `repository.uuid + pullrequest.id` to store the PR key.
3. `pullrequest.source.repository.uuid` and `source.branch.name` show the **source repo/branch**; the source repo may be another user's fork.
4. `pullrequest.source.commit.hash` shows the source revision **at event time**.
5. `pullrequest.destination.repository.uuid` and `destination.branch.name` indicate the intended merge target.
6. `pullrequest.destination.commit.hash` shows the destination branch head at payload time, which may no longer be HEAD when a delayed worker runs.
7. `pullrequest.state` and `X-Event-Key` identify whether the event is open, updated, merged, or declined.
8. `reviewers[]` lists assigned reviewers at payload time; **it is not the count of approvals passing merge checks**.

Fork example:

```text
Source:      mai-labs/checkout-api : feature/PAY-142-validate-order
Destination: acme-lab/checkout-api : main
PR ID:       42 in acme-lab/checkout-api
```

Checking only `source.repository.full_name` risks attributing the PR to the fork rather than the destination repository enforcing review/merge policies. Always check **both repositories**.

### 6.3. Reading `pullrequest:fulfilled` and Merge State

When `X-Event-Key = pullrequest:fulfilled`, Bitbucket reports that a PR has been **merged**. You can update a "PR completed" dashboard, but keep in mind:

- A merged PR state **does not mean the production pipeline has run**.
- `pullrequest.merge_commit` can depend on the merge strategy; do not assume every PR creates a dedicated merge commit (squash and fast-forward produce different histories).
- To determine the actual commit on the destination branch, you may need to call the Bitbucket REST API/fetch latest refs and compare the commit graph.
- A `repo:push` updating `main` may arrive alongside the merge; do not trigger two release jobs just because both events arrived.

When `X-Event-Key = pullrequest:rejected`, the PR was **declined**, not deleted from Git. Classify accurately to avoid misreporting completion metrics.

### 6.4. Approvals, Changes Requested, and Comments

| Event | Key fields to read | Valid conclusion |
| --- | --- | --- |
| `pullrequest:approved` | `actor`, `approval.user`, `approval.date` | An approval action occurred. |
| `pullrequest:unapproved` | `actor`, `approval`, PR | An approval was removed. |
| `pullrequest:changes_request_created` | `changes_request.user/date` | Changes were requested. |
| `pullrequest:changes_request_removed` | `changes_request.user/date` | A change request was removed. |
| `pullrequest:comment_created` | `comment`, `actor`, and PR | A new comment exists; not necessarily a blocker. |
| `pullrequest:comment_resolved` | `comment` and PR if event enabled | A comment was marked resolved; **does not prove the code is correct**. |

Depending on product tier/version, "changes requested" and "comment resolved" events may vary in the event catalog. Verify supported triggers before subscribing.

**Important:** `comment.content`, `pullrequest.description`, and user-supplied fields must be treated as **untrusted text**. Never render their HTML/Markdown onto an admin page without escaping, and never interpret comment content as shell commands or workflow instructions.

## 7. Safely Reading Repository, Actor, Comment, and Build Status Objects

### 7.1. Repository Object

Per Atlassian's Event payloads docs, the repository object includes fields such as `uuid`, `name`, `full_name`, `workspace`/`project` details, and `links` (depending on event/schema).

Condensed example:

```json
{
  "type": "repository",
  "uuid": "{66666666-6666-4666-8666-666666666666}",
  "name": "checkout-api",
  "full_name": "acme-lab/checkout-api",
  "is_private": true,
  "workspace": {
    "slug": "acme-lab"
  },
  "links": {
    "html": {"href": "https://bitbucket.org/acme-lab/checkout-api"}
  }
}
```

Prefer `uuid` as the **internal storage identifier** when available. `full_name` is helpful for display and path matching, though it can change if a repository is renamed or transferred. Never construct outbound fetch URLs directly from unvalidated request strings, to prevent SSRF if downstream code retrieves data from those URLs.

### 7.2. Actor and Permissions

The actor in a webhook can be a **User, Team, or AppUser** depending on the event. Never assume `nickname`, `account_id`, or email is always present. Never use `display_name` alone as a key or to infer permissions:

- `actor.uuid`: generally more durable than display name when available.
- `actor.display_name`: for UI display; can change or collide.
- `actor.links`: links to the entity if returned by the schema.
- `commit.author`: the Git commit author, which can differ from the pushing actor.
- Actual authorization belongs to the access control system, not claims inside a payload.

### 7.3. Commit/Build Status

For `repo:commit_status_created` or `repo:commit_status_updated`, the payload can include a `commit_status` object:

```json
{
  "actor": {"uuid": "{55555555-5555-4555-8555-555555555555}"},
  "repository": {
    "uuid": "{66666666-6666-4666-8666-666666666666}",
    "full_name": "acme-lab/checkout-api"
  },
  "commit_status": {
    "key": "unit-tests",
    "name": "Checkout unit tests",
    "state": "SUCCESSFUL",
    "url": "https://ci.example.invalid/builds/213"
  }
}
```

**This is only condensed illustrative JSON.** In real integrations, inspect the `commit_status` schema and associated commit, status outcome, CI system key, run URL, and revision. Never treat `state=SUCCESSFUL` as proof that all tests passed or a release was deployed; it may represent a single small job turning green.

### 7.4. Payloads Do Not Store Complete History

- `links` may contain convenient API/UI URLs for fetching details; call only allowlisted domains/endpoints.
- An event may lack the latest state because additional commits or PR updates occurred before processing.
- Events may introduce **new fields in the future**, so parsers should safely ignore benign additional properties.
- `null` fields and empty arrays are valid data states in many events, not always server errors.

## 8. Verifying Signatures and Parsing Payloads Safely

### 8.1. Why Checking JSON Alone Is Not Enough

Any HTTP client can send:

```json
{
  "repository": {"uuid": "{66666666-6666-4666-8666-666666666666}"},
  "pullrequest": {"id": 42, "state": "MERGED"}
}
```

If the receiver trusts the JSON immediately, an outsider could forge "PR merged" and trigger a release. **You must verify that the request came from a webhook with a matching secret before trusting business fields.**

Per Bitbucket Cloud documentation, when a webhook has a **Secret**, the server receives the header:

```http
X-Hub-Signature: sha256=<hex-digest>
```

The signature is an **HMAC** computed over the **raw bytes of the HTTP body** using the secret. Never parse JSON and re-serialize with `JSON.stringify` before computing HMAC, because key order, whitespace, or Unicode escaping can differ.

### 8.2. Verification Steps

1. Read the raw request body as a **Buffer/bytes**, enforcing payload size limits and timeouts.
2. Confirm the `X-Hook-UUID` header matches an authorized subscription.
3. Look up the secret for that subscription from a secret manager; never store it in Git.
4. Read `X-Hub-Signature` and validate the algorithm and hex format.
5. Compute HMAC-SHA256 over the **raw body** and compare using a **constant-time** function.
6. If the signature is missing or invalid in a flow requiring signatures, **reject and execute no side effects**.
7. After authentication, parse JSON and check that the event key and repository ID are in the allowlist.
8. Validate the minimal schema for that specific event; apply business logic and deduplication.
9. Return a 2xx response after **safely persisting/enqueuing**, without holding the HTTP request open for builds/deployments.

Atlassian uses `sha256` in current documentation, though algorithms may be expanded in the future. **Never automatically accept weak/unapproved algorithms**; expand the allowlist intentionally.

### 8.3. Node.js Express Example: Illustrating Verification + Classification Only

The code below **does not trigger CI or deployments**; it verifies a webhook configured with a secret and logs a sanitized metadata summary. Its purpose is to show the proper sequence: **raw bytes → HMAC → JSON parse → target check → processing**.

```javascript
const express = require('express');
const { createHmac, timingSafeEqual } = require('node:crypto');

const app = express();
const secret = process.env.BITBUCKET_WEBHOOK_SECRET;
const expectedHook = process.env.EXPECTED_HOOK_UUID;
const expectedRepo = process.env.EXPECTED_REPOSITORY_UUID;

if (!secret || !expectedHook || !expectedRepo) {
  throw new Error('Missing required webhook configuration');
}

const allowedEvents = new Set([
  'repo:push',
  'pullrequest:created',
  'pullrequest:updated',
  'pullrequest:fulfilled',
  'pullrequest:rejected'
]);

app.post(
  '/bitbucket/webhook',
  express.raw({ type: 'application/json', limit: '256kb' }),
  (req, res) => {
    if (!Buffer.isBuffer(req.body)) return res.sendStatus(415);
    if (req.get('X-Hook-UUID') !== expectedHook) {
      return res.sendStatus(403);
    }

    const received = req.get('X-Hub-Signature') || '';
    const match = /^sha256=([0-9a-f]{64})$/i.exec(received);
    if (!match) return res.sendStatus(401);

    const actual = Buffer.from(match[1], 'hex');
    const expected = createHmac('sha256', secret).update(req.body).digest();
    if (actual.length !== expected.length ||
        !timingSafeEqual(actual, expected)) {
      return res.sendStatus(401);
    }

    let body;
    try {
      body = JSON.parse(req.body.toString('utf8'));
    } catch {
      return res.sendStatus(400);
    }

    const eventKey = req.get('X-Event-Key');
    if (!allowedEvents.has(eventKey)) return res.sendStatus(204);
    if (body?.repository?.uuid !== expectedRepo) {
      return res.sendStatus(403);
    }

    if (eventKey === 'repo:push' &&
        !Array.isArray(body?.push?.changes)) {
      return res.sendStatus(422);
    }
    if (eventKey.startsWith('pullrequest:') &&
        !Number.isInteger(body?.pullrequest?.id)) {
      return res.sendStatus(422);
    }

    // Demo: log filtered metadata only; never log raw body/secret.
    console.log({
      eventKey,
      repositoryUuid: body.repository.uuid,
      prId: body.pullrequest?.id || null,
      changeCount: body.push?.changes?.length || 0
    });

    // Production: must persist/enqueue durably + enforce idempotency
    // before acknowledging success; this demo omits that step.
    return res.sendStatus(200);
  }
);

app.listen(Number(process.env.PORT || 8080));
```

**Example limitations:** Requires installing `express`, configuring HTTPS on a reverse proxy, securing the endpoint, testing signatures against real payloads, and implementing durable queue persistence. When receiving multiple subscriptions, maintain a **mapping of Hook UUID → secret → allowed repositories**, never one shared secret across all tenants. Never treat `console.log` as a business queue or complete audit log.

### 8.4. HMAC and Authorization Are Two Separate Layers

A valid signature proves the content matches a **known webhook secret**. It does not prove:

- The `actor` has permission to deploy to production.
- The PR still satisfies merge checks when the worker executes.
- The repository has not been transferred to another workspace or had its permissions changed.
- The event is not being replayed from an older request.
- The payload contains complete commit/PR details.

For critical actions, beyond HMAC you must check the **repository allowlist, service identity permissions, live state on the Bitbucket API, commit SHA, and CI/CD gates**.

## 9. Retries, Idempotency, and Event Ordering

### 9.1. Why Deduplicate?

Suppose the receiver gets `pullrequest:fulfilled` and triggers a release pipeline. If the first request hits HTTP 500 after the job was created, Bitbucket may retry. Uncontrolled reprocessing could trigger **two releases** for the same PR.

Even if you only log deliveries, duplicate processing can make a dashboard count a merged PR twice.

### 9.2. Keys You Can Use

| Goal | Suggested key | Note |
| --- | --- | --- |
| Track a single delivery | `X-Hook-UUID`, `X-Request-UUID`, attempt | For correlation; **not an exactly-once business key on its own**. |
| Track a Git repo | `repository.uuid` | More durable than name/URL. |
| Track a PR | `repository.uuid + pullrequest.id` | One PR generates **many valid events** over time. |
| Distinguish PR updates | Repo UUID + PR ID + event key + source SHA / `updated_on` | Must allow multiple valid updates; `updated_on` alone may not suffice in all cases. |
| Build on push | Repo UUID + ref type/name + target SHA + job type | Account for force pushes, tags, ref deletions, and idempotent queues. |
| Deploy after merge | Repo UUID + PR ID + merge revision/release version + environment | Must resolve the approved revision, not just event headers. |

**Do not use `repository.uuid + pullrequest.id` as the dedupe key across all PR events**, as that would drop `updated`, `approved`, or `fulfilled` after `created`. Similarly, do not rely solely on `X-Request-UUID` assuming every retry of a business event shares the same ID.

### 9.3. Practical Receiver Workflow

```mermaid
flowchart TD
    A["Receive HTTP POST"] --> B["Body limit + verify HMAC"]
    B --> C{"Signature, repo, event<br/>valid?"}
    C -- "No" --> D["Reject + safe audit"]
    C -- "Yes" --> E["Normalize resource IDs<br/>and business action"]
    E --> F{"Business key processed<br/>or in progress?"}
    F -- "Yes" --> G["Idempotent ACK<br/>do not run a 2nd time"]
    F -- "No" --> H["Write transaction + durable queue"]
    H --> I["Return early 2xx"]
    I --> J["Worker fetches current state<br/>and runs allowed action"]
    J --> K["Record result, internal retry<br/>and alert on failure"]
```

Queues decouple webhook HTTP latency from builds and API calls. When writing the business key and enqueuing the message, use a transaction or equivalent guarantee to prevent "ACK then lost message." Workers must also be idempotent if queue delivery repeats.

### 9.4. Late or Out-of-Order Events

Example arrival sequence:

```text
T1: repo:push main -> SHA A
T2: repo:push main -> SHA B
Receiver sees T2 before T1 due to retry/network/queue.
```

If the older job for SHA A finishes after B and updates the "latest" label, dashboards or deployments can regress to an older revision. To avoid this:

- Store each event's SHA rather than only the branch name.
- Query the current branch via API when the **latest state** is needed.
- For releases, pin to commit/artifact/version and enforce monotonicity per team rules.
- Do not cancel an in-flight deployment solely because an old event arrived late; use a clear state machine.
- Design periodic reconciliation or re-query Bitbucket in case events are dropped.

## 10. Connecting Webhooks with Code Review, Merge Checks, and Pipelines

### 10.1. PR Created: Notify Reviewers

The receiver can read `pullrequest.id` and the destination repository and surface the PR's HTML link to reviewers. However, the reviewers list in the payload **does not guarantee approvals exist**. Consumers must check actual PR state before sending reminders or marking a PR ready to merge.

### 10.2. PR Updated: Re-Review New Code

When the source branch updates, a webhook can mark a dashboard as "needs re-review". Data to retain:

- Repo/PR ID.
- Current source branch and source commit SHA.
- Destination branch.
- Previously reviewed commits/PR revisions if tracked by the system.
- Associated Bitbucket Pipelines runs.

Do not treat `pullrequest:updated` as proof that all comments were resolved or that tests passed again.

### 10.3. PR Merged: Trigger Controlled Actions

On `pullrequest:fulfilled`:

1. Verify HMAC and confirm the destination repo is in the allowlist.
2. Verify PR ID/state and merge result via an authoritative source when needed.
3. Check the **actual commit on the destination**, because Merge commit, Squash, and Fast-forward strategies produce different histories.
4. Check branch restrictions, merge checks, and release approvals per policy; this event does not bypass those controls.
5. For release jobs, use a **pinned commit/artifact SHA**, avoiding checking out `main` by name after it has advanced.
6. Deduplicate events and releases.
7. Track Pipelines/runners, downstream webhooks, and deployment states separately.

### 10.4. Commit Status Events: Reflect Builds, Not Auto-Deploy

A receiver can consume `repo:commit_status_updated` to update a CI dashboard. However, never treat a single build provider's status as **all required checks**. Each status has a key, revision, and source; evaluate against merge policy if used in merge/release decisions.

**Recommendation:** Use webhooks to **detect that a check is needed**, then fetch official state via the API/CI system for high-risk actions. Never trust a single stale JSON payload to grant production privileges.

## 11. Inspecting and Observing Webhooks on Bitbucket Cloud

### 11.1. Identify the Right Webhook Subscription

With appropriate admin permissions on a **sandbox repository**:

1. Open Bitbucket Cloud and choose the right **workspace and repository**.
2. Go to **Repository settings → Webhooks** (often under `Workflow` in the UI).
3. Inspect the webhook name, URL, Active status, and triggers list.
4. Verify the hook has a **Secret** configured, without attempting to display or copy secrets onto public screens.
5. Select **View requests**, and click **Enable history** if prompted and permitted.
6. Generate a safe test event, such as pushing a documentation commit to a sandbox branch.
7. In the request log, open request details: inspect HTTP headers, redacted body, timestamp, status, and attempt count.
8. Cross-check `X-Event-Key` with `repository`/`push` or `pullrequest` in the body.
9. Check receiver logs for the matching correlation ID/UUID, HTTP response, and queue/worker outcome.

Per the troubleshooting guide, **request history may be off by default**; enable history and then trigger a new event to view logs. Absence of older entries does not prove the webhook never worked.

### 11.2. Reading the Request Log Table

| Field to check | Example | Interpretation |
| --- | --- | --- |
| Trigger | `repo:push` | Which event type fired. |
| Hook UUID | `{...}` | Which subscription sent the delivery. |
| Request UUID | `{...}` | Used for correlation with receiver logs. |
| Attempt | `1`, `2`... | Whether retries occurred. |
| HTTP status | `200`, `401`, `500` | How the receiver responded; does not mean the downstream job succeeded. |
| TIMEOUT / NETWORK ERROR | Per request log | Connection or response-time problem. |
| Payload body | `repository`, `push`, `pullrequest` | What content was sent. |
| Response body | Sanitized error message | Aids diagnosis; must not contain secrets. |

### 11.3. Safe Logging Principles

**Log:** UTC timestamp, hook UUID, request UUID, attempt, event key, repository UUID, PR ID if applicable, branch, SHA, processing status, and correlation ID.

**Do not log by default:** full `Authorization` headers, webhook secrets, `X-Hub-Signature`, raw bodies containing confidential code/docs, unnecessary emails/PII, or sensitive comment text.

During troubleshooting, use **redacted payloads**; if raw bodies must be stored temporarily to debug signature mismatches, restrict access, retention, and channels per security policy.

## 12. Step-by-Step Payload Analysis Workflow

Beginners can follow this short workflow for any webhook request:

### Step 1 — Authenticate and Identify the Event Type

Read `X-Hook-UUID` and `X-Hub-Signature` before processing; after verification, read `X-Event-Key`. If the event key is not in the allowlist, do not infer the event from the body.

### Step 2 — Identify Repository and Actor

Locate `repository.uuid`, `repository.full_name`, and `actor.uuid`. Match the repo UUID against the allowlist for that webhook; use display name only for display.

### Step 3 — Select Schema by Event

- `repo:push` → `push.changes[]`.
- `pullrequest:*` → `pullrequest.id` and `source`/`destination`.
- `repo:commit_status_*` → `commit_status`, check related commit/run.
- `pipeline:span_created` → OpenTelemetry schema; do not use the PR parser.

### Step 4 — Check Potentially Absent Fields

Especially for `repo:push`: if `new=null`, the ref may have been deleted; if `old=null`, it may be a new ref. For PRs, `merge_commit` may be absent on unmerged PRs or differ by merge strategy.

### Step 5 — Select Identifiers Appropriate for the Action

- Notify about a PR: repo UUID + PR ID + validated HTML link.
- Build a revision: repo UUID + ref type/name + commit SHA.
- Release: target SHA/artifact digest + environment + deployment permissions.
- Audit log: hook/request UUID + event key + business resource key.

### Step 6 — Deduplicate and Reconcile Latest State

If a side effect can run multiple times, build idempotency; for risky actions, call the API to verify live state at execution time. Never assume payloads arrive in order or without delay.

### Step 7 — Persist Results and Respond Clearly

The receiver returns 2xx **after safe persistence**. The worker logs its own processing states: `received`, `verified`, `queued`, `processed`, `failed`, `replayed`. These are application conventions, not built-in Bitbucket HTTP statuses.

## 13. Case Study: System Mistakenly Triggers Two Releases for One PR

### 13.1. Context

Workspace `acme-lab` has private repository `checkout-api`. PR `#42` from branch `feature/PAY-142-validate-order` into `main` is merged after code review, merge checks, and Pipelines.

The internal release system subscribes to two webhook events:

```text
repo:push
pullrequest:fulfilled
```

When the PR is merged, Bitbucket may emit:

- A `pullrequest:fulfilled` event for PR #42.
- A `repo:push` event as the `main` ref advances after the merge.

The legacy receiver implemented "each of these events → trigger a new deployment". As a result, the system could launch two deployments for the **same revision**.

### 13.2. Payload Analysis

For `pullrequest:fulfilled`:

```text
repository.uuid: {66666666-6666-4666-8666-666666666666}
pullrequest.id: 42
pullrequest.state: MERGED
pullrequest.destination.branch.name: main
```

For `repo:push`:

```text
repository.uuid: {66666666-6666-4666-8666-666666666666}
push.changes[].new.name: main
push.changes[].new.target.hash: cccccccccccccccccccccccccccccccccccccccc
```

Both events have **different event keys and different business entities**, yet relate to **the same update of `main`**. If the release policy requires **one deployment per SHA + environment**, business deduplication must be keyed by revision/artifact and release policy, not "one job per delivery".

### 13.3. Redesigned Architecture

1. Pick **one authoritative orchestration source** for releases, such as a pipeline on `main` combined with valid approvals.
2. Have the PR merged webhook update audit/notifications and request a revision check rather than deploying directly.
3. Have the `main` push webhook enqueue a build job pinned to the exact SHA.
4. Key the release job with idempotency on `repository UUID + SHA + environment + release type`.
5. Have the job query merge policies, build checks, artifact SHA, and deployment permissions before executing.
6. Delivery retries confirm or recognize the already-processed state without launching a new deployment.
7. If the PR used Squash or Rebase, inspect the **actual commit on `main`**, never defaulting blindly to `pullrequest.source.commit.hash`.
8. Record results cleanly in the release record: issue, PR, SHA, pipeline run, artifact, environment.

### 13.4. Counter-Example: Deleted Branch

After merging, Bitbucket may delete the source branch. `repo:push` reports the ref deletion with `new=null`. Legacy code reading `push.changes[0].new.target.hash` without a null check will crash.

A proper parser must **recognize `closed=true`**, avoid attempting to build a nonexistent SHA, and never treat a branch deletion event as a release.

## 14. Hands-On Exercise: Reading and Classifying Webhook Events

**Context:** Sandbox repository `devops-lab/webhook-practice`, branches `main` and `feature/SHOP-27-validation`. Learners may read anonymized payloads or inspect request logs if authorized. **Do not expose public endpoints with secrets or run production deployments.**

### Part A — Analyze Three Sample Requests

For each request, fill out a table with: `event key`, `hook UUID`, `request UUID`, `repository UUID`, actor, primary entity, target SHA, safe action.

**Request 1 — Push to a feature branch**

```json
{
  "repository": {
    "uuid": "{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa}",
    "full_name": "devops-lab/webhook-practice"
  },
  "actor": {"uuid": "{bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb}"},
  "push": {
    "changes": [{
      "old": null,
      "new": {
        "type": "branch",
        "name": "feature/SHOP-27-validation",
        "target": {"hash": "1111111111111111111111111111111111111111"}
      },
      "created": true,
      "closed": false,
      "forced": false,
      "commits": [],
      "truncated": false
    }]
  }
}
```

Corresponding header: `X-Event-Key: repo:push`. Explain why `old=null` is not a parser error and why `commits=[]` does not justify concluding the new branch has no commits.

**Request 2 — New PR**

```json
{
  "repository": {
    "uuid": "{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa}",
    "full_name": "devops-lab/webhook-practice"
  },
  "actor": {"uuid": "{bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb}"},
  "pullrequest": {
    "id": 17,
    "state": "OPEN",
    "source": {
      "branch": {"name": "feature/SHOP-27-validation"},
      "commit": {"hash": "1111111111111111111111111111111111111111"},
      "repository": {
        "uuid": "{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa}"
      }
    },
    "destination": {
      "branch": {"name": "main"},
      "commit": {"hash": "2222222222222222222222222222222222222222"},
      "repository": {
        "uuid": "{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa}"
      }
    }
  }
}
```

Header: `X-Event-Key: pullrequest:created`. Explain why `id=17` is not a global identifier, and why this PR is not guaranteed to have passed review/CI.

**Request 3 — Deleted branch**

```json
{
  "repository": {
    "uuid": "{aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa}"
  },
  "push": {
    "changes": [{
      "old": {
        "type": "branch",
        "name": "feature/SHOP-27-validation",
        "target": {"hash": "1111111111111111111111111111111111111111"}
      },
      "new": null,
      "created": false,
      "closed": true,
      "forced": false,
      "commits": [],
      "truncated": false
    }]
  }
}
```

Header: `X-Event-Key: repo:push`. Explain why accessing `new.target.hash` is invalid and why this must not auto-deploy.

### Part B — Using Request History If Authorized

1. Open the sandbox repository → Repository settings → Webhooks.
2. Select an authorized hook and enable View requests/Enable history if not yet enabled.
3. Make **one harmless test commit** on a sandbox branch and push if authorized.
4. Open the request log and record `X-Event-Key`, hook/request UUID, attempt, and status.
5. In the request body, identify repo UUID, actor UUID, ref type, and old/new SHA.
6. Cross-check `git log` or Bitbucket Branches to confirm the received SHA matches the actual revision.
7. If the webhook uses a secret, let the receiver verify the HMAC; **never print or share the secret** in reports.

If the sandbox has no active webhook, use the **three simulated requests** above and explicitly note that live delivery was not verified.

### Part C — Designing a Safe Parser

Write pseudocode for these rules:

- Validate `Content-Type` and enforce a body size limit.
- Verify the raw-body HMAC against the right hook secret.
- Confirm hook UUID + repository UUID belong to the allowlist.
- Route by `X-Event-Key`.
- Iterate over all `push.changes[]`, checking `old/new=null` and `created/closed/forced/truncated`.
- For PRs, build a composite key `repo UUID + PR ID` and keep source/destination separate.
- Log sanitized metadata, enqueue durably, and handle retries idempotently.

### Part D — Analyzing Retries and Duplicate Events

Suppose the same ref update is sent twice because the receiver returned 500 on the first attempt. Explain:

1. Which header indicates which attempt number the request is on?
2. Why must you not create a new build/deployment just because the request UUID differs?
3. Which repository, ref/PR, and revision should the business key include?
4. When a worker processes late and `main` has moved on, should it build from the branch name or the **event's commit SHA**?
5. If an event was already processed once, what response should be returned and what should be logged?

### Acceptance Criteria

| Criterion | Passing evidence |
| --- | --- |
| HTTP | Distinguishes `X-Event-Key` header from JSON body; understands conditional HMAC. |
| Events | Identifies push, PR created/fulfilled/rejected, approval, and build status. |
| Identifiers | Uses repo UUID, per-repo PR ID, actor UUID, branch name, and SHA in their proper roles. |
| Payloads | Iterates `changes[]`, handles null/truncated fields and condensed payloads. |
| Security | Verifies HMAC, enforces allowlists, never trusts unverified JSON. |
| Retries | Produces no duplicate side effects; implements idempotency and queues. |
| DevOps | Does not equate PR merged with deployed; separates CI/checks and environments. |
| Evidence | Provides real request logs or states simulation clearly; never fabricates statuses. |

## 15. Troubleshooting and Common Misconceptions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Receiver gets no events | Hook not Active, trigger not subscribed, endpoint unreachable | Check URL, Active, triggers, and View requests. |
| `X-Event-Key` does not match expectation | Subscribed to a different event or confused UI label with event key | Inspect actual header and the Event payloads table. |
| Parser crashes on branch deletion | `push.changes[].new=null` | Check `closed` and null before reading `target.hash`. |
| Push has multiple branches but only one is processed | Code only reads `changes[0]` | Iterate over all `changes[]`. |
| Missing commits reported on a large push | `commits` capped at 5, `truncated=true` | Call REST API to fetch more history per permissions. |
| "New commit" count inflated on branch creation | `commits` may include pre-existing commits in ref history | Compare old/new/ref and API rather than blindly using `commits.length`. |
| PR `#42` attributed to wrong repo | Using PR ID alone | Pair repository UUID with PR ID. |
| Source fork mistaken for destination repo | Did not distinguish `source`/`destination.repository` | Read both repositories on the PR. |
| Actor does not match commit author | Actor is the pusher/actor, not necessarily each commit's author | Apply proper identity semantics. |
| HMAC mismatch | Body parsed and re-stringified, wrong secret, wrong header | Use raw body, exact secret, and currently supported `sha256`. |
| Missing `X-Hub-Signature` | Hook lacks a secret or is misconfigured | Enable a secret per policy and re-test; do not trust unsigned requests. |
| HTTP `401`/`403` | Invalid signature or hook/repo not in allowlist | Check authorized configuration; do not weaken security just to get 200. |
| Timeout in request history | Slow CI/HTTP processing exceeding limit | ACK after durable queue write; run heavy work in workers. |
| Repeated HTTP `500`s | Server error, Bitbucket retrying | Fix error and ensure idempotency. |
| Large event missing | Payload may exceed 256 KB or network failed | Check request history, size, and reconcile via API if needed. |
| Receiver returns 200 but job never runs | Only parses/logs without enqueuing, or queue failed | Distinguish HTTP ACK from worker execution state. |
| Pipeline triggered twice after merge | Both `repo:push` and `pullrequest:fulfilled` map to the same deploy | Use a release orchestrator and business deduplication. |
| `pullrequest:fulfilled` interpreted as production deploy | Confused merge with deployment | Check Pipelines, artifacts, environments, and runtime. |
| Comment event causes XSS | Unescaped rendering of payload text/HTML | Escape/sanitize untrusted data. |
| Old request logs missing | History was not enabled at that time | Click Enable history and trigger a new event to verify. |

### 15.1. Practical Investigation Sequence

1. **Is there a hook on the right repository and trigger?**
2. **Are webhook Active status, secret, URL, and TLS correct?**
3. **Is there a request in View requests?** If not, check network/size and whether history was enabled.
4. **What are the event key, hook UUID, request UUID, and attempt headers?**
5. **What do the HTTP status, timeout, or sanitized response body indicate?**
6. **Did the receiver verify the raw HMAC and repo allowlist?**
7. **Was the right schema selected for the event? Are there nulls or truncated arrays?**
8. **Did the business key deduplicate it, or did the queue/worker fail?**
9. **Did CI/CD run on the right commit SHA with valid permissions?**
10. **Is sufficient evidence recorded without exposing tokens, PII, or sensitive data?**

## 16. Self-Check Questions

**1. What are the two main parts of a webhook delivery?**  
HTTP headers (event type, hook/request identity, attempt, signature) and JSON body (resource/actor/change details).

**2. What is the event key for a repository push?**  
`repo:push` in the `X-Event-Key` header.

**3. Why should you not classify an event solely by seeing a `pullrequest` field?**  
Because multiple PR events share that object; `X-Event-Key` determines whether it is created, updated, approved, fulfilled, or rejected.

**4. Which event keys does Bitbucket use for PR merged and declined?**  
`pullrequest:fulfilled` for Merged and `pullrequest:rejected` for Declined.

**5. How does `X-Hook-UUID` differ from `repository.uuid`?**  
Hook UUID identifies the sending subscription; repository UUID identifies the source repository that is the subject of the event.

**6. Why should you not use `pullrequest.id` alone as a global key?**  
Different repositories can share the same PR number; repository ID must be combined with PR ID.

**7. Is `actor` always the commit author?**  
No. Actor is the user/account performing the action; the Git commit author may differ.

**8. When `push.changes[0].new=null`, how should you interpret it?**  
The ref may have been deleted; check `closed` and `old`, and do not read `new.target.hash`.

**9. When `truncated=true`, can you count pushed commits using `commits[].length`?**  
No. The array is capped; furthermore, branch creation can populate the array with pre-existing commits from ref history.

**10. Why must HMAC be computed over the raw body?**  
Because changing whitespace, key order, or encoding after parsing alters the bytes, causing the hash to no longer match the signature sent by Bitbucket.

**11. Is `X-Hub-Signature` always present?**  
No. Bitbucket generates this header only when the webhook has a secret configured.

**12. Why does a receiver returning 2xx not prove a build succeeded?**  
2xx only confirms HTTP/queue acceptance per design; build/deploy are separate tasks requiring their own status and evidence.

**13. How do you prevent deploying twice when a PR merge emits multiple events?**  
Separate event notifications from the release orchestrator, apply business idempotency on repo/revision/artifact/environment, and verify actual state.

**14. If a webhook arrives late, should you use the branch name or commit SHA to build a specific revision?**  
Use the verified commit SHA rather than checking out the branch's current HEAD if you need to build the exact event revision.

**15. Does `repo:commit_status_updated` mean a production deployment succeeded?**  
No. It is a commit/build status and does not replace deployment metadata and runtime verification.

**16. If a payload contains new fields after an Atlassian API update, what should the parser do?**  
Safely accept benign additional fields, strictly validate required fields for the event, and follow docs/changelogs without crashing on unnecessary strictness.

## References

1. [Event payloads — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/) — Headers, `repo:push`, PR events, build status, common entities, OTel pipeline traces.
2. [Manage webhooks — Atlassian Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/) — Webhook setup, triggers, Secret and `X-Hub-Signature`, raw-body HMAC verification.
3. [Troubleshoot webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/) — Request history, retries, timeouts, and payload size limits.
4. [Bitbucket Cloud REST API — Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/) — Querying event catalogs via `/hook_events` and subscription structures.
5. [Bitbucket Cloud REST API — Repository webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/) — APIs to create/update/list webhooks and access scopes.
6. [New Request Changes webhooks — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/announcement-new-request-changes-webhooks/) — The `pullrequest:changes_request_created` and `pullrequest:changes_request_removed` events.
7. [Bitbucket Forge events reference — Atlassian Developer](https://developer.atlassian.com/platform/forge/events-reference/bitbucket/) — **Separate event system** for Forge; use to distinguish from standard HTTP repository webhooks.

## Summary

To read Bitbucket webhooks accurately, distinguish **HTTP event/delivery metadata** from **business entity identifiers**. `X-Event-Key` determines how to parse; `X-Hook-UUID` and `X-Request-UUID` identify the webhook and delivery; `repository.uuid`, `pullrequest.id`, branch name, and **commit SHA** identify what the system actually needs to process. For `repo:push`, always iterate over `push.changes[]`, handle `old/new=null`, `created/closed/forced`, and capped `commits[]`. For PR events, distinguish source/destination, approvals, merged, and declined; **merged does not equal deployed**. Every receiver must **verify HMAC over the raw body**, restrict allowed repositories/event types, persist to a safe queue, handle retries/idempotency, and verify live state via API/Pipelines before critical actions. These principles keep Bitbucket integrations with CI/CD, notifications, and DevOps workflows reliable, secure, and traceable.
