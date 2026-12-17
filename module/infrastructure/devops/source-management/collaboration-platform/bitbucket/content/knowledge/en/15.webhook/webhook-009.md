# Preventing Loops When Receivers Write Data Back to Bitbucket Cloud

> **Chapter:** Webhook  
> **Module:** `COLLABORATION_BITBUCKET` — learn collaborative development on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security.  
> **Scope:** Designing **Bitbucket Cloud → webhook receiver → Bitbucket Cloud REST API/Git push** integrations without creating infinite event loops. Workspace names, repositories, bot accounts, endpoints, and events are illustrative examples.

A service subscribes to `pullrequest:comment_created` to analyze pull request (PR) comments. After reading a comment, it automatically posts a reply comment back to the PR. Bitbucket emits another `pullrequest:comment_created` for that new comment, the receiver replies again, and the cycle repeats. A CI system can hit a similar problem: receiving `repo:commit_status_updated`, re-evaluating a commit, and **writing a new build status** to Bitbucket; that write triggers the next status event.

This loop is not a webhook bug. It is a **feedback loop** in event-driven architecture: **the consumer's output becomes an input triggering itself or a linked chain of consumers**. Without a stopping condition, an integration can generate thousands of comments, hammer the REST API, inflate CI costs, hit rate limits, or flood review history.

This lesson moves from mapping causal paths to selecting minimal triggers, filtering self-generated events, enforcing idempotency, comparing state before writing, durable inbox/outbox design, monitoring, testing, and incident response when a loop is already underway.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **delivery retry**, **duplicate delivery**, **duplicate business action**, and **feedback loop**.
2. Draw causal graphs connecting `repo:push`, `pullrequest:*`, `repo:commit_status_*`, and Bitbucket REST API/Git write calls.
3. Identify which actions **can generate new events** when a receiver posts comments, edits PRs, updates commit statuses, or pushes commits.
4. Configure webhooks to subscribe only to needed events, using allowlists by repository, branch, actor, and resource.
5. Verify webhook HMAC before trusting payload fields, and understand the limits of `actor` and self-applied markers.
6. Apply delivery-level **idempotency keys** and state/resource-based **business operation keys** to stop two different kinds of repetition.
7. Implement **read-before-write / desired-state reconciliation**, skipping writes when target state already matches.
8. Design receivers with queues, transactions, and retries that avoid duplicate side effects even on webhook redeliveries.
9. Know when to **update the same commit status/comment** instead of creating a new object on every event.
10. Build test suites covering both self-triggering loops and multi-service loops.

**Prerequisites:** Read access to a Bitbucket Cloud repository and a sandbox environment for creating test webhooks, PRs/branches, or commit statuses. Writing PRs/comments/statuses and configuring webhooks require appropriate permissions, credentials, and scopes. Never attempt to trigger loops in a production workspace.

## 2. Causal Graph: From Webhook to New Event

### 2.1. Direct Loop

```text
Bitbucket Cloud                         Receiver / Bot
      │                                        │
      │ pullrequest:comment_created           │
      ├───────────────────────────────────────►│
      │                                        │
      │                   Handles every comment│
      │                                        │
      │◄───────────────────────────────────────┤
      │ REST API: POST new PR comment          │
      │                                        │
      │ pullrequest:comment_created            │
      ├───────────────────────────────────────►│
      │                                        │
      │ ... repeats infinitely ...             │
```

Key insight: the second request **is not a retry of the old request**. Posting the bot's comment created **a brand-new Bitbucket event**, likely carrying a different comment ID and request UUID. Deduplicating solely on `X-Request-UUID` will not stop this loop.

### 2.2. Indirect Loop Across Multiple Systems

```text
Bitbucket repo:push
        │
        ▼
Jenkins runs tests
        │
        ▼
Writes commit status SUCCESSFUL to Bitbucket
        │
        ▼
Bitbucket repo:commit_status_created/updated
        │
        ▼
Notification service triggers "re-check" pipeline
        │
        ▼
Jenkins updates commit status again
        │
        └───────────────────► Loop
```

A process does not need to call itself directly to form a loop. Multiple integrations can form a **cycle A → B → C → A**. Checking only "does my bot ignore its own events?" is sometimes insufficient; you must inspect the **entire chain of side effects**.

### 2.3. Conditions Required for a Loop

A cycle risks running forever when all of these hold:

1. An incoming event causes a consumer to **write data** back into Bitbucket.
2. That write emits **an event type the system is listening to**.
3. The new event qualifies to trigger **another write of similar intent**.
4. There is no stopping criterion: no event filtering, no self-effect detection, no target state check, and no iteration bound.

If a consumer subscribes only to `repo:push` and **writes a commit status**, writing a status **does not emit a new `repo:push`**. No direct loop forms between those two operations alone. However, if the webhook also subscribes to `repo:commit_status_created`/`updated`, or another service turns status events into pushes/builds, a loop can emerge.

## 3. Bitbucket Write Operations Prone to Feedback

Each write operation has different effects and associated events. Never guess that **every** REST API `PUT` emits the same event.

| Receiver writes or executes | Potentially related event | Risk when listening | Prevention tip |
| --- | --- | --- | --- |
| **POST PR comment** | `pullrequest:comment_created` | Bot replies to its own comment | Do not subscribe to comments if unneeded; filter bot/marker; post once per version |
| **Update PR comment** | `pullrequest:comment_updated` | Bot edits comment and re-processes its own edit | Compare content; ignore bot-managed comments |
| **Update PR metadata** (e.g., title/description) | `pullrequest:updated` for corresponding update types | Receiver keeps appending/editing same metadata | Reconcile desired state; do not PUT if unchanged |
| **Create new commit/build status** | `repo:commit_status_created` | Status consumer creates another status | Filter by status key/producer; don't listen to status if unused |
| **Edit commit/build status** | `repo:commit_status_updated` | Consumer reads status and writes unchanged or oscillating state | Compare state/key; update selectively; ignore self-emitted results |
| **Git push commit to branch** | `repo:push` | Auto-format bot edits files, pushes, and re-triggers itself | Ignore bot-managed commits; do not push if tree is unchanged |
| **PR automation opens another PR** | `pullrequest:created` | Each PR spawns another PR | Track correlation, check if PR already exists |
| **Automation changes reviewers/PR state** | Corresponding PR/review events if emitted by Bitbucket | Cross-system notification cascade | Process only real state transitions; never subscribe to all events |

This table shows **flow-level risks**; whether a specific operation emits an event depends on change type and API contract. Confirm via **Event payloads** and live webhook **Request history**, never by guessing from REST method names.

### 3.1. Frequently Involved Event Keys

