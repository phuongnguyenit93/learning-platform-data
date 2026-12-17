# Fast Ingestion and Processing Long-Running Tasks in a Bitbucket Cloud Webhook Receiver

When a developer pushes a commit or a pull request (PR) is merged on **Bitbucket Cloud**, a webhook can send an HTTP notification to an external system: a CI server, notification service, Jira sync service, reporting engine, or release pipeline. The key point is that **a webhook announces an event, not an invitation to execute the entire job synchronously inside the HTTP connection**.

If the webhook endpoint runs tests, builds a release, or makes numerous API calls before returning a response, Bitbucket may **time out**, record an error, and retry delivery. An event can end up processed twice, notifications can arrive late, or deliveries can fail altogether. A reliable design **ingests and authenticates quickly, persists the event durably, responds in a short window, and hands off long tasks to an asynchronous worker**.

This lesson belongs to the **Webhook** chapter of the **COLLABORATION_BITBUCKET** module. The topic ties into collaboration across workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, runners, and change/release workflow security. The focus here is the **webhook receiver** (receiver/consumer), not replacing Bitbucket Pipelines or providing full setup instructions for a specific queue platform.

> **Context:** The limits and headers described here apply to **Bitbucket Cloud** per Atlassian documentation at the time of writing; Bitbucket Data Center has its own mechanisms, event keys, and configuration. Repository names, URLs, secrets, timestamps, and commit hashes below are illustrative examples. Never run samples directly in production without proper persistence, monitoring, and security controls.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a webhook endpoint must **respond quickly** instead of waiting for long jobs to finish.
2. Read the `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number`, and `X-Hub-Signature` headers.
3. Design the flow **verify signature → durably persist event → return 2xx → process via queue/worker**.
4. Distinguish **request received**, **enqueued**, **executed successfully**, and **business task completed**.
5. Prevent duplicate processing via **idempotency**, even when webhooks or workers are retried.
6. Configure retry/backoff, dead-letter queues (DLQs), monitoring, and recovery mechanisms when events fail.
7. Avoid security flaws such as skipping HMAC, logging tokens, executing payload content as commands, or accepting events from unverified sources.
8. Test scenarios involving timeouts, duplicate deliveries of the same event, queue outages, and out-of-order events.

## 2. How Do Webhooks Work?

In Bitbucket Cloud, a webhook consists of an **event source (repository/workspace depending on subscription type)**, a set of **events**, and a receiving **endpoint URL**. When a matching event occurs, Bitbucket sends an **HTTP POST containing JSON** to the configured URL.

| Example event key | When it occurs | Typical receiver task |
| --- | --- | --- |
| `repo:push` | Changes are pushed to the repository. | Sync search indexes, request external CI commit checks, send notifications. |
| `pullrequest:created` | A PR is created. | Register PR tracking, notify reviewers per workflow. |
| `pullrequest:updated` | PR content/state updates per corresponding event. | Refresh review data or integration metadata. |
| `pullrequest:fulfilled` | A PR is merged. | Request release notes update or deployment checks. |
| `repo:commit_status_updated` | Build/commit status is updated. | Sync status to an external dashboard. |

A webhook does not grant Git permissions, merge PRs, or replace merge checks. If `pullrequest:fulfilled` triggers a release step, **the worker must still verify policy, repository, destination branch, and deployment permissions** before changing live environments.

### Important Headers

| Header | Content | Receiver usage |
| --- | --- | --- |
| `X-Event-Key` | Event type, e.g., `repo:push`. | Route to the proper handler; accept only allowed events. |
| `X-Hook-UUID` | Identifier of the emitting webhook. | Identify subscription source, partition config, and monitor. |
| `X-Request-UUID` | UUID of the incoming request. | Support delivery tracing and ingress deduplication **when stable for the scenario**. |
| `X-Attempt-Number` | Bitbucket's delivery attempt number for the payload. | Log retries and investigate repeated deliveries. |
| `X-Hub-Signature` | HMAC of the **raw HTTP body** when the webhook has a secret configured. | Verify sender and data integrity with a securely stored secret. |

