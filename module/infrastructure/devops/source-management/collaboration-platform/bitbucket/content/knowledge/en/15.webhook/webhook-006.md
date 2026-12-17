# Handling Duplicate Events, Out-of-Order Deliveries, and Preventing Duplicate Side Effects

## 1. Lesson Objectives

In Bitbucket Cloud, webhooks transmit information about `repo:push`, `pullrequest:created`, `pullrequest:updated`, `pullrequest:fulfilled`, and many other repository events to an HTTP receiving service. These services may send notifications, update Jira/dashboards, trigger CI outside Bitbucket Pipelines, or feed merged versions into a release pipeline. The challenge is not just **receiving the right payload**, but **handling things properly when webhooks arrive multiple times, out of order, or concurrently**.

After this lesson in the **Webhook** chapter, you will be able to:

- Distinguish **retries of the same delivery**, **different business events producing the same effect**, and **older events arriving after newer ones**.
- Read the `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, and `X-Attempt-Number` headers along with required payload fields.
- Design **idempotency keys** based on *business intent*, not solely on request UUIDs.
- Use an **inbox/event ledger**, unique constraints, and transactions to prevent duplicate processing across multiple workers.
- Distinguish delivery failures, asynchronous processing failures, and external system side effects.
- Use **versions/watermarks**, current-state queries, and re-verification before sensitive tasks to mitigate out-of-order events.
- Build a processing pipeline with queues, retry backoff, dead-letter queues (DLQs), auditing, and periodic reconciliation.
- Apply safe patterns when updating PR states, launching CI, sending notifications, and deploying.

> **Scope:** Bitbucket Cloud and team-managed receiver services. Code/SQL snippets in this lesson are design illustrations and must not be deployed straight to production without completing security, permissions, integration tests, and failure handling. Never assume Bitbucket guarantees **exactly-once** delivery or always preserves the order an application expects.

## 2. Why Does One Event Not Equal One Task?

A webhook is a **network notification**. A delivery travels from Bitbucket Cloud over the Internet to your endpoint, gets authenticated, recorded, and triggers business processing. Even with valid source data, any hop can time out, drop connections, or fail after receipt.

### 2.1. Three Problems Commonly Lumped Together

| Phenomenon | Example | Why it happens | Core mitigation |
| --- | --- | --- | --- |
| **Duplicate delivery (retry/replay)** | `repo:push` reaches the receiver; server enqueues it then returns 500; Bitbucket resends. | Sender is unsure the first request succeeded. | Persist delivery ID and a **unique idempotency key** durably before returning success. |
| **Different events, same effect** | Merging a PR emits `pullrequest:fulfilled` and updates `main` emitting `repo:push`; both request a deploy. | Two event types describe two perspectives of the same change. | Pick one primary trigger source or **key the business task** by release/ref/commit. |
| **Out-of-order / concurrent processing** | Commit B is pushed after A, yet a worker finishes B first and A overwrites the dashboard. | Queues, networks, retries, multiple workers, and slow jobs cause completion order to differ from emission order. | Query current state, compare versions, serialize per entity, or use compare-and-swap. |

A fourth problem is **lost delivery**: the webhook never arrives due to networking, payload size, configuration, or exhausted retries. Idempotency **does not** solve this; you need **reconciliation** via the REST API or source snapshots.

### 2.2. Timeline Example

```text
Time          Bitbucket                     Receiver/Worker
09:00:00      Push A to main
09:00:01      POST A ---------------------> Receives A, writes to queue
09:00:02                                   Returns 500 due to HTTP response bug
09:00:03      Retries A ------------------> Receives A a 2nd time
09:00:04      Push B to main
09:00:05      POST B ---------------------> Receives B
09:00:06                                   Worker B finishes first
09:00:08                                   Worker A finishes afterward

Without guards:
  - A may trigger 2 builds/deploys.
  - B's displayed state may be overwritten by A.