- `repo:push`: repository receives a push/ref update.
- `repo:commit_status_created`, `repo:commit_status_updated`: build/commit status is created or updated.
- `pullrequest:created`, `pullrequest:updated`: PR is created/updated per corresponding events.
- `pullrequest:comment_created`, `pullrequest:comment_updated`: PR comment is created/edited.
- `pullrequest:approved`, `pullrequest:unapproved`: approval state changed.
- `pullrequest:changes_request_created` and `pullrequest:changes_request_removed`: change request states.
- `pullrequest:fulfilled`: PR was merged; do not automatically assume a separate push is a duplicate webhook.

Bitbucket Cloud shows "Merged" in the UI, while the post-merge event key is `pullrequest:fulfilled`. Always use the **documented event keys** when configuring automation.

### 3.2. Why Are Build Statuses Especially Loop-Prone?

CI updates commit statuses across phases:

```text
key=platform/payment-tests
INPROGRESS → SUCCESSFUL
```

If a receiver subscribes to `repo:commit_status_updated` and **PUTs `SUCCESSFUL` every time it receives the event**, Bitbucket may emit subsequent update events. Even if the status value did not change, never rely on guessing that the server will suppress no-op updates; **prevent redundant writes on the integration side**.

With multiple CI producers, each system should own its own **status key**. Never generate a random `key` per delivery, as that creates multiple distinct status records on the same commit instead of updating one logical status.

## 4. Distinguishing Four Repetition Types and Their Consequences

### 4.1. Delivery Retry

Bitbucket resends **a single request/event** when the receiver errors under delivery rules. Attempts can share a request identifier while incrementing `X-Attempt-Number`. If the first attempt already created a comment before returning 5xx, a retry can create an extra comment unless processing is idempotent.

**Mitigation:** delivery inbox with a unique key and processing state tracking.

### 4.2. Duplicate Business Event

The same business change may be observed via two distinct webhooks (e.g., repository-level and workspace-level), manual redelivery, or a parallel integration path. `X-Request-UUID` can **differ** even though the requested business effect is identical.

**Mitigation:** key on **repository + PR/commit + policy + version/desired state**, not solely on request UUID.

### 4.3. Feedback Loop

A write action creates a **new event**, which triggers another write. Examples: comment → comment, or build status updated → build status updated.

**Mitigation:** sever the causal edge via trigger filtering, excluding self-generated effects, and no-op checks before writing.

### 4.4. Workflow Oscillation

Two systems enforce **conflicting** desired states:

```text
Service A: label "ready" must be present when CI is green
Service B: label "ready" must be removed when no reviewer has approved
```

A adds the label, B removes it, A adds it back, endlessly. Even if each service has perfect idempotency for its own view of state, **the combined system still oscillates**.

**Mitigation:** establish a **single source of truth**, clear field ownership, and shared state-transition rules; never let two automations govern the same field with opposing conditions.

### 4.5. Quick Diagnostic Table

| Observation | Reasonable hypothesis | Verification |
| --- | --- | --- |
| Same request UUID, rising `X-Attempt-Number` | Delivery retry | Request history and per-attempt response codes |
| Different request UUIDs, rising comment IDs from bot | Comment feedback loop | PR comment creation logs + actor |
| Repeated status created/updated events with same status key | Loop or continuous CI updates | Status key/state/producer and API write logs |
| Two bots alternating edits to the same PR field | Oscillation | Audit actor and before/after states |
| Two webhooks with different UUIDs reporting one PR merge | Overlapping scopes or multiple subscribers | `X-Hook-UUID` and webhook configs |
| Multiple `repo:push` events with bot-created SHAs | Bot pushing repeatedly | Git commits, actor, changed tree, and CI tasks |

Do not blame Bitbucket bugs for every repeated event; reconstruct the **causal graph** first.

## 5. First Line of Defense: Subscribe Only to Needed Events

**The cheapest way to prevent a loop is not receiving events that trigger useless reactions.**

For a repository webhook:

1. Open **Repository settings → Workflow → Webhooks**.
2. Open the integration's webhook or click **Add webhook** for a sandbox.
3. Under **Triggers**, do not check all events out of habit.
4. Select only the event keys that serve the actual goal.
5. Enable **Secret** and verify signatures in the receiver.
6. Save and test both normal events and events generated by the bot's own writes.
7. Also audit workspace-level webhooks, since a service can receive duplicates across scopes.

### 5.1. Minimal Trigger Matrix

| Goal | Subscribe to | Do not need for this goal | Write-back action |
| --- | --- | --- | --- |
| Run CI after push | `repo:push` | `repo:commit_status_created/updated` | POST/PUT build status |
| Remind reviewers on new PR | `pullrequest:created` | Comment events if not analyzing comments | POST notice comment, only if truly needed |
| Sync review comments to ticketing system | `pullrequest:comment_created` | Comment updated if not editing tickets | Ticket API; optionally reply to PR once |
| Notify after merge | `pullrequest:fulfilled` | `pullrequest:updated` if not tracking metadata | Record release or comment |
| Track another tool's build statuses | `repo:commit_status_created/updated` | `repo:push` if not running CI | Usually **read-only**; do not write new status |
| Standardize PR descriptions | `pullrequest:created/updated` per behavior | PR comments if unused | PUT PR description only when value changes |

Subscribing to fewer events does not replace receiver filtering. `repo:push` still covers multiple branches/tags, and PR events come from various users/bots.

### 5.2. Repository Scope vs. Event Type

A repository-configured webhook receives events from that repository. Workspace webhooks have broader scope. If a service serves only `payment-api`, prefer a repository webhook instead of listening to the whole workspace and filtering later.

Where a workspace webhook is required, the receiver must enforce a **repository allowlist**. When the same event arrives from both tiers, inspect `X-Hook-UUID` to identify the source and deduplicate by **business key**.

### 5.3. Never Use "Receive All" Just for Easy Debugging

Enabling all triggers may temporarily expose more events, but creates production risks:

- Service receives events lacking proper parsers.
- Every bot status write re-triggers a job.
- PR comment traffic grows exponentially.
- Unnecessary logs/personal data get forwarded to external systems.
- Real requirements become buried under noisy events.

To debug, use a **sandbox** with allowlists/disabled side effects, log event keys, and trigger intentionally.

## 6. Second Line of Defense: Authenticate, Then Filter by Origin and Event Nature

A webhook typically carries these headers:

| Header | Purpose | Must not infer |
| --- | --- | --- |
| `X-Event-Key` | Event type, e.g., `pullrequest:comment_created` | Proof the request came from Bitbucket |
| `X-Hook-UUID` | Identifier of the sending webhook | Auth token |
| `X-Request-UUID` | Request/delivery identifier for tracing | Globally unique business operation |
| `X-Attempt-Number` | Delivery attempt count | That every new attempt warrants a new task |
| `X-Hub-Signature` | HMAC signature if webhook has a secret | Permission to skip repository/branch checks |

### 6.1. Verify HMAC Before Trusting the Payload