**Note:** `X-Hub-Signature` is sent only when the webhook has a **secret**. Current values follow `sha256=<hex-digest>`; merely seeing the header does not constitute successful authentication. Specific event keys, headers, and JSON fields are documented in [Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/).

## 3. Why Not Process Long Tasks Directly Inside the HTTP Request?

According to Atlassian's webhook troubleshooting documentation, if **Bitbucket does not receive a response within roughly 10 seconds**, the request times out. When a receiver returns HTTP **5xx**, Bitbucket may automatically retry **up to two more times**. A single event can have multiple attempts, visible in Request logs and `X-Attempt-Number`.

Consider this scenario:

```text
0s     Bitbucket sends repo:push to /webhooks/bitbucket
1s     Receiver begins cloning the repository
5s     Receiver begins running unit tests
10s    Bitbucket still has no HTTP response → records timeout
35s    Tests finish; receiver attempts to return 200
?      A retry may trigger CI to run a second time
```

Here, the program may have **executed the work**, yet Bitbucket has **no proof of successful receipt**. Never rely on assumptions like "every webhook arrives exactly once" or "returning 200 eventually is good enough."

### What Should and Should Not Run Inside the Request

| Safe to run fast inside the receiver | Move to a worker or downstream system |
| --- | --- |
| Validate HTTP method and Content-Type. | Clone/fetch large repositories. |
| Enforce request size limits. | Run unit, integration, or E2E test suites. |
| Verify `X-Hub-Signature` over the raw body. | Build containers, packages, or artifacts. |
| Read event key and source identifiers. | Multi-minute static analysis/security scans. |
| Validate JSON and minimal required fields. | Generate release notes, sync thousands of issues. |
| Persist event to a **durable inbox/queue**. | Deploy, update external systems, send bulk notifications. |
| Return `202 Accepted` once persisted for processing. | Retry external APIs repeatedly, wait for subsequent webhooks. |

An internal team target might be **responding within 1–2 seconds under normal conditions** to leave headroom beneath the 10-second cap, though that is a **team-chosen operational SLO**, not a guarantee from Bitbucket.

## 4. Recommended Architecture: Ingest Fast, Process Later

```mermaid
flowchart TD
    A["Bitbucket Cloud\nWebhook POST"] --> B["HTTPS endpoint / receiver"]
    B --> C{"Verify HMAC, size, event?"}
    C -->|"Invalid"| D["401 / 400 / 413\nDo not process"]
    C -->|"Valid"| E["Persist durably: inbox + outbox / durable queue"]
    E -->|"Persisted or duplicate exists"| F["202 Accepted\nFast response"]
    E -->|"Cannot persist"| G["503 Service Unavailable\nDo not pretend received"]
    E --> H["Worker picks up job"]
    H --> I{"Task succeeded?"}
    I -->|"Yes"| J["Record result + mark DONE"]
    I -->|"Transient error"| K["Retry with backoff"]
    K --> H
    I -->|"Unrecoverable error"| L["DLQ / await intervention"]
```

### Step by Step

1. **Receive:** The HTTPS endpoint receives POST and reads only necessary data and metadata.
2. **Authenticate:** Verify HMAC from the **raw request body** before trusting the payload. Ensure the secret matches the webhook.
3. **Validate:** Confirm the event key is in the allowlist, check JSON structure, size, and repository/branch within integration scope.
4. **Persist:** Write the event to a **database inbox** or **durable message queue**. When using inbox + outbox, a single transaction ensures the received event **and job dispatch intent** are saved atomically.
5. **Acknowledge:** Quickly return `202 Accepted` or an appropriate 2xx code **only after data is durably persisted**.
6. **Consume:** An independent worker reads the job, fetches fresh info from Bitbucket if needed, and executes the long task.
7. **Finalize:** Record `DONE`/error state, metrics, and logs; retry or move to DLQ per policy.

**Core principle:** The HTTP response indicates **ingestion**, not completion of the work. If the receiver returns 2xx before data reaches durable storage, a crash immediately afterward can **permanently lose the event** while Bitbucket marks it accepted.