```

**Design goal:** Repeating the same business intent causes no unintended side effects when an event is redelivered; final state reflects the true state in Bitbucket; and the system can self-heal if deliveries are missed.

## 3. Actual Guarantees of Bitbucket Cloud

### 3.1. Request Headers and Retries

Per Atlassian documentation, Bitbucket Cloud webhook requests include these headers:

| Header | Meaning | Proper use |
| --- | --- | --- |
| `X-Event-Key` | Event type, e.g., `repo:push`. | Select processing logic matching the event's schema. |
| `X-Hook-UUID` | Identifier of the webhook that triggered the request. | Distinguish webhooks across different configurations. |
| `X-Request-UUID` | Identifier of the request sent by Bitbucket. | Correlation for request logs and delivery investigation; do not treat as a sole unique business key. |
| `X-Attempt-Number` | Delivery attempt number for the payload. | Distinguish delivery attempts and aid retry diagnostics. |
| `X-Hub-Signature` | HMAC of the raw body when the webhook has a secret. | Verify request integrity and origin before business ingestion. |

Atlassian documents that Bitbucket Cloud **automatically retries up to two times** when an endpoint returns HTTP in the **500–599 range**. If no response arrives after roughly **10 seconds**, the delivery is marked timed out. Do not assume all 4xx errors, network errors, and timeouts follow the same retry rule. To inspect actual behavior, view **Webhooks → View requests → View details**. Request history must be enabled beforehand to capture subsequent requests.

**Important:** While the documentation lists `X-Request-UUID` and `X-Attempt-Number`, do not assume an invariant that request UUIDs never change across all attempts, webhooks, or processing paths. Use them for **tracing**; to guarantee prevention of duplicate side effects, add a **stable business key** and unique constraint.

### 3.2. Do Not Infer "In-Order Arrival" from Timestamps

A webhook stream is not a globally ordered commit log for the receiver. Even when requests arrive in chronological order, one worker can take longer than another. Moreover:

- `X-Attempt-Number` is the **delivery attempt count**, **not** a commit or PR version.
- `X-Request-UUID` is a **request ID**, **not** an indicator of which event is newer.
- `actor`, commit author timestamps, and `pullrequest.updated_on` represent different things; user clocks or timestamps cannot replace reliable commit ordering.
- Two parallel branches have **no single numeric version** to compare greater/less than.

In Git, commit hashes **do not increase monotonically**; compare ancestry when needed, or query the live ref. For PRs, `updated_on` is a useful diagnostic signal, yet critical decisions should still **query current PR state via API**.

## 4. Parsing Payloads to Extract the Right Keys

### 4.1. `repo:push` Can Update Multiple Git Refs

Push payloads include `repository`, `actor`, and `push.changes[]`. Each element describes a before/after ref; a single push can modify multiple refs. Per documentation:

- `new=null` when a ref is deleted.
- `old=null` when a new ref is created.
- `new.type` can be `branch` or `tag`.
- `new.target.hash` is the commit after the ref update (when `new` exists).
- `forced` identifies a force-push.
- `commits` usually holds at most **5 commits** and includes `truncated`; do not treat this array as full history.

Condensed payload:

```json
{
  "repository": { "full_name": "nhom-san-pham/api-service" },
  "push": {
    "changes": [
      {
        "old": { "type": "branch", "name": "main", "target": { "hash": "aaaa111" } },
        "new": { "type": "branch", "name": "main", "target": { "hash": "bbbb222" } },
        "created": false,
        "closed": false,
        "forced": false,
        "commits": [{ "hash": "bbbb222", "message": "Fix API validation" }],
        "truncated": false
      }
    ]
  }
}
```

This JSON is **illustrative**; abbreviated hashes should not be used as production keys. When building real idempotency keys, use the **full hash** provided by the payload (and verify via API where needed).

### 4.2. `pullrequest:*` Targets a Specific PR Entity

Common events:

| Event | Business meaning | Typically appropriate key |
| --- | --- | --- |
| `pullrequest:created` | PR created. | Destination repository + PR ID + action type `pr-created`. |
| `pullrequest:updated` | PR metadata or content updated. | Process against latest PR state; do not assume every update needs a notification. |
| `pullrequest:approved` / `pullrequest:unapproved` | Reviewer changed approval state. | Repository + PR ID + reviewer + *current state*; re-query if needed. |
| `pullrequest:fulfilled` | PR merged. | Destination repository + PR ID + `pr-merged` for notifications, or **deployment revision** for deploys. |
| `pullrequest:rejected` | PR declined. | Destination repository + PR ID + `pr-declined`. |

**Never use PR ID alone** as a system-wide key: different repositories can both have PR number `36`. For forked PRs, the source repository differs from the destination; always confirm the destination repository/branch when updating release systems.

### 4.3. Delivery Keys vs. Business Keys

| Deduplication tier | Example key | Purpose | What it does not guarantee |
| --- | --- | --- | --- |
| **Delivery/inbox** | `hookUUID + requestUUID` and attempt metadata if needed | Tracing and reducing reprocessing of the same request. | Does not catch two distinct events both triggering a deploy. |
| **Git ref update** | `repoUUID + refType + refName + oldHash + newHash` | Prevent reprocessing the exact same ref transition. | A force-push can revert a ref back to an old hash; check intent and live state. |
| **Build** | `repoUUID + commitHash + pipelineKind` | One logical build per commit and check type. | Does not allow intentional reruns under a newer config version without adding `runVersion`. |
| **PR notification** | `repoUUID + prID + eventPurpose` | Avoid resending a "PR merged" notification. | Other valid PR updates need separate keys/state refreshes. |
| **Deployment** | `environment + service + releaseRevision` | Prevent two deploy requests for the same build into the same environment. | Does not stop an older release from finishing after a newer one; needs order guards. |

**Principle:** Choose keys based on the **side effect you want to execute logically once**, not merely on raw payloads, arrival timestamps, or attempt numbers.

## 5. Three Coordinated Layers of Idempotency

### 5.1. Layer A — Authenticate Requests Before Writing to Inbox

The receiver must:

1. Accept only HTTPS, enforce body size limits, and validate method/content type.
2. Verify `X-Hub-Signature` using HMAC with **raw bytes**, a securely stored secret, and constant-time comparison.
3. Confirm `X-Event-Key` is in the accepted list.
4. Confirm `repository.uuid`/actual repository matches the allowlist alongside the configured hook identity.
5. Parse JSON after signature verification and validate the fields used to derive keys; ignore out-of-scope events without side effects.

Headers such as `X-Event-Key`, `X-Request-UUID`, branch name, or PR ID **are not self-authenticating if read as plain strings**. HMAC proves the request body was not altered in transit with the right secret; the app must also verify headers and hook identity against trusted configuration. With multiple senders, bind secrets per **hook/workspace** appropriately.

### 5.2. Layer B — Inbox and Unique Constraints

Never use an in-memory `Set` inside individual web servers for deduplication in production: servers restart, scale out across multiple instances, or lose memory. Use a **durable database/queue** capable of single-creation semantics per key.

Example PostgreSQL schema:

```sql
-- Verified and accepted events
CREATE TABLE webhook_inbox (
  id             BIGSERIAL PRIMARY KEY,
  hook_uuid      TEXT NOT NULL,
  request_uuid   TEXT,
  event_key      TEXT NOT NULL,
  repository_uuid TEXT NOT NULL,
  business_key   TEXT NOT NULL UNIQUE,
  payload        JSONB NOT NULL,
  state          TEXT NOT NULL DEFAULT 'PENDING',
  attempts       INTEGER NOT NULL DEFAULT 0,
  received_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  processed_at   TIMESTAMPTZ
);