When a webhook has a Secret, Bitbucket Cloud signs the request body with HMAC and sends it in `X-Hub-Signature`, currently using SHA-256 (`sha256=...`). The receiver must:

1. Preserve the **raw request bytes** from HTTP.
2. Compute HMAC using the secret obtained from secure management.
3. Compare digests using a near-constant-time comparison.
4. Only after verification passes should you parse and use data to decide actions.
5. Apply rate limiting and body size caps to mitigate load spikes.

**Never check actor or text markers in place of HMAC.** `actor.display_name` and `X-Event-Key` can easily be spoofed by external requests if origin is not verified.

### 6.2. Actor Helps Identify Bots, Yet Is Not the Sole Mechanism

Many Bitbucket Cloud event payloads include an `actor` object representing the user or app that performed the action. For bots using an app user or service account, you can use a stable account identifier to recognize activity created by the bot.

Guidelines:

- Prefer a stable **account UUID/`account_id`** rather than matching display names.
- Apps can sometimes act "on behalf of" a user; `actor` does not always map to a single bot identity.
- Multiple bots and credentials may write to the same repository.
- After HMAC verification, combine actor checks with **event key, owned status key, comment marker, and target state**.
- Do not blindly drop all bot events if a bot also performs actions that need monitoring, such as opening important dependency-update pull requests.

**Actor filtering is an optimization layer**, not sufficient proof that a side effect has already been handled correctly.

### 6.3. Resource Allowlisting

Example workflow handling only PRs for `payment-api` targeting `main`:

```text
Event:             pullrequest:created or pullrequest:updated
Repository:        commerce-team/payment-api
Destination:       main
Bot-owned field:   PR description section "Automation summary"
```

Even for valid events, process only when repository, destination, PR state, and business rules match. Fields read from payloads must undergo type/null checks rather than assuming identical schemas across all events.

## 7. Third Line of Defense: Two-Tier Idempotency

Idempotency means **a logical task requested multiple times executes its desired side effect only once**, or repeated runs converge on the exact same valid state without spawning new side effects.

### 7.1. Tier A — Delivery Idempotency

When Bitbucket retries the same delivery, the receiver must not post extra comments/statuses/PRs or re-run unnecessary actions.

Example ingestion key:

```text
delivery_key =
  webhook_uuid + ":" + request_uuid + ":" + event_key
```

Store `delivery_key` in a **durable inbox** with a unique constraint. If the key already exists and work finished, ACK/skip. If still in flight, do not start a second task; coordinate via appropriate leases/queues.

**Note:** headers are operational metadata—trust them only after HMAC, and never as security credentials. Do not blindly assume request UUID stability across every replay vector—you still need Tier B.

### 7.2. Tier B — Business Idempotency

When a bot generates a new event, `request_uuid` is new. Thus you need a key describing the **meaning of the action**.

Examples:

| Task | Reasonable business key |
| --- | --- |
| Run test evaluation for commit | `repo_uuid + commit_sha + test_suite + config_version` |
| Write status onto commit | `repo_uuid + commit_sha + status_key + desired_state_version` |
| Post summary comment on PR | `repo_uuid + pr_id + summary_kind + source_sha + policy_version` |
| Update PR description block | `repo_uuid + pr_id + owned_block_id + desired_content_hash` |
| Create ticket on PR merge | `repo_uuid + pr_id + merged_commit_sha + ticket_type` |
| Deploy a build | `environment + artifact_digest + release_id` |

Even if the same business event arrives via two distinct webhooks, this key ensures a single outcome. Clearly define which **version** change permits re-running the workflow; for instance, a new source SHA should trigger fresh tests.

### 7.3. Why Doesn't a TTL Fix Loops?

A `seen(request_uuid)` cache with a 5-minute TTL only blocks retries of old requests. If a bot posts a new comment every 100 ms, each comment carries a new event UUID, so the system **still loops**. Tier B and desired-state checks are what actually break the cycle.

Choose TTLs based on replay protection, retention, and workflow needs; for operations requiring exactly-once business effects, use **durable unique constraints** rather than expiring Redis keys alone.

### 7.4. Do Not Equate Exactly-Once Delivery with Exactly-Once Effect

Webhooks do not promise "every event is delivered exactly once." Across distributed networks, you generally cannot guarantee single-delivery transport. What you can engineer is:

- Multiple deliveries produce **one business change**.
- Recovery works after mid-flight crashes.
- No tasks are lost after ACKing.
- Audit records show why an action ran or was skipped.

Achieving this requires combining unique keys, durable queues, processing states, and target-state checks before re-executing.

## 8. Fourth Line of Defense: Check State Before Writing Back to Bitbucket

**Read-before-write** avoids emitting new events when data already matches the desired state.

### 8.1. Writing Commit Status Based on Actual State

Suppose an app wants to set build status `platform/payment-tests` on commit `abc123`.

```text
Desired:
  key         = platform/payment-tests
  commit_sha  = abc123
  state       = SUCCESSFUL
  description = 152 tests passed
```

Before `POST`/`PUT`:

1. Read the current status for the **exact commit and key**.
2. Compare the fields owned by the app (`state`, `description`, `url`, `refname` if used).
3. If it already matches the desired state, **do not call the write API**.
4. If absent or different, write the exact outcome per API permissions.
5. Once written successfully, persist the business operation key and new state.
6. If `repo:commit_status_updated` arrives for that exact status, do not re-execute the same write.

Atlassian provides commit status read/write endpoints:

```text
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}

POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build

PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}
```

**Use a stable `key`** for one logical check. `POST` can overwrite a status when the key already exists per the API contract; updating statuses created by a different account has permission limits. Each system should own its own key and use the same authorized identity for updates.

### 8.2. Avoid Writing Statuses If the Event Is Read-Only

If a receiver **only needs to sync CI statuses** to an internal dashboard, handle `repo:commit_status_created/updated` by saving to the dashboard—**never write a new status back to Bitbucket**. That is the most direct way to cut the loop.

If a workflow **aggregates** multiple CI results into one summary status, recompute only when an input component changes, use a dedicated aggregate status key, ignore events emitted by the aggregate key itself, and PUT only when the aggregate state differs from the current value.

### 8.3. Do Not Update PR Descriptions by Repeated Appending

Common mistake:

```text
Receive pullrequest:updated
  → fetch current description
  → append line "Last checked by bot at <now>"
  → PUT description
  → receive new pullrequest:updated
  → append another line with a new timestamp ...
```

The right approach manages a **bot-owned content region** with deterministic desired content:

```markdown
<!-- automation:quality-summary:start -->
Quality checks for SHA abc123: PASSED.
<!-- automation:quality-summary:end -->
```

The receiver locates the marker block, computes the new content **independently of event receipt timestamp**, compares against the existing block, and PUTs only if it actually changed—preserving everything authored by the PR creator.