## 5. Choosing the Right HTTP Response Code per Scenario

| Scenario | Example response | Meaning at receiver |
| --- | --- | --- |
| Valid HMAC, allowed event, persisted to inbox/queue | `202 Accepted` | Accepted for asynchronous processing; does not assert job completion. |
| Same event already in inbox and still valid | `200 OK` or `202 Accepted` | Confirms prior receipt; **does not** create a duplicate job. |
| Valid signature, but event outside processing scope | `204 No Content` | Intentionally ignored after authentication/policy checks. |
| Missing or invalid signature on a secret-protected endpoint | `401 Unauthorized` / `403 Forbidden` | Untrusted request; not stored as a job. |
| Malformed JSON or required headers | `400 Bad Request` | Invalid request; log minimally for investigation. |
| Payload exceeds receiver limit | `413 Content Too Large` | Refuse to parse/store oversized data; monitor source limits. |
| Database/queue unable to persist durably | `503 Service Unavailable` | Do not confirm success; allow recovery mechanisms. |

Atlassian explicitly documents **retries for HTTP 500–599** (up to two additional attempts). **Do not assume** all HTTP 4xx, 429, timeouts, or network errors are retried the same way; for critical data, add monitoring and reconciliation against the Bitbucket API.

### Note on Payload Size Limits

Atlassian notes a **256 KB maximum webhook payload**; larger payloads may **fail to trigger the webhook without a clear error**. Raising the limit in the receiving app **will not recover events that Bitbucket never sent**. For pushes with many changes, store IDs/refs/commits and fetch extra details via REST API as needed rather than expecting payloads to hold full history.

## 6. Authenticating Requests Before Enqueuing

A webhook should have a sufficiently random **Secret** stored in the receiving system's secret manager. Bitbucket then sends the `X-Hub-Signature` header containing an HMAC over the **exact HTTP body**. The receiver:

1. Reads the body as **raw bytes** without parsing and re-stringifying JSON before computing the signature.
2. Reads the algorithm prefix (currently `sha256` per Atlassian docs).
3. Computes the HMAC with the webhook's secret and compares using **constant-time comparison**.
4. Only after verification passes does it parse the payload for business logic.
5. Also verifies `X-Hook-UUID`, repository, event key, and branch are within permitted scope.

### TypeScript/Express Illustration of the Ingestion Tier

The snippet below illustrates the **order of operations**. `durableInbox.persistAndScheduleOnce` is an **interface to be implemented with your database/queue**; the code is not a copy-paste runnable application.

```ts
import express from "express";
import { createHmac, timingSafeEqual } from "node:crypto";

const app = express();
const secret = process.env.BITBUCKET_WEBHOOK_SECRET;
if (!secret) {
  throw new Error("Missing BITBUCKET_WEBHOOK_SECRET");
}

const allowedEvents = new Set(["repo:push", "pullrequest:fulfilled"]);

// Use raw body only on the webhook route to preserve exact bytes for HMAC.
app.post("/hooks/bitbucket", express.raw({
  type: "application/json",
  limit: "256kb",
}), async (req, res) => {
  if (!Buffer.isBuffer(req.body)) {
    return res.sendStatus(415);
  }

  const signature = req.header("X-Hub-Signature") ?? "";
  const match = /^sha256=([a-f0-9]{64})$/i.exec(signature);
  if (!match) {
    return res.sendStatus(401);
  }

  const calculated = createHmac("sha256", secret)
    .update(req.body)
    .digest();
  const received = Buffer.from(match[1], "hex");
  if (
    received.length !== calculated.length ||
    !timingSafeEqual(received, calculated)
  ) {
    return res.sendStatus(401);
  }

  const eventKey = req.header("X-Event-Key");
  const hookId = req.header("X-Hook-UUID");
  const requestId = req.header("X-Request-UUID");
  if (!eventKey || !hookId || !requestId) {
    return res.sendStatus(400);
  }
  if (!allowedEvents.has(eventKey)) {
    return res.sendStatus(204);
  }

  let payload: unknown;
  try {
    payload = JSON.parse(req.body.toString("utf8"));
  } catch {
    return res.sendStatus(400);
  }

  try {
    // Example interface to implement:
    // - validate permitted repository/branch;
    // - write inbox + outbox in a durable transaction;
    // - enforce a unique constraint on deliveryKey;
    // - do not create a new job if the same delivery was already recorded.
    await durableInbox.persistAndScheduleOnce({
      deliveryKey: hookId + ":" + requestId,
      hookId,
      requestId,
      eventKey,
      payload,
    });
    return res.status(202).json({ accepted: true });
  } catch {
    // Log operational error with sensitive fields redacted; do not log full body.
    return res.sendStatus(503);
  }
});
```