CREATE INDEX webhook_inbox_pending
  ON webhook_inbox (state, received_at);

-- Only one logical job per target; each job type has its own unique key.
CREATE TABLE integration_jobs (
  id             BIGSERIAL PRIMARY KEY,
  job_key        TEXT NOT NULL UNIQUE,
  job_type       TEXT NOT NULL,
  payload        JSONB NOT NULL,
  state          TEXT NOT NULL DEFAULT 'PENDING',
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

When writing to the inbox in a transaction, use `INSERT ... ON CONFLICT DO NOTHING` on `business_key`. If the record already exists, the receiver **logs a duplicate delivery and returns 2xx** without enqueueing another job. If the database cannot persist durably, return a server error so retry mechanisms can work, rather than returning a false 2xx success.

SQL example:

```sql
INSERT INTO webhook_inbox
  (hook_uuid, request_uuid, event_key, repository_uuid, business_key, payload)
VALUES
  ($1, $2, $3, $4, $5, $6::jsonb)
ON CONFLICT (business_key) DO NOTHING
RETURNING id;
```

**Important:** `business_key` should not be identical across unrelated events with different goals. For example, `pullrequest:updated` legitimately occurs multiple times, so key by **each revision/state change** or turn it into a **refresh current PR** request. Never "drop all future updates" simply because a PR ID was seen once.

### 5.3. Layer C — Downstream Side-Effect Idempotency

Inbox deduplication at ingestion **is not enough** to prevent duplicate side effects once workers execute. There is a dangerous window:

```text
Worker calls Deploy API or sends email
            |
            v
Target system executes successfully
            |
            X Worker crashes before writing DONE to database
            |
            v
Worker retries and calls the API again
```

This is why you **cannot rely solely on an "exactly-once queue consumer" to guarantee exactly-once side effects in external systems**. You also need:

- Target APIs supporting **Idempotency-Key** (when available): pass the **same key** across all retries of the same task.
- If the API lacks idempotency keys, design actions as **PUT/upsert of desired state**, or query target state before calling.
- Maintain an `integration_jobs` table with a unique `job_key` tracking `PENDING/RUNNING/SUCCEEDED/FAILED`.
- For emails/notifications, record a **notification key** and accept residual risk where providers offer no idempotency.
- For deploys, take an environment lock/lease and verify the version **immediately before starting or committing the final state**.

**Operational transparency:** Not every external system can guarantee strict exactly-once behavior. The realistic goal is **at-least-once delivery + idempotent business effects + reconciliation**.

## 6. Transactional Inbox and Outbox: Preventing Lost Work on 2xx

### 6.1. Never ACK Before Durable Persistence

If the receiver returns HTTP `204` and only then attempts to write to a queue, the process may crash and lose the event completely. Conversely, if it persisted the queue entry but the response dropped, the sender retries; the inbox must recognize it and avoid creating another task.

Recommended flow:

```text
HTTP POST
  |
  +--> Verify raw-body HMAC
  +--> Validate event/schema/repository
  +--> BEGIN TRANSACTION
  |      +--> INSERT inbox ON CONFLICT DO NOTHING
  |      +--> INSERT outbox/job if new event
  |      +--> COMMIT
  +--> HTTP 2xx (durably persisted)
                           |
                           v
                     Worker/Outbox dispatcher
                       +--> call target system
                       +--> record outcome
                       +--> retry/DLQ on error
```

When the queue resides outside the database, use a **transactional outbox**: the transaction writes both the inbox row and outbox message to the same DB; a separate dispatcher publishes outbox rows to the broker and marks them sent. Because the dispatcher itself can publish twice if it crashes between publish and mark, workers still require idempotency.

### 6.2. Receiver Pseudocode

```text
function acceptWebhook(request):
    require HTTPS
    raw = readRawBodyWithLimit(request, maxBytes)
    assertValidHMAC(raw, request.headers, secretForHook)
    event = validateJSONSchema(raw)
    assertAllowedRepositoryAndEvent(event)

    businessKey = deriveKey(event)
    beginTransaction()
      inserted = insertInboxIfAbsent(businessKey, event)
      if inserted:
          insertOutboxIfAbsent(jobKey(event), classifyJob(event))
    commit()

    return HTTP 204
```

This is **pseudocode**, not ready-to-run Node/Python code. The `insert...IfAbsent` steps must rely on **unique constraints/transactions** so two concurrent HTTP requests cannot both succeed. Return 204 only after commit; if the DB errors before commit, return 5xx to indicate persistence failed.

## 7. Handling Out-of-Order Events

### 7.1. Both Out-of-Order Arrival and Out-of-Order Completion Are Dangerous

Suppose Git branch `main` moves from commit A to B:

```text
08:00 Push A succeeds; webhook A creates job index(A).
08:01 Push B succeeds; webhook B creates job index(B).
08:02 Worker B writes dashboard: main = B.
08:03 Worker A writes dashboard: main = A.  <-- Wrong, even though A was sent first!
```

The issue here is **last-completion-wins** instead of **latest-authoritative-state-wins**. Do not try to fix this by comparing whether hash B > A: commit hashes are identifiers, **not** monotonically increasing sequence numbers.

### 7.2. Four Resolution Patterns

| Approach | Idea | Fit / limitations |
| --- | --- | --- |
| **Fetch-current-state** | After receiving webhook, call Bitbucket REST API for current repo/PR state. | Summary dashboards; avoids applying stale snapshots. Requires API permissions and rate-limit handling. |
| **Serialize per entity** | Only one worker processes jobs for the same `repo + branch` or `repo + PR ID`. | Ordering-sensitive tasks; still must check version because deliveries themselves can arrive out of order. |
| **Watermark/version + CAS** | Store applied version; update only if event is newer. | Sources with reliable comparable versions; for Git hashes, check ancestry/live ref. |
| **Convergent/desired-state processing** | Events merely mark "refresh needed"; worker computes state from source of truth and upserts. | Final-state sync (PR dashboard, branch head). Multiple events can coalesce into one refresh job. |

For state such as **is a PR currently OPEN/MERGED/DECLINED**, **fetch current PR** is generally safer than treating each webhook as an imperative "set state to payload". For builds/deploys, pin a **specific commit/release** and guard deployment versions per policy rather than updating state by webhook receipt time.

### 7.3. PR Dashboard: Refresh Instead of Writing Stale State

```text
Event received: pullrequest:updated, PR #36
Event received: pullrequest:fulfilled, PR #36

Queue key: refresh-pr:repo-uuid:36

Worker:
  GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/36
  if found:
      UPSERT pr_state from current API response
  else:
      follow controlled handling for inaccessible/deleted PR
```

When the API returns current state `MERGED`, a delayed `pullrequest:updated` webhook arriving afterward must never revert the dashboard to `OPEN`. With multiple workers, use locking/CAS when writing the snapshot so a worker holding an older API response cannot overwrite a newer snapshot.

**Caution:** `pullrequest.updated_on` is helpful for diagnostics, yet may not guarantee **strict monotonicity** across all operations. For sensitive states, sync the latest snapshot and apply conditional checks on DB writes.

### 7.4. Branch Refs: Cross-Check Against Current HEAD Commit

For `repo:push` on `main`:

1. Read `change.new.target.hash` from the event.
2. Before creating a "build latest state" job, call REST/Git to read the **current HEAD of `main`**.
3. If HEAD differs from the event's commit, do not deploy the older revision as though it were latest; schedule a refresh/build for the new HEAD, or run a dedicated job if business rules require building every commit.
4. If `forced=true` or the ref was created/deleted, handle via dedicated policy; **never apply linear ancestry assumptions** across force-pushes.
5. Store the verified commit hash on the job and re-verify before irreversible deploy actions.

Reference endpoint examples:

```text
GET /2.0/repositories/{workspace}/{repo_slug}/refs/branches/main
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pr_id}
```

`GET` is a read query and does not modify the repository. At high volume (thousands of events), apply short caching, coalescing, and backoff to stay within Bitbucket API rate limits.

## 8. Preventing Duplicate Side Effects: Deploy and Notification Examples

### 8.1. One Merge Can Produce Two Signals

Suppose PR `#36` merges into `main`, advancing HEAD to commit `C`:

```text
pullrequest:fulfilled (PR #36) -----+
                                     +--> "Deploy production C" (if misconfigured: 2 jobs)
repo:push (main -> commit C) -------+
```

Two design options:

**Option A — One primary trigger:** only `repo:push` on `main` drives deploys; `pullrequest:fulfilled` only updates dashboards/notifications. Fits when production should update for every valid change to `main`, even outside PRs.

**Option B — Both request one logical job:** normalize to `deploy:<env>:<service>:<release-commit>`. The unique key ensures only one job exists for commit C, whether triggered by push or PR merge. Be sure to resolve the **exact commit on the destination branch**; a PR's `source.commit.hash` is not always the destination hash after squash/merge.

### 8.2. Deploys Must Enforce "No Version Regression"

A unique `deploy:prod:api-service:C` key alone is not enough: if job B finishes before job A, prod could still revert to A. You need:

- A dedicated queue or timed lock per **environment + service**.
- Each job carrying `releaseRevision` and **desired state** metadata.
- Before starting a deploy, verify the target commit/ref selected by current policy.
- If the platform supports **compare-and-swap / deployment generation**, update only if not superseded by a newer version.
- Upon deploy completion, record outcome, verify health checks, and prevent stale jobs from overriding newer versions.
- For intentional rollbacks, issue an **explicit authorized rollback command**; never let a retried old webhook act as an accidental rollback.

**Production safety cannot rely on idempotency keys alone**; it requires version ordering, approvals, environment gates, and recovery capability.

### 8.3. Sending Notifications: Distinguish Duplicates from Updates

"Notify PR created" is needed only once per `repoUUID + prID + created`. "Notify new comment" should key on `repoUUID + prID + commentID`, not just PR ID. "Summary of reviewer approvals" should **upsert the latest state** instead of sending an email on every webhook delivery.

| Task | Logical key | Policy |
| --- | --- | --- |
| Send new PR email | `pr-created:<repoUUID>:<prID>` | Once; allow controlled manual resend under a distinct key if needed. |
| Sync current PR | `refresh-pr:<repoUUID>:<prID>` | Coalesce multiple events and fetch latest state. |
| Notify new comment | `pr-comment:<repoUUID>:<prID>:<commentID>` | Once per comment. |
| Run commit unit tests | `unit-test:<repoUUID>:<commitHash>:<configVersion>` | Deduplicate within the same config version; allow intentional reruns. |
| Deploy a release | `deploy:<environment>:<service>:<releaseRevision>` | Deduplicate and apply version order guards. |

## 9. Retries, Backoff, DLQs, and Reconciliation

### 9.1. Classify Errors Before Retrying

| Error category | Example | Recommended behavior |
| --- | --- | --- |
| **Unauthenticated / bad schema** | Invalid HMAC, missing repository ID, malformed JSON | Reject request, execute **no** side effects; alert ops if needed. |
| **Receiver unable to persist inbox** | Database down | Return 5xx before durable write; sender can retry per policy. |
| **Downstream transient error** | CI API 503, flaky database/broker | After ACKing, worker retries internally with backoff/jitter without holding HTTP open. |
| **Unrecoverable by retry** | Missing permissions, deleted PR, incompatible payload | Mark FAILED/not-applicable and alert for human action. |
| **Uncertain downstream outcome** | Timeout after calling deploy/email API | Use idempotency key or query target state before retrying. |

`X-Attempt-Number` reflects **Bitbucket delivery attempts**, not the queue's internal `worker.attempts` counter. Both retry loops can run independently; logs must distinguish them.

### 9.2. Backoff and Dead-Letter Queues

An internal policy might look like:

```text
Worker attempt 1 -> transient error
Wait ~5s + jitter
Worker attempt 2 -> transient error
Wait ~30s + jitter
Worker attempt 3 -> transient error
Wait ~2m + jitter
...
Retry budget exhausted -> DLQ + human alert
```

These intervals are **receiver design examples only**, not a default retry schedule guaranteed by Bitbucket Cloud. Workers must cap concurrency, set clear timeouts, and avoid endless loops that overload CI, Jira, or deploy services.

The **DLQ** holds unprocessable events with redacted metadata, failure reason, attempt count, and manual replay capability **after fixing the bug**. Replays must still pass through idempotency, authorization, and stale-event guards.

### 9.3. Reconciliation: Handling Missed Events

Bitbucket Cloud may not emit a webhook when a payload is too large (Atlassian docs cite roughly **256 KB**) or when configuration/network issues occur. No deduplication system can invent an event that never arrived.

Example periodic task every 15 minutes:

1. Query recent open/merged PRs via the REST API within authorized scope.
2. Compare against the PR snapshots stored by the external service.
3. Enqueue `refresh-pr` jobs for discrepancies using the same keys/guards as the webhook path.
4. For `main`, compare live HEAD against the dashboard/CI recorded version.
5. Report repaired gaps while respecting API rate limits.

**Webhooks** provide fast reactions. **Reconciliation** guarantees eventual consistency when events are lost; both share the same idempotent update logic.

## 10. Security and Data Integrity Controls

An idempotent receiver without authentication still allows outsiders to submit forged payloads to lock legitimate jobs or trigger unauthorized deployments. Therefore:

- **Enforce HMAC verification** for Bitbucket Cloud using raw bodies and high-entropy secrets with timing-safe comparison. Currently Bitbucket commonly signs with SHA-256 in `X-Hub-Signature`; algorithms can evolve, so use an allowed hash list and validate format.
- Keep **TLS certificate verification** enabled when Bitbucket calls the HTTPS endpoint; never embed tokens in URLs.
- Isolate secrets per hook/tenant across multiple workspaces; never trust `repository.full_name` from unverified requests.
- Minimize stored payload retention, encrypt logs per org policy, and set retention windows; commit messages and PR descriptions can contain sensitive data.
- Validate inputs and never interpolate `branch`, `commit message`, or PR title straight into shell/SQL/outbound service URLs.
- Never authorize a deploy solely from a branch name inside a webhook; also verify permissions, branch restrictions, and merge checks/CI status per policy.
- Use least-privilege tokens for REST API/CI calls; never grant workspace Admin merely to update a dashboard.
- Monitor abuse signals: anomalous delivery spikes, signature mismatches, sudden retry surges, and unusual business-key collisions.

**HMAC verifies request origin and integrity**, not complete replay immunity: a valid captured request replayed later still carries a valid signature. Replay defense requires deduplication, reasonable acceptance windows, live-state policy checks, and bounded side effects.

## 11. Observing and Tracing Deliveries in Bitbucket

In Bitbucket Cloud, open **Repository → Repository settings → Webhooks → View requests**. If history is not enabled, select **Enable history**; Bitbucket records **new requests from that point onward**, without backfilling older logs. In Request logs, select **View details** to inspect events, request/response headers, HTTP statuses, attempts, `TIMEOUT`, or `NETWORK ERROR`.

**Operational indicators to track:**

| Metric / log | Question answered |
| --- | --- |
| `hook_uuid`, `request_uuid`, `attempt_number`, `event_key` | Which hook emitted this delivery and how many attempts occurred? |
| `repository_uuid`, `pr_id/ref/hash` | Which entity does the task affect? |
| `business_key`, `job_key` | Did one event or two different events request the same side effect? |
| `inbox_inserted` vs `duplicate_skipped` | Is DB deduplication working? |
| `job_state`, `worker_attempts`, `downstream_request_id` | Did the task succeed, retry, or get stuck? |
| `stale_event_skipped`, `desired_version` | Were stale events dropped in time? |
| `dlq_count`, `queue_lag`, `reconcile_repairs` | Is the system falling out of sync or accumulating failures? |

Never dump full payloads from private repositories into public logging services. When filing Atlassian support tickets, share only IDs and logs redacted of sensitive data per policy.

## 12. Common Design Bugs and Fixes

| Symptom | Common cause | Fix |
| --- | --- | --- |
| One push runs CI twice | Sender retry, or receiver launched job before recording receipt. | Unique `repo+commit+pipelineKind` key in DB, enqueue inside transaction. |
| One merge triggers two deployments | `repo:push` and `pullrequest:fulfilled` both trigger deploys. | Single primary trigger or unique `env+service+releaseRevision`. |
| Dashboard shows PR as OPEN after it was MERGED | Older `pullrequest:updated` finished after `fulfilled`. | Refresh current PR via API; use lock/CAS on upsert. |
| Dashboard displays stale branch HEAD | Job A finished after job B. | Read latest HEAD and check version before committing state. |
| Branch deletion event throws null error | `push.changes[].new` is null. | Check `created/closed/new/old` and ref type before reading target. |
| Deduplication fails when scaling receiver | Per-instance in-memory `Set`. | Shared durable store with unique constraints. |
| Events redelivered after restart run twice | Job ID/outcome not durably stored. | Transactional inbox/outbox and downstream idempotency. |
| Email sent twice after timeout | Provider sent email, but receiver crashed before marking SUCCEEDED. | Use provider idempotency key if available; else verify state and document residual risk. |
| Retries overwhelm the system | Transient vs. permanent errors not separated. | Backoff+jitter, attempt budget, and DLQ. |
| Event persisted but nobody processes it | Queue/worker stopped or outbox undispatched. | Queue lag metrics, outbox dispatcher health, alerts/safe restarts. |
| Returned 2xx then lost event | ACKed before durable queue/DB commit. | Return success only after durable persistence. |
| Bitbucket lacks request log for older event | History was not enabled at event time. | Enable history for future deliveries; reconcile state via API. |
| Large payload never reaches receiver | Exceeded 256 KB payload limit or network failure. | Check Atlassian request logs, trim dependencies on payload, use reconciliation API. |
| Different duplicate request IDs cause double deploy | Deduplicated solely by `X-Request-UUID`. | Add **business key** deduplication tied to the side effect. |
| Valid HMAC payload triggers unauthorized action | Failed to verify repository/branch/role/policy. | Authenticate + allowlist + verify source state and permissions before running. |

## 13. Hands-On Practice: Three Bugs, One Safe Workflow

**Context:** A team has private repository `nhom-san-pham/api-service-lab` with `main` protected. A test endpoint receives `repo:push`, `pullrequest:updated`, and `pullrequest:fulfilled`. Receiver duties are updating a dashboard and requesting authorized CI/deploys. No changes to production branches are needed for this exercise.

### Part A — Analyzing Duplicate Deliveries

Suppose the receiver gets:

```text
Delivery A: X-Event-Key=repo:push
            X-Request-UUID=req-001
            X-Attempt-Number=1
            main -> commit bbbb222
            HTTP response=500 (DB already wrote inbox and job)

Delivery A resent (simulated):
            X-Event-Key=repo:push
            X-Attempt-Number=2
            main -> commit bbbb222

Concurrently, another worker also tries to create a build job for bbbb222.
```

**Task:** Choose a `business_key` so only one `ci-unit-test` job exists for commit `bbbb222`. Propose a SQL transaction using a unique constraint. Explain why `SELECT` followed by `INSERT` without a unique constraint fails (two workers can read "not found" concurrently).

**Sample answer:** `unit-test:repo-uuid:bbbb222:config-v1`, using `INSERT ... ON CONFLICT DO NOTHING` or equivalent atomic operation; return HTTP 2xx for duplicates already durably accepted.

### Part B — Handling Out-of-Order Events

```text
10:00:00 A: main -> bbbb222
10:00:02 B: main -> cccc333
10:00:04 Worker B updates "main=cccc333"
10:00:07 Worker A tries to update "main=bbbb222"
```

**Task:** Design logic preventing A from regressing the dashboard version. Explain why **string comparison of hashes** is invalid; describe querying the live branch and upserting with lock/CAS. Describe how to handle an authorized force-push back to an older commit: query actual live state rather than permanently rejecting "old" hashes.

**Sample answer:** When worker A reaches the write step, it queries `main`'s current HEAD `cccc333` and sees target `bbbb222` is no longer the desired state; instead of writing A, it discards the stale job and schedules a refresh from HEAD. Under multiple workers, use a guard so a worker holding an older snapshot cannot overwrite B's newer result.

### Part C — Preventing Duplicate Deploys on Merge

```text
Event 1: pullrequest:fulfilled, PR #36, main -> commit dddd444
Event 2: repo:push, main -> commit dddd444
```

**Task:** Pick **one** of two strategies:

1. Only `repo:push` on `main` triggers deployments; `pullrequest:fulfilled` only updates the dashboard.
2. Both enqueue `deploy:prod:api-service:dddd444`; the DB prevents duplicates and the deploy worker enforces version ordering.

Explain how to key the task, which fields to verify before deploying, and what to do if the same payload arrives again after deployment already succeeded.

**Sample answer:** With strategy 2, both events map to the same `job_key`. The unique constraint creates only one job. Subsequent retries see `SUCCEEDED` and skip deploying again; if unfinished, wait/resume under the lease instead of creating a new job. Before deploying, still verify destination branch state and deployment permissions.

### Part D — Verifying in a Test Environment

1. Use **team-approved simulated payloads**; never put production secrets in examples.
2. Build a webhook simulator that sends duplicates, reverses delivery order, and injects a 500 on the first attempt.
3. Observe `inbox`, `integration_jobs`, queue, and dashboard across each case.
4. Have two workers concurrently process the same `business_key` and verify only one record wins via the unique constraint.
5. Kill a worker after executing downstream work but before writing `SUCCEEDED`; verify recovery does not run destructive tasks twice.
6. Test an event with an invalid HMAC signature and confirm it is neither accepted nor creates side effects.
7. Drop an event and run reconciliation to converge on the right final state.

### Passing Criteria

| Criterion | Required evidence |
| --- | --- |
| Duplicate deliveries | No second business job added for the same key. |
| Concurrent workers | Unique constraint/transaction prevents race duplicates. |
| Out-of-order events | Final snapshot is not overwritten by stale events. |
| Push + PR merge | Does not deploy the same revision twice unintentionally. |
| Downstream timeout/crash | Safe retry or ambiguous-state check/reconciliation before re-calling. |
| Invalid HMAC | Nothing written to inbox/jobs and no side effects executed. |
| Lost delivery | Reconciliation backfills missing state. |
| Audit | Traceable event, job, commit/PR, and outcome without exposing secrets. |

## 14. Self-Check Questions

1. Why can a single user action in Bitbucket result in an event reaching the receiver multiple times?
2. How do `X-Request-UUID`, `X-Attempt-Number`, and a business key differ?
3. Why can merging a PR produce two signals pointing toward the same deployment task?
4. Why are in-memory state or `SELECT` then `INSERT` insufficient for deduplication across multiple receivers?
5. Why can returning HTTP 2xx before writing to a durable queue lose events?
6. If a worker sends an email and crashes before marking DONE, what happens on retry?
7. Can Git commit hashes be used as monotonically increasing version numbers?
8. When PR dashboard updates arrive out of order, where should you query the source of truth?
9. When a branch is force-pushed, which ancestry assumptions may no longer hold?
10. How do Bitbucket's 5xx retries differ from internal worker retries?
11. What failure modes do DLQs and reconciliation solve that deduplication cannot?
12. Does a valid HMAC guarantee the request is authorized to deploy to production?

## 15. Completion Checklist

- [ ] I can distinguish delivery retries, duplicate business actions, and out-of-order processing.
- [ ] I understand `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, and `X-Attempt-Number`.
- [ ] I can construct appropriate deduplication keys for repositories, commits, PRs, and task types.
- [ ] I know to use unique constraints/transactions in an inbox instead of an in-memory `Set`.
- [ ] I understand why events must be persisted durably before returning HTTP 2xx.
- [ ] I know workers need their own idempotency for downstream side effects.
- [ ] I can design coalesced PR refreshes and live Git branch HEAD guards.
- [ ] I never treat hashes or attempt numbers as timestamps or numeric versions.
- [ ] I distinguish primary deployment triggers from dashboard-only update events.
- [ ] I understand retry backoff, DLQs, ID-correlated logging, and API reconciliation.
- [ ] I verify HMAC, repository/branch allowlists, and permissions before every sensitive action.
- [ ] I can test duplicates, out-of-order events, concurrent workers, crashes, and dropped deliveries in a test environment.

**Conclusion:** Reliable webhook processing does not mean "receive an HTTP POST and run a command." Sound design requires **source authentication**, **durable persistence**, **business-intent deduplication**, **stale-overwrite protection**, and **reconciliation for dropped events**. Only then can webhooks safely coordinate with Bitbucket Pipelines, PR/code reviews, merge checks, webhook receivers, runners, and your team's release pipeline.

## Official References

- [Manage webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Event payloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [Troubleshoot webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/)
- [Bitbucket Cloud REST API: Pull requests — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Bitbucket Cloud REST API: Refs — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-refs/)
- [Bitbucket Cloud REST API: Webhooks — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