**Markers are an application convention, not a security mechanism.** Users can edit markers; include recovery/permission checks and never rely on markers to trust an unauthenticated request.

### 8.4. Idempotent Comments Instead of "New Comment Every Time"

When posting scan results to a PR:

- Use **one summary comment per report type or per revision**.
- Save the created `comment_id` in the database keyed by `repo + PR + policy`.
- When results change, read the current comment and **update** it if API/permissions permit, or follow an explicit policy of one comment per source SHA when justified.
- Before re-POSTing after a network error, search/reconcile existing comments by marker/ID/owner because the API call may have succeeded even if the client lost the response.
- Never reply to a comment containing the app's own marker.
- Never auto-reply to every user reply with identical boilerplate text.

For reviews requiring a preserved decision history, never silently overwrite someone else's comments or delete discussions to hide failures; bot-managed content must have clear ownership.

## 9. Safe Receiver Architecture: Inbox, Queue, Worker, and Outbox

A real service should never **accept HTTP → write API immediately → return 200** with no recovery mechanism.

```text
Bitbucket webhook
       │
       ▼
HTTPS ingress
 - check method/path/body size
 - raw-body HMAC
 - event/repo allowlist
       │
       ▼
Durable inbox (unique delivery key)
       │
       ▼
Job queue / transaction
       │
       ▼
Worker
 - acquire business key/lease
 - read current state
 - compute desired state
 - unchanged → DONE
 - needs change → outbox intent
       │
       ▼
Bitbucket API adapter
 - rate limits + retries
 - GET/compare + POST/PUT
 - record audit result
       │
       ▼
Receive echo event from Bitbucket
 - actor/status key/marker + business state
 - no-op and ACK, zero side effects
```

### 9.1. Recording Events and Returning ACK

The receiver should stay fast:

1. Validate request, signature, and payload schema.
2. Decide whether the event is relevant.
3. Write a **delivery record** into a durable inbox using an appropriate transaction/unique insert.
4. Enqueue a durable job or use a transactional outbox guaranteeing dispatch.
5. Return HTTP `202` once safely persisted; return `204` for valid out-of-scope events.
6. If unable to persist a **required** event, return an appropriate error relying on retries/reconciliation rather than ACKing success and dropping data.

Never wait for Git clones, Jenkins builds, or chains of REST API calls inside the HTTP request handler when they can run in a worker. Bitbucket Cloud enforces webhook response timeouts; slow handlers cause timeouts/retries.

### 9.2. Processing States to Persist

A logical schema:

```text
webhook_inbox:
  delivery_key (UNIQUE)
  event_key
  repo_uuid
  payload_hash
  received_at
  status: RECEIVED | ENQUEUED | COMPLETED | IGNORED | FAILED

business_operations:
  operation_key (UNIQUE)
  desired_state_hash
  status: PENDING | RUNNING | COMPLETED | RETRYABLE | FAILED
  last_attempt_at
  result_resource_id

outbox:
  operation_key (UNIQUE)
  target_resource
  desired_payload
  status
```

Table names are illustrative, not a Bitbucket-mandated schema. Enforce unique keys in the database so two concurrent workers cannot both create the same comment/status.

### 9.3. Crashing Between API Write and Saving Result

A hazardous scenario:

```text
Worker POSTs PR comment  → Bitbucket creates comment successfully
Worker crashes           → failed to save comment_id before crash
Job retries              → POSTs comment a second time
```

You cannot rely solely on "mark COMPLETED after POST" to prevent duplicates across crashes. Before retrying, the worker must **reconcile the target**: search for a bot-owned comment carrying the marker/operation key and inspect its content. If already present, store its `comment_id` and complete rather than POSTing anew.

Some APIs lack server-side idempotency-key parameters. In those cases, combine **read/compare/unique markers**, execute side effects carefully, and use locks/concurrency control against races.

### 9.4. Retrying by Error Class

| Error | Suggested behavior |
| --- | --- |
| Invalid HMAC, forged payload | Reject; no business retry |
| Event outside allowlist | ACK 204; no write-back |
| Business operation already COMPLETED | ACK/skip; no side effect |
| Bitbucket API 429 | Backoff per headers/limits; avoid burst requests |
| Bitbucket API 5xx or network timeout | Retry with backoff; **reconcile before rewriting** |
| Bitbucket API 401/403 | Investigate permissions/credentials; do not loop retries |
| Bitbucket API 409/412 if conditional updates supported | Read latest state and resolve concurrency |
| Queue/database unavailable | Never ACK a required event before durable persistence |
| Business validation failure | Record failure, report usefully; do not repeatedly post the same error notice |

Backoff reduces load, **not logical loops**. A cycle with no termination condition will keep looping after every wait interval.

## 10. Sample Algorithms: Verifying HMAC, Ingesting Events, and Deciding Execution

The sample below covers the **ingress and routing** tier for an integration that only runs CI after `repo:push`. It **does not write statuses itself**; writing statuses happens in a separate worker using a fixed status key.

### 10.1. Raw-Byte HMAC (Node.js)

```javascript
import { createHmac, timingSafeEqual } from "node:crypto";

function verifyBitbucketSignature(rawBody, signature, secret) {
  if (!Buffer.isBuffer(rawBody) || typeof signature !== "string" || !secret) {
    return false;
  }

  // Bitbucket Cloud documentation currently describes sha256=hex.
  const match = /^sha256=([a-f0-9]{64})$/i.exec(signature.trim());
  if (!match) return false;

  const provided = Buffer.from(match[1], "hex");
  const expected = createHmac("sha256", secret).update(rawBody).digest();

  return provided.length === expected.length &&
    timingSafeEqual(provided, expected);
}
```

Keep the raw buffer from the HTTP framework. Never recompute HMAC with `JSON.stringify` on a parsed object. Keep secrets in a secret manager, never hardcoded. If Bitbucket updates algorithms per official contracts, update your allowlisted parser with tests.

### 10.2. Pure Event Filter

Example accepting only pushes to `main` on the target repository:

```javascript
const CONFIG = {
  repository: "commerce-team/payment-api",
  branches: new Set(["main"]),
  acceptedEvent: "repo:push"
};

function routeEvent(eventKey, body) {
  if (eventKey !== CONFIG.acceptedEvent) return { action: "IGNORE" };
  if (body.repository?.full_name !== CONFIG.repository) {
    return { action: "IGNORE" };
  }

  const changes = Array.isArray(body.push?.changes)
    ? body.push.changes
    : [];

  const refs = changes
    .filter(change =>
      change.new?.type === "branch" &&
      CONFIG.branches.has(change.new?.name)
    )
    .map(change => ({
      branch: change.new.name,
      commitSha: change.new.target?.hash
    }))
    .filter(item => typeof item.commitSha === "string");

  return refs.length > 0
    ? { action: "ENQUEUE_BUILD", refs }
    : { action: "IGNORE" };
}
```