**Items to complete before production:** implementing `durableInbox`, payload typing and schema validation, write timeouts, logging/metrics, middleware error handling, TLS, overload protection, secret rotation, and per-webhook repository permission checks. When supporting multiple webhook secrets, select the secret **from a server-side list of trusted configured hook IDs**, trusting `X-Hook-UUID` only after the corresponding HMAC validates.

**Never write** `JSON.stringify(req.body)` before HMAC: whitespace, key order, or Unicode can alter the signature. **Never use `===` to compare signatures** in timing-sensitive code. Avoid printing raw payloads or secrets into CI logs.

## 7. Why Persist Durably Before Responding?

Suppose a server uses an in-memory array:

```ts
const pendingJobs: unknown[] = [];
pendingJobs.push(event);
res.sendStatus(202);
```

If the process restarts right after responding, the array vanishes and the job is lost. HTTP 202 then merely meant "placed into RAM", not "safely received".

**Common solutions:**

| Mechanism | How it guarantees durability | Notes |
| --- | --- | --- |
| **Durable queue** (persistent queue service) | Confirm write succeeded before ACKing webhook. | Configure durability, queue ACKs, and retention; do not confuse calling publish with confirmed publish. |
| **Database inbox** | Insert event into DB with a unique key; worker polls/claims work. | Requires transactions, indexes, claim/lease logic, cleanup, and preventing two workers from running duplicates. |
| **Transactional outbox** | Write inbox and job dispatch intent in the **same DB transaction**; independent publisher pushes to queue. | Outbox publisher can deliver twice; workers still need idempotency. |
| **In-memory queue** | Fast operations, but data is lost on process death. | Suitable only for experiments; insufficient for recoverable release workflows. |

### Minimal Inbox Table Model

```text
webhook_inbox(
  delivery_key UNIQUE,
  hook_id,
  request_id,
  event_key,
  received_at,
  status,         -- RECEIVED / PROCESSING / DONE / FAILED
  attempt_count,
  next_attempt_at,
  payload_ref,    -- securely stored data or reference to object store
  last_error_code
)
```

This is a **conceptual model**, not DDL ready for every database. For high volume, add indexes for fetching pending jobs, lease/visibility timeouts, retention policies, and appropriate audit columns.

### Data Consistency Rules

- **Insert and job creation must be consistent**: avoid inserting a record while never publishing the job to the queue.
- **Return 202 only after commit/publish confirmation**.
- If insert reports "already exists" on the unique key, return 2xx **without launching another job**.
- If storage fails, return 5xx; never fall back to running long tasks synchronously inside the HTTP request as a "workaround."
- Purge old records per retention policy while keeping required audit logs.

## 8. Deduplication (Idempotency) in Both Receiver and Worker

Webhooks can arrive repeatedly when Bitbucket retries or a 2xx response is lost on the network. Queues and workers can also redeliver jobs after crashes or lost ACKs. Design the system for **one business effect per change**, never assuming every request executes once.

### Two Deduplication Layers

1. **Delivery-level deduplication** at the receiver: store the `X-Hook-UUID + X-Request-UUID` pair (or an empirically verified delivery identifier). This identifies **the same request** resent; never assume every retry preserves identical UUIDs without checking the contract and logs of your active setup.
2. **Business-level idempotency** in the worker: key by **target entity and intended effect**. For example, running tests for `repository UUID + commit SHA + test-suite` should produce **one** pipeline/build or idempotent build request even across multiple distinct deliveries.

| Task | Illustrative business key | Effect to protect |
| --- | --- | --- |
| Index commit for search | `repo_uuid:commit_sha:index:v1` | Prevent duplicate index records. |
| Run specific test suite on commit | `repo_uuid:commit_sha:test-suite:v1` | Prevent unintended duplicate equivalent builds. |
| Send PR merged notification | `repo_uuid:pr_id:merge_commit:notify:v1` | Avoid sending the same merge notice multiple times. |
| Sync PR state | `repo_uuid:pr_id:desired_state` plus version | Prevent stale events from overwriting newer state. |

Worker example (pseudocode):

```text
job = claim_next_job_with_lease()
business_key = derive_key(job.event, job.payload)

if business_effect_is_completed(business_key):
    mark_job_done(job)
    return

try:
    reserve_effect_atomically(business_key)
    execute_external_operation_with_idempotency_key(business_key)
    mark_effect_completed_and_job_done()
except temporary_error:
    schedule_retry_with_backoff()
except permanent_error:
    send_to_dlq_with_reason()
```

**Limitation:** If the external API call succeeds and the worker crashes **before marking DONE**, the worker may call again. Pass an idempotency key to the target API if supported, or query external state to confirm whether the effect already occurred before repeating. A unique key in the inbox table alone **does not guarantee exactly-once side effects**.

## 9. Retrying Long Tasks, Backoff, and Dead-Letter Queues

Distinguish **Bitbucket HTTP delivery retries** from **worker task retries**; they are separate mechanisms:

| Mechanism | Triggered by | When | Where controlled |
| --- | --- | --- | --- |
| **Webhook redelivery** | Bitbucket Cloud | E.g., receiver returns HTTP 5xx; Atlassian docs note up to two additional attempts. | Largely managed by Bitbucket; inspect Request logs. |
| **Queue redelivery** | Queue system | Worker crash, lease/visibility timeout, missing job ACK. | Queue/consumer configuration. |
| **Business retry** | Worker/job scheduler | External API transient error, timeout, or throttling. | Backoff, retry limit, and policy set by the team. |
| **Reconciliation/replay** | Ops job | Potentially dropped events, oversized payloads, extended outages. | Reconciliation schedule and source API; must avoid duplicate effects. |

### Worker Retry Recommendations

- **Transient errors:** HTTP 503, flaky networks, overloaded downstream services → retry with **exponential backoff + jitter**, capping total attempts.
- **Errors requiring human action:** deleted PR, revoked access, invalid schema → move to DLQ or clear error state without infinite retries.
- **Timeouts calling external systems:** outcome may be **ambiguous**; query state or use an idempotency key before retrying.
- **Rate limits:** honor `Retry-After` if supported by the target system and throttle per workspace/repository.

An **illustrative** retry schedule: initial try, then ~5 seconds, 20 seconds, 1 minute, and 5 minutes with jitter. These intervals are **chosen by the receiving system**, not Bitbucket's fixed retry schedule.

### When to Use a DLQ?

The DLQ holds jobs that exceeded retry limits or hit errors requiring investigation. Each record should capture enough **event identifier, reason code, attempt count, timestamp, and related repository/PR/commit** without leaking secrets or unnecessary sensitive payloads. Provide a DLQ dashboard/alerts, a safe replay procedure, and a data retention period.

**Never treat DLQ placement as "business complete".** The webhook endpoint may have returned 202 successfully while background work still failed. Monitor these two states separately.

## 10. Event Ordering and Latest State

Webhooks notify of changes over time; **never build workers assuming all events always arrive in order or exactly once**.

Example:

```text
10:00  PR #42 updates source head from A to B
10:01  PR #42 updates source head from B to C
10:02  Worker processes event containing C and updates dashboard
10:03  Older event containing B is processed
```

If the worker blindly overwrites state with the latest processed payload, the dashboard can **regress from C back to B**.

### Designing Against Out-of-Order Overwrites