This is a **pure decision function**; run it **after** verifying HMAC. Validate SHAs/refs before passing them to Git/Jenkins, and never interpolate webhook-supplied branch names into unescaped shell commands.

Because it subscribes only to `repo:push`, when the worker writes `repo:commit_status_created/updated`, this webhook **never receives those two event types**—cutting the causal edge right in configuration.

### 10.3. Durable Ingress Pseudocode

```text
function handleBitbucketWebhook(rawBody, headers):
    if not verifyHmac(rawBody, headers.signature, configuredSecret):
        return HTTP 401

    event = parseJson(rawBody)
    if not schemaValid(event):
        return HTTP 400

    decision = routeEvent(headers.eventKey, event)
    if decision.action == IGNORE:
        return HTTP 204

    deliveryKey = safeDeliveryKey(headers)
    transaction:
        inserted = inbox.insertIfAbsent(deliveryKey, event)
        if inserted:
            outbox.enqueueDelivery(deliveryKey, decision)

    return HTTP 202
```

**Never treat pseudocode as copy-paste runnable code.** `insertIfAbsent` and `outbox.enqueueDelivery` must run inside the same transaction or equivalent durable mechanism. On database/queue errors, never return 202 for an event requiring processing without safe persistence.

### 10.4. Echo-Free Worker Pseudocode

```text
function processBuildResult(repo, sha, result):
    statusKey = "platform/payment-tests"
    operationKey = hash(repo, sha, statusKey, result.version)

    if businessOperationCompleted(operationKey):
        return SKIP

    with operationLease(operationKey):
        current = bitbucket.getCommitStatus(repo, sha, statusKey)
        desired = {
            key: statusKey,
            state: result.state,
            description: result.summary,
            url: result.buildUrl
        }

        if normalizedCurrent(current) == normalizedDesired(desired):
            markCompleted(operationKey)
            return NO_OP

        bitbucket.writeCommitStatus(repo, sha, statusKey, desired)
        markCompleted(operationKey)
```

Never compare server-updated fields such as `updated_on` when deciding whether to PUT, as they change on every write and cause loops. Compare only the **fields owned by the integration**.

## 11. Scenario A — CI Writes Status and Listens to Status Events

### 11.1. Faulty Design

```text
Webhook subscribed to:
  repo:push
  repo:commit_status_created
  repo:commit_status_updated

Receiver:
  Any incoming event → run tests → PUT status SUCCESSFUL

Consequence:
  Push → tests → status created
       → webhook → tests → status updated
       → webhook → tests → status updated → ...
```

If tests take several minutes, each loop iteration spawns extra Jenkins jobs, slowing down all PRs.

### 11.2. Three-Tier Fix

**Tier 1 — Change webhook config:** For a job running tests after a push, subscribe solely to `repo:push`. This is the preferred fix.

**Tier 2 — Receiver:** If the service still needs status events for a dashboard, split handlers by event key; status events update the dashboard only and **never re-trigger builds**.

**Tier 3 — Worker:** Write to a **stable status key** and check current state before PUTting. Only write when an actual new result differs or a new build starts for a new commit.

### 11.3. Status Key and `refname`

The Bitbucket Cloud commit status API uses `key` to distinguish multiple build systems reporting on the same commit. When creating a status for a PR's source branch, Atlassian docs note providing `refname` matching the source branch to link properly with the PR.

Illustrative payload:

```json
{
  "key": "platform/payment-tests",
  "state": "SUCCESSFUL",
  "name": "Payment unit tests",
  "description": "152 tests passed",
  "url": "https://ci.example.test/builds/payment-271",
  "refname": "feature/payment-timeout"
}
```

Post statuses against an **explicit commit SHA** and **appropriate branch**, never relying on a remote `HEAD` that may have moved. Avoid generating a different `key` for the same suite on each retry.

### 11.4. Status Ownership

Atlassian restricts updating statuses created by a different identity, subject to specific permission rules. Use an **approved service account/token** per status key. During credential rotation or app ownership transfers, review updates to existing statuses to avoid 401/403 errors and pointless retry loops.

## 12. Scenario B — Bot Comments and Replies to Itself

### 12.1. Faulty Design

```text
PR human comment: "Please rerun checks"
         │
         ▼
Bot receives pullrequest:comment_created
         │
         ▼
Bot POSTs "Checks scheduled"
         │
         ▼
Bitbucket emits pullrequest:comment_created for bot's comment
         │
         ▼
Bot POSTs "Checks scheduled" again
```

If the receiver relies solely on `X-Request-UUID`, every comment looks like a brand-new request and the loop goes undetected.

### 12.2. Multi-Layer Prevention

1. Reply only to **comments containing a valid command** (e.g., `"/ci rerun"`), not every comment.
2. Confirm the **comment actor** is not the integration's own bot account.
3. Include `comment.id` in the command's **business key**, e.g., `repo_uuid + PR_ID + comment_ID + command`.
4. Record that the command was processed; if the event is redelivered, do not POST a second time.
5. Include a **fixed marker** or structured format in bot-created comments so the receiver recognizes them as a secondary safeguard.
6. Do not treat a human quoting old output as a new command unless it matches the command syntax.
7. For progress updates, consider updating **one bot-owned comment** instead of adding a new comment on every state change.

### 12.3. Comment Filter Example

```javascript
function classifyPrComment(eventKey, body, botAccountId) {
  if (eventKey !== "pullrequest:comment_created") {
    return { action: "IGNORE" };
  }

  const actorId = body.actor?.account_id;
  const text = body.comment?.content?.raw ?? "";
  const commentId = body.comment?.id;
  const prId = body.pullrequest?.id;
  const repoId = body.repository?.uuid;

  if (actorId === botAccountId) return { action: "IGNORE_SELF" };
  if (typeof text !== "string" || !/^\/ci rerun(?:\s|$)/i.test(text.trim())) {
    return { action: "IGNORE_OTHER_COMMENT" };
  }

  if (!repoId || !prId || !commentId) return { action: "INVALID" };

  return {
    action: "RERUN_CI",
    businessKey: `${repoId}:${prId}:${commentId}:rerun-ci`
  };
}
```

This sample runs **after HMAC verification**. Use the bot's account ID matching the identity type the integration operates under; when apps act on behalf of users or payloads lack expected IDs, add permission and marker checks. Never rely solely on a display name like "CI Bot".

### 12.4. What Do Markers Help With, and What Don't They?

Example bot-generated comment:

```text
CI checks scheduled for abc123.
<!-- integration:payment-ci; operation=pr-42-ci-rerun-comment-188 -->
```

Markers help locate integration-managed comments after a crash and avoid creating duplicate comments. However, markers can be copied or edited; they **do not prove** sender permissions and never replace `actor`, PR/comment ID, or webhook authentication checks.

### 12.5. Distinguishing Comments from Commands