- When **current state** is needed, query the **Bitbucket REST API** by repository/PR ID during worker execution rather than trusting an older payload as final truth.
- When a reliable version/sequence exists, perform conditional updates **accepting only newer versions**.
- For push events, use repository + branch/ref + target commit SHA to distinguish updates and verify current ref HEAD before releasing.
- For irreversible side effects (such as deploys), re-verify **intended commit, branch, review state, and policy** at execution time.
- Consider locking/serializing per **repository/PR** when sequential processing is truly needed; idempotency is still required because locks do not prevent duplicate deliveries.

## 11. Securing the Receiver and Queue

### Signatures and Connectivity

- Use **HTTPS** with a valid certificate. Never disable certificate verification just to make webhooks "work."
- Configure a sufficiently random webhook **Secret**, store it in a secret manager, rotate it per procedure, and update both ends in sync.
- Verify **`X-Hub-Signature` using raw bytes** and constant-time comparison.
- Never trust `X-Event-Key`, repo name, or actor details before the signature validates.
- An IP allowlist using Atlassian's published IP ranges can serve as an added layer; **it does not replace HMAC signatures**, because IPs/proxies can change.

### Restricting Work Scope

- Handle only subscribed events; never execute code, URLs, or shell commands derived from JSON payloads.
- Verify exact workspace/repository/branch inside the receiving system; webhooks from other repositories must never manipulate production resources.
- Queue workers should use **least-privilege** service credentials, separating Git read rights from deploy/release rights where possible.
- Enforce body size limits, rate limits, internal timeouts, and overload protection.
- Prevent leaks via logs: never print `Authorization`, `X-Hub-Signature`, secrets, raw payloads containing user data, or sensitive URLs.
- Apply least-privilege retention and access controls to inbox/DLQ tables.

### Replay Attacks and Valid Signatures

A signed payload can be replayed if someone captures a valid copy. **HMAC proves integrity and origin of signing, not protection against replay**. Deduplication, live object state verification, and restricting dangerous operations are essential. Do not invent mandatory timestamp checks unless the payload/header contract provides a guaranteed timestamp field; verify the data contract first.

## 12. Monitoring Both HTTP Ingestion and Worker Processing

A reliable webhook dashboard needs **two metric groups**, because returning 202 does not prove job completion.

| Area | Suggested metric/signal | Why it helps |
| --- | --- | --- |
| **Ingress** | Request count by `X-Event-Key` and hook UUID | Shows which events arrive and from which hooks. |
| **Ingress** | HTTP `2xx/4xx/5xx`, timeouts, request duration p50/p95/p99 | Detects slow ingestion, signature/format errors, or overloaded storage. |
| **Ingress** | Duplicate deliveries; `X-Attempt-Number` > 1 | Reveals retries and repeated deliveries. |
| **Durable store** | Inbox insert errors, transaction latency, outbox backlog | Confirms whether the receiver is actually persisting reliably. |
| **Workers** | Queue depth, oldest job age, processing duration, attempts | Detects backlogs, slow workers, or stuck jobs. |
| **Workers** | DONE/FAILED/DLQ counts by task type | Measures business processing health. |
| **Business** | Time from PR merge to downstream system update | Measures user-facing end-to-end latency. |
| **Reconciliation** | Count of events/entities diverging from Bitbucket | Surfaces events dropped during extended failures. |

### Correlation IDs and Structured Logs

Include `hook_id`, `request_id`, `event_key`, `repository_uuid`, `pr_id`/ref/commit as relevant, `job_id`, and a system-generated `trace_id` in logs. Never use predictable payload strings as proof of authenticity; rely on HMAC and access controls.

Example sanitized log:

```json
{
  "level": "info",
  "event_key": "pullrequest:fulfilled",
  "repository_uuid": "{repo-example}",
  "request_id": "{request-example}",
  "job_id": "job-42",
  "stage": "enqueued",
  "http_status": 202,
  "duration_ms": 34
}
```

**Practical alerts:** sharp spikes in `5xx`, ingress p95 approaching 10 seconds, steadily growing queue depth, aging unprocessed jobs, or new DLQ entries all warrant investigation. Specific thresholds must fit the receiving system's traffic and SLA.

## 13. Viewing Request Logs and Diagnosing Failed Webhooks

Bitbucket Cloud provides request history once enabled in the webhook settings:

1. Open the repository with the webhook → **Repository settings → Webhooks**.
2. Select the webhook to inspect and open **View requests**.
3. If not enabled, click **Enable history**. Only new requests after enabling are recorded per Atlassian docs.
4. Inspect timestamps, events, HTTP status, `TIMEOUT`, or `NETWORK ERROR`.
5. Click **View details** to inspect attempts, request/response headers, and body excerpts (mindful of sensitive data).
6. Match `X-Request-UUID` and `X-Attempt-Number` against ingress logs, then locate `job_id` in the queue/worker.

### Troubleshooting Matrix

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `TIMEOUT` after waiting | Receiver runs long tasks before ACKing, slow DB, or network lag. | Separate queue/worker, bound write latency, return 202 after commit. |
| HTTP `500/503` | Receiver crash or durable store unavailable. | Inspect logs/storage health, check attempts, reconcile and replay safely. |
| HTTP `401/403` | Secret out of sync, bad HMAC, proxy altering body, or bad auth config. | Verify raw body, algorithm prefix, secret rotation, and middleware. |
| HTTP `400` | Invalid JSON/required schema or wrong Content-Type handling. | Check event type, parse raw bytes, update parser/schema safely. |
| HTTP `413` | Receiver limit set too low or large body. | Verify limits and payload size; remember Cloud's payload cap. |
| No request log after push | History not enabled, event not subscribed, webhook inactive, oversized payload, or network. | Check subscription, Active, 256 KB limit, and history for new requests. |
| Bitbucket shows HTTP 202 but task didn't run | ACKed without publishing job, outbox backlog, or worker down. | Check inbox/outbox, queue, leases, and DLQ; avoid ACKing before persisting. |
| One push triggers two builds | Webhook redelivery, queue redelivery, or two subscriptions on same event. | Check headers, unique keys, source subscriptions, and worker idempotency. |
| Newer job processed before older job | Queue parallelism or out-of-order arrival. | Fetch latest state, check version/ref, and lock per entity if needed. |
| Worker keeps retrying same error | Permanent error misclassified as transient. | Cap attempts, classify errors, move to DLQ, and alert. |

### Lesson from Provider Limits

Atlassian notes payloads exceeding **256 KB may prevent the webhook from firing**. Thus even a durable ingestion architecture cannot guarantee every upstream event arrives. For critical integrations (such as syncing release states), design a **periodic reconciliation job checking PRs/commits/builds via the Bitbucket API** to detect gaps and schedule idempotent reprocessing.

## 14. Controlled Practice Lab

**Scenario:** A team has sandbox repository `acme-dev/orders-api-sandbox`. When a PR is merged into the integration branch, the receiver creates a job to update a dashboard and send notifications. Updating the dashboard takes 25 seconds. The goal is for Bitbucket to get a fast HTTP response while a worker safely executes the job.

### Part A — Architecture Design

1. Diagram the path from `pullrequest:fulfilled` to HTTPS endpoint, HMAC validator, inbox/outbox, queue, worker, and dashboard.
2. Identify the **mandatory durable persistence boundary** before returning `202`.
3. Define a **business idempotency key** using repo UUID, PR ID, and confirmed merge/commit identifier.
4. Choose retry/backoff settings and criteria for moving jobs to the DLQ.
5. Design at least three metrics: request duration p95, queue age, and DLQ count.

### Part B — Testing Edge Cases

| Simulated scenario | Expected outcome |
| --- | --- |
| Valid request, queue persistence succeeds | Returns `202` quickly; exactly one business job scheduled. |
| Same delivery resent | Returns 2xx; no duplicate job or side effect. |
| Invalid HMAC | Returns `401/403`, nothing enqueued. |
| Storage outage | Returns `503`, does not falsely claim accepted; logged/alerted. |
| Worker executes 25-second task | HTTP response already returned earlier; worker marks DONE on finish. |
| Worker crashes right after calling downstream API | Retry checks effect/idempotency key before calling again. |
| Downstream API temporarily returns 503 | Worker retries with backoff and attempt limit. |
| Job permanently fails | Moved to DLQ with reason code; operator notified. |
| Older event arrives after newer event | Does not overwrite newer state with stale data. |