A comment saying "I agree with the CI results" must not trigger `rerun`. A comment containing `"/ci rerun"` from an unauthorized account must also not trigger resource-heavy or privileged jobs.

The receiver should check:

- Exact command syntax.
- Requester's authorization (against internal policy and trusted data).
- Allowed repository/PR.
- Whether the command was already processed.
- Rerun rate limits within a time window and quota policies.

Never execute shell commands directly using user-supplied comment strings.

## 13. Scenario C — Bot Edits PR Description on `pullrequest:updated`

### 13.1. Cause

A service wants to embed a test summary in the PR description. On every `pullrequest:updated`, it appends the current timestamp to the description and calls PUT. That PUT triggers a new PR update event, invoking the service again.

### 13.2. Fixing with Desired-State Reconciliation

Instead of "append status", do this:

1. Claim a dedicated block inside the description owned by the bot.
2. Compute block content strictly from the **SHA and existing test results**.
3. Read the current PR description.
4. Replace only that block if its content differs.
5. If unchanged, **do not write**.
6. After a successful write, store `desired_content_hash`.
7. When the echo event arrives, the content already matches so the handler chooses **NO_OP**.

Example:

```markdown
Description written by the PR author remains intact.

<!-- payment-ci:start -->
Commit abc123: tests PASSED; coverage 87%.
<!-- payment-ci:end -->
```

Keep markers stable; never insert `updated_at = now()` into the block on every run unless that timestamp is genuinely part of the desired state.

### 13.3. Handling Concurrency

While the bot reads the description, the PR author might be editing it. If the bot PUTs an outdated description, it can **overwrite edits the human just made**.

Therefore:

- Prefer APIs supporting conditional updates/versions/ETags when available.
- If the API lacks conditional updates, minimize write scope, re-read immediately before updating, and lock per PR.
- Move machine-generated output to comments, statuses, or external reports if syncing descriptions risks overwriting human edits.
- After PUT, verify portions of the description outside the bot's block were not lost.
- Never blindly retry with a stale payload.

**Loop prevention must never come at the expense of losing user edits.**

## 14. Scenario D — Bot Creates Commits and Triggers Follow-Up Pushes

### 14.1. When Does This Happen?

A formatter bot receives `repo:push`, runs a formatter, commits changed files, and pushes back to the same branch. The bot's push emits a new `repo:push`; the bot runs the formatter again. If the formatter is non-deterministic, embeds timestamps into files, or edits fluctuating metadata, the branch can accumulate endless machine-made commits.

### 14.2. How to Break the Cycle

- Run only on permitted branches; never grant direct push permission to `main` just so a bot can format.
- Use a **deterministic** formatter: identical input produces identical output.
- **Do not commit if the working tree/tree did not change** after formatting.
- When the bot creates a commit, tag/identify it via **bot identity + commit metadata** within trusted scope.
- On bot-authored pushes, skip **formatting write-back** while still running required CI checks if policy demands.
- Branches with open PRs should not be force-pushed or have history rewritten by bots without team agreement.
- Cap how many consecutive self-edits a bot may make on the same branch/SHA or causal chain, then escalate with an error notice to humans.

Example check before committing:

```bash
# In a sandbox/runner with the right branch checked out:
formatter-command

# Commit only if an uncommitted diff actually exists.
git diff --exit-code
```

`git diff --exit-code` exits non-zero when tracked files changed. Also check staged/untracked files per team conventions, and never ignore real formatter error exit codes. This snippet illustrates **no-change → no-write** only, not a copy-paste CI script for every tool.

### 14.3. Commit Markers Are Not Trusted Credentials

A commit message containing `[ci skip]` or `generated-by-bot` may follow a specific CI tool's convention, yet:

- Not every CI system or webhook respects that marker.
- Users can type the marker manually.
- Markers do not replace branch restrictions, Git author/signer verification, or credential permissions.
- If a bot writes differing commits, a marker alone will not stop the chain if the handler keeps writing.

**Stopping rules must live in business logic**, not solely in an easily copied text string.

## 15. Scenario E — Two Services Edit the Same Data Back and Forth

Here is a loop **that cannot be fixed by "ignore my own comments"**:

```text
Service A listens to PR updated:
  If CI is green → set label/description "ready"

Service B listens to PR updated:
  If release approval is missing → set label/description "not-ready"

A sees "not-ready" → edits to "ready"
B sees "ready"     → edits to "not-ready"
...
```

Each service reacts only to events from **the other service**, so self-actor filtering never stops the loop. Solution:

1. Establish **a single owner** for the target state field, or consolidate policies into **one state machine**.
2. Separate owned fields: `ci_state`, `review_state`, `release_ready`, instead of letting two services overwrite one ambiguous flag.
3. Compute `release_ready` as a **derived** value from CI and review, owned by one component.
4. Skip writing when the derived state already matches.
5. Record decision version or correlation ID rather than relying on "whoever wrote first".
6. Enforce invariants: e.g., `release_ready=true` only when both CI and release approval pass.
7. Upon detecting state oscillation, halt automated writes and alert the owner.

A system can **stop looping** once idempotency is added yet still produce wrong decisions if policies conflict; fix the **state semantics**, not just traffic volume.

## 16. Monitoring, Alerting, and Stopping an Active Loop

### 16.1. Signs of a Loop

- Rapid surge in `pullrequest:comment_created` with nearly identical comments from one bot.
- Same `commit_sha` and `status_key` updated repeatedly with no new build.
- A PR description alternating back and forth between two values.
- Burst of automation-created `repo:push` events in a short window.
- Rising API `429 Too Many Requests`, fast-growing receiver queues, Jenkins repeatedly running the same job.
- Slowed PR workflows and review threads drowned in bot noise.

### 16.2. Logs Sufficient to Reconstruct the Causal Chain

Recommended fields:

| Log field | Purpose |
| --- | --- |
| `event_key` | Identifies webhook type |
| `hook_uuid`, `request_uuid`, `attempt_number` | Distinguishes source, delivery, and retry |
| `repository_uuid`, `pr_id`, `commit_sha`, `status_key` | Identifies affected resources |
| `actor_id` | Distinguishes the user/app triggering the event |
| `business_operation_key` | Groups business-equivalent events |
| `correlation_id` | Links webhook to API write or CI job |
| `decision` | `ACCEPT`, `IGNORE_SELF`, `DUPLICATE`, `NO_OP`, `WRITE` |
| `api_method`, `api_resource`, `http_status` | Shows executed side effects |
| `desired_state_hash`, `current_state_hash` | Proves whether a real change existed |
| `queue_lag_ms`, `attempt_count` | Tracks load and retries |

Never log tokens, secrets, full PR descriptions, or sensitive comment text without valid justification and compliant storage policies.

### 16.3. Metrics and Alerts

Organizations can track:

- Webhook deliveries/minute by event key and repository.
- Rates of `IGNORED`, `DUPLICATE`, and `NO_OP` decisions.
- Ratio of **API writes / business events**; unusual spikes warrant investigation.
- Edits to the same PR/comment/status key within a time window.
- Jenkins job count per commit SHA.
- HTTP 429/5xx, timeouts, and queue backlogs.
- Causal chains exceeding a **hop threshold** or lacking a terminal state.

**Sandbox threshold example:** one valid command comment should emit at most one confirmation comment and one CI job per `comment_id`. If more than one appears, alert and halt side effects for that operation. This is an application rule, not a Bitbucket platform limit.

### 16.4. Incident Containment Procedure

1. Identify the looping webhook/receiver/operation and its blast radius.
2. **Pause write-back actions** in the receiver or disable the relevant webhook per authorized permissions; avoid altering every webhook in the workspace before knowing the scope.
3. Preserve logs, request IDs, and commit/PR/status keys for investigation.
4. Never bulk-delete PR data or force-push to "clean up" without assessing consequences.
5. Deploy a rollback/hotfix for filtering + idempotency/no-op logic.
6. Confirm the system no longer emits new API writes for echo events.
7. Triage prior side effects: duplicate comments, overwritten statuses, bot commits.
8. Re-enable in a controlled manner while monitoring rates and per-operation write caps.
9. Write a postmortem: root cause, feedback path, missing guards, and regression tests to add.

Avoid crudely blocking all bot events if doing so drops vital release/security signals. Prefer turning off the **looping side effect** while keeping logging and reconciliation active.

## 17. Webhook Delivery, Retries, Rate Limits, and Security

### 17.1. Bitbucket Cloud Delivery Rules

Per Atlassian guidance:

- If the receiver returns HTTP **500–599**, Bitbucket may automatically retry up to **two more times**.
- If no response arrives within roughly **10 seconds**, the delivery may be recorded as **TIMEOUT**.
- The `X-Attempt-Number` header helps identify delivery attempts.
- Request history is viewable under **Repository settings → Webhooks → View requests** after enabling history.
- Webhook payloads are capped around **256 KB**; oversized events may fail to send as expected.

Do not assume every error, timeout, or disabled webhook will replay automatically. For critical workflows, design out-of-band reconciliation.

### 17.2. Rate Limiting Is Not a Loop Breaker

Bitbucket Cloud write APIs enforce rate limits. If a receiver calls PUT status 500 times in a few minutes, it may hit HTTP 429. Backoff reduces load, yet **once the wait expires**, the logical loop resumes.

The real fix is removing faulty write conditions and non-convergent states, then layering rate limits, backpressure, and circuit breakers on top.

### 17.3. Circuit Breakers and Write Caps

A defensive fallback:

```text
For each (repo, PR/commit, operationType):
  if write_count_per_window > approved_limit:
      stop mutating actions
      record incident
      notify integration owner
      continue accepting/logging events safely
```

Apply this at the **business operation level**, not just raw HTTP requests. For legitimate workflow retries, distinguish "retrying to finish one job" from "spawning unbounded new work."

This is a **last-resort guardrail**, not a replacement for a proper state machine.

### 17.4. Never Return 2xx Before Safe Receipt

When a valid event requires processing, write to the durable inbox/outbox before returning HTTP 202. If an event is accepted yet lost to a server crash, the external sender may not retry.

Conversely, for valid authenticated events that are **out of scope or already completed**, returning `204` is appropriate; never return 5xx and force Bitbucket to keep retrying an event the receiver intentionally skipped.

### 17.5. Securing Write-Back Credentials

- Grant Bitbucket tokens only the scopes/permissions needed to read/write intended resources.
- Use managed service accounts rather than personal tokens belonging to former team members.
- Never put credentials in webhook URLs, Git commits, debug JSON, or log messages.
- Restrict writes to protected branches; automation must respect branch restrictions.
- Only allow authenticated workflows to execute side effects; lock down Jenkins triggers coming from unauthorized comments.
- Document explicit owners for each status key, comment format, and PR field.
- Enforce webhook secrets, rotation, and HTTPS; IP allowlists are supplementary and never replace HMAC.
- Separate status/PR write rights from merge rights: webhooks are never a way to bypass merge checks.

## 18. Regression Testing: Proving the Loop Is Broken

### 18.1. Test Suite for Retries and Echoes

| ID | Input | Expected result |
| --- | --- | --- |
| T1 | One `repo:push` to `main` | Exactly one CI job for the matching commit/SHA |
| T2 | Bitbucket retries same delivery/request UUID | No second job created |
| T3 | Two distinct webhooks send the same push | Business key ensures only one job is needed |
| T4 | CI creates `repo:commit_status_created` | `repo:push`-only handler launches no new job |
| T5 | CI updates `repo:commit_status_updated` | Does not write the same status key/state again |
| T6 | Human comments `/ci rerun` | One command processed if sender is authorized |
| T7 | Bot POSTs confirmation comment | Bot's comment event is ignored; no new reply |
| T8 | Webhook retries human's comment | Does not POST confirmation comment a second time |
| T9 | PR description already holds desired block | `NO_OP`, no PUT |
| T10 | Two services try to flip one field opposite ways | State owner/policy prevents oscillation |
| T11 | Formatter bot runs on already-formatted commit | No new commit created |
| T12 | Request missing or failing `X-Hub-Signature` | HTTP 401/403; nothing enqueued/written |
| T13 | API write succeeds yet worker crashes before saving result | Worker retry reconciles; no duplicate resource created |
| T14 | API returns 429/5xx | Bounded retry with backoff; no causal loop |
| T15 | Event from repository outside allowlist | ACK/ignore; nothing written to Bitbucket |

### 18.2. Testing with Observable State

In a sandbox:

1. Set up a test repo and PR with a webhook subscribed only to the events under test.
2. Enable **View requests → Enable history**.
3. Configure the receiver with HMAC, logging, and **dry-run** mode initially.
4. Trigger one intentional user event; verify a valid decision.
5. Enable bounded sandbox side effects.
6. Observe **event A → API write → event B**; verify B gets `IGNORE_SELF` or `NO_OP`.
7. Test delivery retries and simulated crashes by re-running jobs against persisted records without pushing risky code to production.
8. Confirm comment/status/build job counts do not exceed expected totals.
9. Create a fresh PR/commit to verify filters **do not accidentally block legitimate activity**.
10. Record PASS/FAIL results using request IDs, business keys, action logs, and commit SHAs.

### 18.3. "Zero Loop" Metrics

For a single valid `repo:push` triggering CI:

```text
1 business event repo:push
  → 1 job request for (repo, commit, suite)
  → 0 or 1 status create (INPROGRESS)
  → 0 or 1 final status update (SUCCESSFUL/FAILED)
  → 0 job requests from status echo
```