There is no need to create live webhooks pointing to public Internet endpoints without organizational approval. You can use **locally simulated payloads and requests** via a test harness to verify the processing flow. Avoid testing by pushing or merging into production repositories.

### Part C — Review Questions

1. Why should you not run 25 seconds of tests before returning HTTP 200 to Bitbucket?
2. Does `202 Accepted` prove the background job has finished?
3. Why is calling `queue.push()` without confirming write completion insufficient to ACK a webhook?
4. Is `X-Hub-Signature` computed over parsed JSON or the **raw body**?
5. When does Bitbucket Cloud retry webhooks per documentation, and up to how many additional attempts?
6. Does deduplicating by `X-Request-UUID` guarantee you will never create two releases? Why or why not?
7. For out-of-order `pullrequest:updated` events, how do you stop the dashboard from regressing state?
8. If Bitbucket records 202 yet the worker fails, which metrics and logs do you inspect?
9. Why might API reconciliation be needed when webhook payloads are too large?
10. Why separate permissions between the webhook receiver, Git-reading worker, and deployment system?

**Answer hints:** (1) Bitbucket has roughly a 10-second timeout; (2) no, only accepted; (3) the process could crash and lose data; (4) raw bytes; (5) for 5xx, up to two additional attempts; (6) no, business effects/external APIs can still execute twice; (7) check versions or fetch current state; (8) inbox/outbox, queue age, job attempts, DLQ, request ID; (9) events may not be emitted when exceeding limits; (10) limits blast radius if credentials leak or events are out of scope.

## 15. Webhook Receiver Deployment Checklist

- [ ] Correct Bitbucket Cloud workspace/repository and subscribed event set.
- [ ] Endpoint uses HTTPS with certificate validation; webhook has a strong secret.
- [ ] HMAC is verified on the **raw body** before trusting the payload.
- [ ] Accepts only events and repositories/branches within policy.
- [ ] Body size, timeouts, and endpoint load capacity are controlled.
- [ ] Has a **durable inbox/queue**; never returns 2xx before write succeeds.
- [ ] Has delivery-level unique keys and **business-level idempotency** in workers.
- [ ] Workers retry transient errors with backoff, attempt limits, and a DLQ.
- [ ] Tasks can resume after mid-flight crashes without duplicate side effects.
- [ ] Handles late/out-of-order events; fetches latest branch/PR/commit when needed.
- [ ] Has request logs, correlation IDs, p95/queue age/DLQ metrics, and alerts.
- [ ] Never logs secrets, sensitive raw payloads, or tokens in logs/tickets.
- [ ] Has API reconciliation and safe replay for potentially lost events.
- [ ] Tested duplicates, invalid signatures, storage failures, and worker crashes in sandbox.

## 16. Official References

- [Atlassian — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): creating webhooks, selecting events, configuring secrets, raw-body HMAC, and security notes.
- [Atlassian — Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): event keys, `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number` headers, and payload structures.
- [Atlassian — Troubleshoot webhooks](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/): 10-second timeout threshold, retries on HTTP 5xx, 256 KB limit, and Request logs.
- [Atlassian Developer — Bitbucket Cloud webhook API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/): REST API for managing webhooks and application scopes.
- [Atlassian Developer — Repository webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): webhook and secret definitions at the repository level.

## Summary

For Bitbucket Cloud, a reliable webhook receiver **never runs all the work before returning an HTTP response**. Instead, **authenticate signatures, restrict and validate payloads, persist events durably, respond 202 quickly, and hand work off to workers** equipped with retries, idempotency, dead-letter queues, and observability. Clearly distinguish **Bitbucket received a 2xx response** from **business task succeeded**; handle redeliveries, late events, and unemitted events through source reconciliation when required. This approach keeps integrations with Pipelines, Jira, notification tools, and team releases both fast and resilient.