The exact number of status updates depends on the workflow, yet must have a **known upper bound** with every write accounted for. If an integration intentionally emits multiple progress statuses, model a state machine where every valid transition still terminates.

## 19. Case Exercises and Self-Check Questions

### Exercise A — Trace a Loop from Status Events

A webhook subscribes to `repo:push`, `repo:commit_status_created`, and `repo:commit_status_updated`. The receiver calls `POST` build status on **every event** using a random status key.

Answer:

1. How does the feedback loop unfold?
2. Why does storing `X-Request-UUID` alone fail to prevent the loop?
3. Which event should be kept if the goal is solely CI after push?
4. Why should a stable `status_key` be used?
5. Before PUT/POST, which state must the worker compare?

**Hint:** sever the status → status path, limit trigger to `repo:push`, use business key `(repo, sha, suite)`, read current status and skip writing when it matches desired state.

### Exercise B — Fix a Comment-Replying Bot

A bot is configured: "every PR comment containing the word `test` → POST `Tests scheduled`." The bot's own confirmation comment also contains the word `test`, causing the system to loop.

Propose:

- Explicit command syntax, such as `"/ci rerun"` instead of matching `test`.
- An actor/identity filter for the bot.
- A business key based on `comment.id`.
- Permission checks for the caller.
- Handling duplicate deliveries and post-POST crashes.
- A rule to post the comment once and finish.
- Tests proving bot comments do not trigger new comments.

### Exercise C — Design Convergent State

A receiver listens to `pullrequest:updated` and wants to place a summary block in the PR description:

```text
CI: SUCCESSFUL
Coverage: 87%
Commit: abc123
```

Describe the algorithm:

1. Read current PR and source SHA.
2. Compute the desired block purely from CI results pinned to that SHA.
3. Compare the block with the current description.
4. If identical → `NO_OP`.
5. If different → update only that block while preserving user edits.
6. Echo event arrives → compare again, remains `NO_OP`.

Why would adding `updated_at = now()` on every run break convergence?

### Exercise D — Distinguish Retries from Self-Triggering Loops

| Log data | Preliminary conclusion |
| --- | --- |
| Same request UUID, attempt 1 → 2 after HTTP 503 | Delivery retry |
| Five distinct comment IDs from the same bot within 2 seconds | Multiple new events; suspect feedback loop |
| Two distinct webhook UUIDs reporting the same PR merge | Likely overlapping scope subscriptions |
| Status key changes randomly on every write | Likely creating new statuses continuously |
| PR field alternates `ready/not-ready` between two bots | Oscillation from conflicting policies |
| One new push SHA, one build job, and one final status | Likely a healthy workflow |

### Self-Check Questions

1. How does a feedback loop differ from a delivery retry?
2. Why can a bot's new comment emit a new `pullrequest:comment_created` event?
3. Why does writing a build status not automatically emit `repo:push`?
4. If CI only needs to run after pushes, should you subscribe to status updated?
5. Which header identifies the event type, and which verifies HMAC?
6. Why is `actor.display_name` insufficient to reliably distinguish bots?
7. How do delivery idempotency keys and business operation keys differ?
8. Can a short-TTL UUID cache stop a comment → comment loop?
9. Why should you skip `PUT`ting the same old status when nothing changed?
10. Why should `status_key` stay stable per tool/suite?
11. To avoid duplicate comments after a post-POST crash, what must the worker do?
12. How do you edit a PR description without overwriting human content?
13. How should two bots with conflicting desired states be fixed?
14. Why do throttling/backoff only slow down a loop rather than stopping it?
15. When should you ACK 204 vs. return an error?
16. Which log fields are needed to reconstruct a causal chain?
17. Why must you test both bot-generated events and new human events?
18. When a production loop is discovered, what should the first action be?
19. Why should you never use an Admin token or remove branch restrictions to "fix" a loop?
20. How do you prove a webhook still serves business needs after adding guards?

**Passing criteria:** The learner can analyze a webhook → Bitbucket write → webhook feedback loop, identify stopping points at two or more layers, design idempotency/desired-state logic, and describe tests covering both retries and bot-created events.

## 20. Project Implementation Checklist

### Before Deployment

- [ ] Document **workflow owner**, service account, and Bitbucket resources permitted for writes.
- [ ] Map incoming events against generated REST/Git side effects.
- [ ] Subscribe only to minimal event keys; avoid unnecessary repo/workspace overlap.
- [ ] Verify HMAC, HTTPS, and request body limits.
- [ ] Enforce actor/repo/branch allowlists on handlers that write back.
- [ ] Define business keys and unique constraints against duplicates.
- [ ] Standardize stable status keys/comment markers/PR field owners.
- [ ] Implement read-before-write and no-op checks against current desired state.
- [ ] Use durable queues/inbox/outbox for tasks requiring delivery guarantees.
- [ ] Enforce rate limits, bounded retries, and circuit breakers.

### During Rollout

- [ ] Test in a sandbox; never use production webhooks to test loops.
- [ ] Run dry-run mode before enabling write side effects.
- [ ] Run T1–T15 including at least one self-triggering test.
- [ ] Track write counts per PR/commit and tracing correlation.
- [ ] Never log secrets/tokens or sensitive content.
- [ ] Ensure authorized personnel can halt write-backs during an incident.
- [ ] Maintain rollback and reconciliation steps after stopping a loop.

### During Operations

- [ ] Periodically audit webhook triggers and owners.
- [ ] Monitor unusual spikes in bot-created comments/statuses/commits.
- [ ] Rotate credentials when staff or permissions change.
- [ ] Review whether new workflows emit events subscribed to by existing workflows.
- [ ] Re-verify after Bitbucket or CI tools change event types/APIs.
- [ ] Periodically drill handling "bot spamming comments" or "status update loop".
- [ ] Document exceptions and reasons allowing a business operation to re-run.

## 21. Official References

Resources specific to **Bitbucket Cloud**; do not use Bitbucket Data Center's `/rest/api/latest` APIs for this lesson:

- [Manage webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Event payloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [Troubleshoot webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/)
- [Webhooks REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/)
- [Commit statuses REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/)
- [Pull requests REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Repository access token permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/)
- [Change notice: Updating commit status permissions — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/bitbucket-api-changes-commit-status/)
- [Bitbucket Cloud rate limit troubleshooting — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-rate-limit-troubleshooting/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Use branch permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Node.js crypto HMAC/timingSafeEqual — Node.js](https://nodejs.org/api/crypto.html)

**Takeaway:** Stopping loops is more than blocking duplicate requests. **Retries** typically repeat the same delivery; **feedback loops** generate **brand-new events** after every bot write-back to Bitbucket. Combine **minimal triggers → authentication and filtering → two-tier idempotency → desired-state comparison before writing → durable processing → monitoring/circuit breakers**, and assign clear single ownership for every field or state automation is permitted to modify.
