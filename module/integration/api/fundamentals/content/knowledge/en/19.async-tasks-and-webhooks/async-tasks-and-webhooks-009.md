# Acceptance Responses, Slow Processing, and Notification Retries

## 1. The Problem: Request Accepted, Yet Work Is Incomplete

Sales System A asks System B to export an order report. B must read large datasets, aggregate them, generate a file, and save the result. Holding an HTTP connection open for several minutes risks timeouts at the client, gateway, or proxies before completion. Therefore, B designs an asynchronous API:

~~~http
POST /v1/reports/exports HTTP/1.1
Host: api.example.net
Authorization: Bearer <access-token>
Idempotency-Key: export-tenant-a-2026-11-intent-1
Content-Type: application/json
Accept: application/json

{
  "reportType": "ORDERS_SUMMARY",
  "month": "2026-11"
}
~~~

B returns an acceptance response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/op-701
Cache-Control: no-store

{
  "operationId": "op-701",
  "status": "QUEUED",
  "statusUrl": "/v1/operations/op-701"
}
~~~

After the worker finishes, B sends a **webhook** to A. However, A might be under maintenance, the network might drop, or A's acknowledgment response might be lost. B will need to **retry the notification**, meaning A can receive the same event multiple times.

Three core questions:

1. **Does `202 Accepted` prove the report has already finished generating?**
2. **How do you track a long-running job after the initial HTTP connection closes?**
3. **How are notifications retried without losing results, double-processing, or overloading the receiver?**

Within the chapter **"Long-Running Tasks, Asynchronous Processing, and Webhooks"** of **INTEGRATION_API_FUNDAMENTALS**, an API is understood as a **communication contract between systems**: requests, responses, HTTP statuses, data, errors, security, reliability, performance, and compatibility must all be defined clearly enough for safe two-sided integration.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **accepted**, **completed**, **notification sent**, and **notification processed**.
- Design `202 Accepted` alongside `operationId` and lookup endpoints.
- Contrast **polling** and **webhooks**, plus each side's responsibilities.
- Choose appropriate webhook **HTTP 2xx acknowledgments**.
- Design retries using **backoff, jitter, attempt limits, and retry horizons**.
- Handle **duplicate, late, lost, and out-of-order** events with inboxes, outboxes, and reconciliation.
- Protect webhooks using signatures, timestamps, secret rotation, and authorization.
- Test integrations across timeouts, crashes, queue redeliveries, and business side effects.

## 2. Four Milestones That Must Never Be Equated

| Milestone | What Is Known | What Remains Unknown |
| --- | --- | --- |
| **Request received** | Server/proxy received request bytes, possibly partially | Whether input is valid or job was persisted |
| **Operation accepted** | API accepted work for further processing, often returning 202 | Whether the worker has finished |
| **Operation completed** | Worker determined terminal state | Whether the partner received notification |
| **Notification acknowledged** | Receiver returned a response per webhook delivery rules | Whether business workflow on receiver finished |

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant API as API B
    participant W as Worker B
    participant R as Webhook Receiver A
    A->>API: POST /exports
    API-->>A: 202 + operationId
    API->>W: Durably persist job
    W->>W: Generate report
    W-->>API: Write SUCCEEDED
    API->>R: POST event report.ready
    R-->>API: 204 No Content
    R->>R: Process business event asynchronously
~~~

This diagram shows **logical sequence**, not that every interaction is direct. Reliable implementations ensure the **operation is durably persisted before the server commits acceptance** per contract, avoiding returning 202 and spawning an in-memory thread incapable of surviving crashes.

### 2.1. HTTP Success Differs From Business Success

- Job-creation POST receives **202**: request accepted; the job can still fail later.
- Status GET receives **200** with `status=FAILED`: GET succeeded, **the job failed**.
- Webhook receives **204**: delivery acknowledged per contract; **business work at receiver may still be pending**.

This matters enormously for orders, shipping, payments, and reconciliation reports.

## 3. When Synchronous vs. Asynchronous?

| Criterion | Synchronous Request–Response | Asynchronous Job |
| --- | --- | --- |
| Processing | Short, predictable | Long or variable |
| Response | Immediate final result or error | Tracking ID/URI; result arrives later |
| Timeouts | Likely if work takes long | Intake connection closes early |
| Progress | Usually unneeded | Status/polling, optional webhook |
| Post-response failures | Rare once complete | Requires `FAILED` state and error codes |
| Resources | Ties up HTTP workers/connections | Uses dedicated queues/workers/storage |
| Complexity | Simple for small operations | Requires state machine, retries, retention |

HTTP defines no universal time threshold. A 3-second task might stay synchronous in one system yet require async in another with tighter deadlines.

**Queuing does not fix slow queries.** Accepting unlimited jobs without quotas merely moves overload from HTTP handlers into the queue.

### 3.1. When One Endpoint Has Two Modes

Some APIs return 200/201 for fast completions and 202 for slow work. That design can be valid if **clients handle both responses**. Switching from "always 201" to "sometimes 202" breaks old clients even if JSON schemas look similar.

## 4. Exact Meaning of `202 Accepted`

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/op-701
Retry-After: 5
Cache-Control: no-store

{
  "operationId": "op-701",
  "status": "QUEUED",
  "statusUrl": "/v1/operations/op-701",
  "message": "Request has been accepted for processing."
}
~~~

**`202 Accepted`** means the request was accepted for processing, **not committing that the final outcome will succeed**. Once a `202` response ends, HTTP has no built-in way to replace that response with a terminal status code for the same exchange.

`Location`, `statusUrl`, `operationId`, and body fields above are **contract choices**. `Retry-After` can advise polling frequency in context; **not every `202` response requires this header**, nor does it promise the job finishes in exactly that duration.

| Status | Common Semantics | What Must Not Be Inferred |
| --- | --- | --- |
| **201 Created** | Resource created per request | All downstream side effects finished unless contract says so |
| **200 OK** | HTTP request succeeded | Background business job also succeeded |
| **202 Accepted** | Accepted for later processing | Operation already `SUCCEEDED` |
| **204 No Content** | Succeeded with no body | Impossible for another endpoint/format to return body |

### 4.1. Durable Persistence Before Returning 202

If B returns 202 while keeping the job only in process memory, a restart loses the job. Contracts supporting reliable reconciliation need a **durable database/queue or equivalent** and must specify exactly what is guaranteed when returning 202.

### 4.2. When to Reject Before Accepting

If the request fails schema validation, lacks permissions, exceeds quotas, or the server lacks capacity to persist the job, return the appropriate **4xx/429/503** instead of a fake 202. Further validation can happen in workers, yet contracts must separate **immediate admission errors** from **post-acceptance job errors**.

## 5. Operation Resource: Source of Truth for the Task

Client queries status:

~~~http
GET /v1/operations/op-701 HTTP/1.1
Host: api.example.net
Authorization: Bearer <access-token>
Accept: application/json
~~~

While running:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op-701",
  "type": "REPORT_EXPORT",
  "status": "RUNNING",
  "progressPercent": 45,
  "createdAt": "2026-11-27T02:00:00Z",
  "updatedAt": "2026-11-27T02:01:00Z",
  "nextPollAfterSeconds": 5
}
~~~

When succeeded:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-701",
  "status": "SUCCEEDED",
  "completedAt": "2026-11-27T02:02:00Z",
  "result": {
    "reportId": "report-301",
    "downloadUrl": "/v1/reports/report-301/download"
  }
}
~~~

When failed:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-701",
  "status": "FAILED",
  "error": {
    "code": "REPORT_SOURCE_UNAVAILABLE",
    "message": "Report data source is unavailable."
  }
}
~~~

Here, HTTP status **200** means **the operation GET succeeded**, while `status=FAILED` is the job's outcome. Fields like `progressPercent` and `nextPollAfterSeconds` are API-defined extensions.

### 5.1. Suggested State Machine

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> SUCCEEDED
    RUNNING --> FAILED
    QUEUED --> CANCEL_REQUESTED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> SUCCEEDED
    CANCEL_REQUESTED --> FAILED
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

**`CANCEL_REQUESTED` does not mean `CANCELLED`.** If cancellation arrives after the commit point, the job can still become `SUCCEEDED`. Publish terminal states and never arbitrarily revert a terminal state back to `RUNNING` when an old message is reprocessed.

### 5.2. Without Accurate Progress, Do Not Fabricate Percentages

An export may read the DB quickly yet upload slowly; staying at `progressPercent=90` for 20 minutes misleads clients. When unmeasurable, returning `status=RUNNING`, update timestamps, and health signals beats fake percentages.

## 6. Slow Processing Needs Multiple Time Budgets

| Budget | Illustrative Example | Purpose |
| --- | --- | --- |
| Acceptance timeout | 5 seconds | Max time client waits for job acceptance response |
| Queue waiting deadline | 15 minutes | How long job may wait for a worker |
| Execution deadline | 30 minutes | Processing cap inside worker |
| Poll interval | 5–30 seconds | Prevents hammering status API |
| Retry horizon | 24 hours | Window during which sender attempts webhook delivery |
| Status retention | 7 days | How long job status remains queryable |
| Business result retention | Per business rules | Reports, orders, or transaction evidence |

Numbers are not universal standards. Real systems measure workloads, cross-layer timeouts, capacity, and reconciliation requirements.

### 6.1. Closing the HTTP Connection Does Not Cancel Background Jobs

Once accepted and owned by a queue/worker, a job **should not cancel just because the client closed the tab** unless explicitly contracted. Job lifecycles must stay independent of the initial request connection.

### 6.2. Job Deadline Is Not Webhook Deadline

A job may complete in 20 minutes and then its webhook may retry over 24 hours. Business completion time and notification delivery time are **two separate clocks**.

### 6.3. Quotas and Priorities

One tenant generating massive reports must not starve workers/queues for every tenant. Apply quotas, concurrency caps, deadlines, backpressure, and fairness. Reject explicitly when unable to accept rather than growing queues endlessly.

## 7. Polling and Webhooks Together Track Outcomes

**Polling:** A proactively asks B.

~~~text
A -> GET /v1/operations/op-701
B -> RUNNING

A waits per nextPollAfterSeconds

A -> GET /v1/operations/op-701
B -> SUCCEEDED
~~~

**Webhook:** B sends POST to A's configured endpoint when major events occur.

~~~text
B -> POST https://partner.example.org/webhooks/operations
A -> 204 No Content
A -> worker processes notification
~~~

| Characteristic | Polling | Webhook |
| --- | --- | --- |
| Who initiates requests? | Client A | Provider B |
| Does A need an external endpoint? | Not necessarily | Usually needs a B-reachable HTTPS URL |
| Detection speed? | Depends on poll interval | Can be fast, still subject to queue/network lag |
| Cost | Many GETs if polling frequently | POSTs per event, plus retries |
| When notifications drop | GET again | Retry/replay or reconciliation |
| Security | Token/authorization on GET | Signatures/trusted origin on POST |
| Ordering | Latest state at GET time | Events may arrive out of order |
| Source of truth | Resource status | Usually a signal to update/query status |

### 7.1. Webhooks Do Not Fully Replace Status Endpoints

Receivers may be offline past the retry horizon. Webhooks may lag or arrive out of order. Thus **GET operation/business resource** or replay/event-listing APIs are still needed for reconciliation.

### 7.2. Polling Must Also Be Rate-Limited

Thousands of clients polling every 100 ms can overload the status endpoint without speeding up workers. Publish `Retry-After` or `nextPollAfterSeconds`, backoff + jitter rules, and rate limits.

## 8. A Webhook Is a Separate HTTP Request, Not a Second Response to 202

When B finishes, B calls A's endpoint:

~~~http
POST /webhooks/operations HTTP/1.1
Host: partner.example.org
Content-Type: application/json
X-Webhook-Event-Id: evt-901
X-Webhook-Timestamp: <delivery-unix-seconds>
X-Webhook-Signature: v1=<signature-placeholder>

{
  "id": "evt-901",
  "type": "report.ready",
  "source": "https://api.example.net",
  "subject": "op-701",
  "time": "2026-11-27T02:02:00Z",
  "data": {
    "operationId": "op-701",
    "status": "SUCCEEDED",
    "reportId": "report-301"
  }
}
~~~

This is an **illustrative API-defined format**, not mandatory for all webhooks. If adopting CloudEvents, conform fully to the CloudEvents specification rather than merely borrowing field names.

### 8.1. Event ID Differs From Delivery Attempt ID

| Identifier | Description | Across Retries of Same Event |
| --- | --- | --- |
| `operationId` | Asynchronous task | Unchanged |
| `eventId` | One logical event | **Unchanged** |
| `deliveryAttemptId` | One HTTP send try | Usually changes |
| `requestId` | One HTTP request | Usually changes |
| `idempotencyKey` | One job-creation intent | Unchanged when retrying same intent |
| `businessId` | Business entity | Stable per entity |

**Never mint a new event ID for each retry of the same notification.** If `eventId` changes per attempt, receivers cannot deduplicate the logical event using that ID.

### 8.2. Thin Events vs. Fat Events

- **Thin event:** ID, type, operationId, version/status. Receiver GETs details via authorized APIs.
- **Fat event:** carries result snapshot, saving a GET while increasing coupling, payload size, and exposure risk.

Choose by use case. For sensitive data, thin events are easier to protect; for high offline resilience, document payloads, retention, and schema versions clearly.

## 9. Webhook Acknowledgment: What Does 2xx Mean?

A receives the webhook and returns:

~~~http
HTTP/1.1 204 No Content
~~~

Under the **example webhook contract**, B treats this as delivery success and stops auto-retrying the event. However, A may **not have finished business work yet**: it may still need to download the report, validate data, update databases, or notify users.

### 9.1. ACK Quickly After Durable Persistence

Recommended receiver flow:

1. Read raw body with size limits.
2. Verify signature, timestamp, and trusted provider.
3. Parse and validate schema/event version; verify tenant.
4. **Insert into durable inbox** with unique event ID or durable queue.
5. Return 200/202/204 per contract for fast ACK.
6. Separate worker processes business effects idempotently.

~~~mermaid
flowchart TD
    A["POST webhook"] --> B["Bound size, verify signature/timestamp"]
    B --> C{"Valid and authorized event?"}
    C -->|"No"| X["4xx per policy"]
    C -->|"Yes"| D{"eventId already seen?"}
    D -->|"Yes and consistent"| E["Return 2xx, no duplicate side effects"]
    D -->|"No"| F["Write durable inbox + unique key"]
    F --> G{"Write succeeded?"}
    G -->|"No"| H["5xx/503, retryable"]
    G -->|"Yes"| I["Fast 2xx ack"]
    I --> J["Worker executes business logic"]
~~~

If A returns 200 **before** durably persisting and crashes, B stops retrying while A loses the event permanently. Conversely, if A finishes all business work before returning 200 and takes minutes, B times out and resends **the same event**.

### 9.2. Receiver Returning HTTP 202

Receivers can return `202 Accepted` after persisting for later work. Whether B treats 202 as delivery success depends on **the provider contract**. Many systems accept any 2xx, yet never assume all providers behave identically.

### 9.3. Acknowledgment Is Not Business Commit

Two status layers:

~~~text
Delivery at A:  ACCEPTED
Business at A:  PENDING -> PROCESSING -> PROCESSED/FAILED
~~~

B only needs to know endpoint delivery was acknowledged per contract; A owns internal processing retries or reconciliation if business steps fail.

## 10. Receiver HTTP Statuses and Retry Policies

| Receiver HTTP Response | Common Semantics | Sender Action |
| --- | --- | --- |
| **200 OK** | HTTP request succeeded | Usually delivery ACK |
| **202 Accepted** | Accepted for later processing | Success if contract allows |
| **204 No Content** | Succeeded, no body | Usually delivery ACK |
| **400 Bad Request** | Malformed payload syntax | Potentially permanent; check retry contract |
| **401 Unauthorized** | Missing/invalid auth | Fix secret/config; do not retry forever |
| **403 Forbidden** | Unauthorized | Inspect provider/tenant config |
| **404 Not Found** | Endpoint missing or undisclosed | Verify URL and registration |
| **409 Conflict** | Application conflict | Do not blindly assume retry requested |
| **429 Too Many Requests** | Receiver rate-limiting | Backoff; check `Retry-After` |
| **500/502/503/504** | Server/gateway error | Usually bounded retries |
| **Timeout / connection reset** | Sender lacks clear ACK | May have been received; retry creates duplicates |

**No universal webhook rule forces every provider to retry only 5xx or always retry every non-2xx.** Some retry all non-2xx, some separate permanent/transient errors, and some ignore `Retry-After`. Senders and receivers **must publish and test exact rules**.

### 10.1. Bad Signatures Must Not Count as Success

A can return 400/401/403 for missing/bad signatures per contract. Resending the same bad payload forever fixes nothing; alert operations and fix secret configs.

### 10.2. Receiver Storage Outages

If A cannot write to its inbox, **do not fake a 2xx durable-receipt ACK**. Return 503 so the sender retries per policy while shedding load.

### 10.3. Consistent Duplicates Are Accepted

If the same `eventId` is already persisted with matching content, A should **return 2xx** per contract instead of 409 causing continuous sender retries.

## 11. Why Can the Same Webhook Be Sent Multiple Times?

~~~mermaid
sequenceDiagram
    participant B as Sender B
    participant A as Receiver A
    participant DB as Durable inbox
    B->>A: POST evt-901 attempt 1
    A->>DB: INSERT evt-901
    DB-->>A: Commit succeeded
    A--xB: 204 response lost on network
    Note over B: B unsure whether A persisted
    B->>A: POST evt-901 attempt 2
    A->>DB: Duplicate event ID already exists
    A-->>B: 204 No Content
~~~

B retries properly lacking reliable acknowledgment; A handles properly by **not duplicating business effects**.

### 11.1. At-Least-Once Delivery

**At-least-once** permits multiple delivery attempts for the same event. Within provider capacity and retry horizons, the system tries delivering until ACKed. This **does not guarantee the receiver comes back online before expiration**, nor end-to-end exactly-once business effects across systems.

### 11.2. Delivery ID and Event ID Must Stay Separate

Attempt logs might contain:

~~~json
{
  "eventId": "evt-901",
  "deliveryAttemptId": "attempt-003",
  "attemptNumber": 3,
  "lastHttpStatus": 503,
  "deliveryState": "RETRY_SCHEDULED"
}
~~~

Across retries of the same event, **`eventId` stays unchanged**, while attempt ID, send time, and time-bound signatures may change per contract.

## 12. Retry Schedules, Exponential Backoff, Jitter, and Retry-After

An illustrative retry schedule:

~~~text
Attempt 1: send immediately
Attempt 2: after ~5 seconds
Attempt 3: after ~15 seconds
Attempt 4: after ~45 seconds
...
Stop: upon ACK success or max attempts / horizon reached
~~~

These thresholds are **for learning only**. Providers must publish exact max attempts, horizons, and retry triggers.

### 12.1. Backoff

~~~text
baseDelay = 5 seconds
maxDelay = 3600 seconds
attempt = 1, 2, 3, ...

rawDelay = min(maxDelay, baseDelay * 2^(attempt - 1))
~~~

If many senders fail and retry on identical schedules, traffic spikes sharply.

### 12.2. Jitter

One way to desynchronize attempts is **full jitter**:

~~~text
sleepSeconds = random(0, rawDelay)
~~~

Many jitter variants exist; none is mandatory for all APIs.

### 12.3. Retry-After

Receivers can return:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
Content-Type: application/problem+json

{
  "type": "https://partner.example.org/problems/rate-limited",
  "title": "Receiver is rate limiting traffic",
  "status": 429
}
~~~

`Retry-After: 120` is **120 seconds**, not milliseconds. The header may also be an HTTP-date. Senders can honor it if contracted, while enforcing retry horizons, quotas, and overall deadlines.

### 12.4. Preventing Retry Storms

Enforce per-endpoint/tenant concurrency caps, circuit breakers or load shedding when needed, attempt caps, and monitor 429/5xx rates. **Never let webhook delivery consume all workers needed by critical APIs.**

### 12.5. Do Not Retry Delivery Merely Because Business Processing Is Slow

Once A **durably ACKs 2xx**, B does not resend the event just because A has not finished downloading the report. From then on, business processing belongs to A's internal retries.

## 13. Retry Horizons, DLQs, Replay, and Reconciliation

Delivery contracts must describe what happens when attempts or horizons run out:

~~~text
PENDING_DELIVERY
    -> RETRY_SCHEDULED
    -> DELIVERED
    -> or DEAD_LETTERED / DELIVERY_FAILED
~~~

Senders should record metadata:

- `eventId`, endpoint identity, timestamps, and attempt count.
- Safe HTTP status / error category.
- Event retention horizon, retry schedule, and terminal delivery state.
- Alerts when receivers stay offline long or fail persistently.
- **Dead-letter queue (DLQ)** / quarantine and explicit operational runbooks.
- **Manual replay** or event lookup endpoints if contracted.
- Access controls, retention, and redaction for event data.

### 13.1. Replaying the Same Event Keeps the Same Event ID

When manual replay recovers the **same event**, keep `eventId` stable for deduplication. If business logic genuinely produced a **new** state transition, emit a new event with a new ID. Never mint a new event ID merely because a past delivery attempt failed.

### 13.2. Moving to DLQ Does Not Solve the Problem

Without operators or workers monitoring and redriving, a DLQ simply piles up unhandled data. Operations need internal SLAs, config-fix steps, replay tools, and reconciliation when events expire.

### 13.3. What If Webhooks Are Completely Lost?

A needs a **reconciliation path**: GET operation status, list events by cursor/watermark, or download reconciliation reports. Relying purely on webhooks with no query path makes detecting lost events nearly impossible.

## 14. Deduplication: Durable Inboxes and Business Idempotency

Receivers can store inboxes keyed by **provider identity + `eventId`**:

~~~sql
CREATE TABLE webhook_inbox (
  provider_id VARCHAR(100) NOT NULL,
  event_id VARCHAR(200) NOT NULL,
  tenant_id VARCHAR(100) NOT NULL,
  event_type VARCHAR(100) NOT NULL,
  payload_digest VARCHAR(128) NOT NULL,
  status VARCHAR(40) NOT NULL,
  received_at TIMESTAMP NOT NULL,
  PRIMARY KEY (provider_id, event_id)
);
~~~

Illustrative DDL; adjust key scoping per provider/account/tenant and DBMS.

Pseudocode:

~~~text
receiveWebhook(rawBody, headers):
    verifySignatureAndTimestamp(rawBody, headers)
    event = parseAndValidate(rawBody)
    authorizeProviderTenant(event)

    inserted = insertInboxIfAbsent(
        trustedProvider, event.id, verifiedTenant, digest(rawBody)
    )

    if inserted:
        ensureDurableWorkerCanReadInbox()
        return HTTP 204

    if existingEventMatchesExpectedIdentityAndContent():
        return HTTP 204

    alertOnEventIdCollision()
    return contractDefinedError()
~~~

### 14.1. Why Are Unique Constraints Critical?

Two attempts can arrive **concurrently**. Separate "SELECT absent then INSERT" logic has race conditions. Unique constraints / atomic inserts block duplicates even across multiple server instances receiving the same event.

### 14.2. Business Logic Must Also Be Idempotent

~~~text
beginTransaction()
    inbox = lockInboxEvent(eventId)

    if inbox.status == PROCESSED:
        commit()
        return

    validateStateTransition()
    applyAllowedBusinessChanges()
    markInboxProcessed(eventId)
commitTransaction()
~~~

When side effects and `PROCESSED` share **the same DB transaction**, local consistency holds within that scope. Yet calling external payment/shipping services still needs **external idempotency and reconciliation**; an inbox alone is insufficient.

### 14.3. Dedup Retention Must Cover Replay Windows

Purging inbox `eventId`s before the sender's retry horizon or operator redrives finish lets old events execute twice. Align dedup retention with automatic retries, manual replays, and business risk.

### 14.4. Same Event ID Yet Inconsistent Payloads

This indicates a contract bug, provider key misuse, or security incident. Never silently treat it as a new event. Alert, avoid leaking sensitive payloads in logs, and follow clear quarantine rules.

## 15. Outbox on Sender and Inbox on Receiver

**Transactional outboxes** prevent senders from losing events if business commits succeed and processes crash right before sending webhooks.

~~~text
BEGIN TRANSACTION
  UPDATE operations SET status = SUCCEEDED
  INSERT INTO outbox(eventId, type, payload, status = PENDING)
COMMIT

Delivery worker:
  reads PENDING outbox items
  POSTs webhook + bounded retries
  updates delivery state
~~~

If a delivery worker sends successfully yet crashes before marking DELIVERED, the event can be resent. **That is why receivers still need inboxes/dedup.**

| Aspect | Sender Outbox | Receiver Inbox |
| --- | --- | --- |
| Commits event alongside business change | Can share local transaction | Does not solve sender side |
| Preserves event for resend after crash | Yes | No |
| Persists durably before HTTP ACK | No | Yes |
| Prevents duplicate event processing | Insufficient alone | Yes with unique keys and business guards |
| Syncing with external side effects | Needs extra guards | Needs extra guards |
| Reconciling lost responses | Delivery state + event | Inbound state + worker state |

**Outbox + inbox is not distributed exactly-once magic across all services.** Together they support **at-least-once delivery and idempotent processing** when combined with transactions and reconciliation.

## 16. Delayed, Out-of-Order Notifications and Data Versions

At-least-once delivery **is not in-order delivery**. When two events fire close together, the later one can arrive first due to retries, queue partitions, multiple workers, or network paths.

Suppose B emits:

~~~text
evt-100: order.updated, version = 8, status = READY
evt-101: order.cancelled, version = 9, status = CANCELLED
~~~

A may receive:

~~~text
10:00:10 -> evt-101 (version 9)
10:00:20 -> evt-100 (version 8), delayed by retry
~~~

If A simply assigns local state by arrival order, the order **reverts from CANCELLED to READY**.

### 16.1. Use Versions/Sequences With Clear Scopes

An event can carry:

~~~json
{
  "id": "evt-101",
  "type": "order.cancelled",
  "subject": "ord-501",
  "data": {
    "orderId": "ord-501",
    "aggregateVersion": 9,
    "status": "CANCELLED"
  }
}
~~~

Receivers can track `lastAppliedVersion` per **aggregate/resource** and skip applying older snapshot versions. Distinguish carefully:

- Versions usually apply within **one resource or partition**, not system-wide total order.
- **Same version, different event types** may be valid under some models; clarify in contracts.
- When intermediate changes matter, do not skip version 8 just because version 9 arrived; fetch/replay from the source of truth.
- Some events are **deltas/increments**, not full snapshots; applying out of order corrupts totals.
- Never treat client-generated timestamps as absolute sequence numbers.

### 16.2. When Receiving Events With Sequence Gaps

If A is at version 5 and receives version 8 while policy requires sequential application:

~~~text
if receivedVersion > currentVersion + 1:
    markGapDetected()
    fetchCurrentResourceOrReplayMissingEvents()
    doNotBlindlyApplyUnsafeDelta()
~~~

If events carry **latest state** (snapshots) and the contract permits, A can GET current state or sync straight to version 8. **Handling differs between snapshots and deltas**; no single rule fits all webhooks.

### 16.3. Use the Source of Truth When Events Conflict

When old and new events conflict, an authenticated and authorized GET against B's resource/operation endpoint is usually safer than guessing from webhook arrival order.

## 17. Authenticating Webhooks With Signatures: Never Trust Just Because an HTTP Request Arrives

Webhook receivers usually expose externally reachable URLs. Attackers can try sending forged POSTs:

~~~http
POST /webhooks/operations HTTP/1.1
Host: partner.example.org
Content-Type: application/json

{
  "id": "evt-fake",
  "type": "report.ready",
  "data": { "operationId": "op-701", "status": "SUCCEEDED" }
}
~~~

If A blindly parses JSON and updates its database, anyone reaching the URL can **spoof business state**. Verify message origin and integrity.

### 17.1. HMAC Signatures Are a Common Choice

A custom contract may specify:

~~~text
signedBytes = ASCII(timestamp) + "." + RAW_HTTP_BODY_BYTES
mac = HMAC-SHA256(secret, signedBytes)
signatureHeader = "v1=" + HEX(mac)
~~~

- **secret** is agreed upon by provider and subscriber over a secure channel and stored in a secret manager.
- **timestamp** is when the **delivery attempt** was signed, in Unix seconds if chosen by contract.
- **RAW_HTTP_BODY_BYTES** is the original body before JSON parsing and re-serialization.
- Signature headers must specify representation and byte ordering unambiguously.
- Compare MACs using **constant-time comparison** from standard libraries.
- `keyId`/version can support rotating keys.

This is **one illustrative design**, not a universal webhook signature standard. Providers may use different HMAC formats, asymmetric signatures, or HTTP Message Signatures; receivers must follow **the exact scheme of the trusted provider**.

### 17.2. Why Sign Raw Bodies?

Two JSON bodies share nearly identical meaning yet differ in bytes:

~~~json
{"status":"SUCCEEDED","operationId":"op-701"}
~~~

~~~json
{
  "operationId": "op-701",
  "status": "SUCCEEDED"
}
~~~

If B signs **original payload bytes** while A parses and re-serializes with altered key order/whitespace, signatures mismatch. Receivers must capture raw bytes before JSON parsers, decompression middleware, or normalization alter content, per the signing contract.

### 17.3. Do Not Rely on Weak Signals as Primary Proof

The following are **insufficient** to authenticate webhooks:

- Caller knows an "unguessable" webhook URL.
- Body claims `source=https://provider...`.
- Request includes self-declared `X-Provider: trusted`.
- Event ID looks like a UUID.
- Source IP sits in a typical provider range without proper verification.

IP allowlists, mTLS, or proxy rules can act as **supplemental layers**, not substitutes for signature validation when required by contract. Never blindly trust `X-Forwarded-For` from untrusted clients.

## 18. Replay Protection, Timestamps, and Secret Rotation

Valid signatures prove the sender can compute the MAC, yet **a signed request can be replayed** if intercepted. Combine **timestamp windows** and **idempotent event processing**.

### 18.1. Bounding the Signing Timestamp Window

Suppose the contract requires signed timestamps within 5 minutes of the server clock:

~~~text
allowedSkewSeconds = 300
if abs(nowUnixSeconds - signedTimestamp) > allowedSkewSeconds:
    rejectWebhook()
~~~

300 seconds is illustrative; account for clock skew, valid delays, and retry policies. **Senders retrying hours later can generate fresh timestamps/signatures per attempt** while **keeping `eventId` constant** for receiver deduplication.

### 18.2. Timestamp Checks Do Not Replace Event IDs

If an attacker replays within 5 minutes, the timestamp stays valid. Receivers need **deduplication by `eventId`** and, for high-risk actions, nonce/delivery replay caches or provider lookups.

### 18.3. Secret Rotation With Overlap Windows

A rotation workflow:

1. Create a new secret in the secret manager.
2. Allow the receiver to accept both old and new keys during a **bounded overlap window**.
3. Sender switches to signing with the new key, publishing key version if supported.
4. Monitor signature-error metrics.
5. Revoke the old secret and remove obsolete copies.

Never log raw signatures, secrets, or tokens to debug. Never store secrets in callback URLs, query parameters, source control, or error responses.

### 18.4. Anti-Replay Does Not Prevent Business-Invalid Events

A validly signed event may target the wrong tenant or conflict with current state. Receivers must verify **provider identity, subscription, tenant, event type, resource ownership, and business transitions** before applying changes.

## 19. Registering Webhook Endpoints: Preventing SSRF and Data Exposure

When letting partners configure a URL for server B to call, B lets external input control an **outbound HTTP request**. Unchecked, attackers can try registering URLs pointing to:

- `localhost` or server loopback addresses.
- Private networks, link-local, or cloud metadata services.
- Undisclosed internal endpoints.
- URLs redirecting into internal networks.
- DNS names flipping addresses post-validation (**DNS rebinding**).

This is a **Server-Side Request Forgery (SSRF)** surface.

### 19.1. Safe Subscription Design

~~~json
{
  "subscriptionId": "sub-701",
  "eventTypes": ["report.ready", "report.failed"],
  "callbackUrl": "https://partner.example.org/webhooks/operations",
  "status": "ACTIVE"
}
~~~

Server B should:

1. Require **HTTPS** and validate URLs per policy; reject arbitrary schemes like `file`/`gopher`.
2. Validate IP/hostnames post-DNS resolution across both IPv4 and IPv6 at **connection time**.
3. Handle redirects strictly—typically never auto-following redirects to other hosts or restricted networks.
4. Never send B's internal credentials to callback URLs.
5. Verify tenant/subscription permissions when creating, updating, or deleting callbacks.
6. Verify endpoint ownership/control where appropriate (challenge/handshake per contract).
7. Cap response sizes, timeouts, redirects, concurrency, and rates.
8. Enforce infrastructure egress controls rather than relying solely on application URL regexes.

### 19.2. Never Put Secrets Inside Callback URLs

~~~text
# Avoid
https://partner.example.org/webhooks?apiKey=<long-lived-secret>
~~~

URLs show up in gateway logs, traces, and dashboards. Use headers/signatures or proper authentication mechanisms; manage secrets separately from callback addresses.

### 19.3. When Partners Change Endpoints

Enforce versioning/subscription IDs, permission checks, secret rotation, and policies for queued events. Blindly redirecting all pending events to a new URL risks sending data to an unintended party; contracts must define queue handling on callback changes.

## 20. Webhook Payload Schemas and Versioning

Webhooks are **reverse APIs**: the sender dispatches requests to a partner-operated receiver. **Payloads still require an explicit contract**, not unversioned JSON.

Example:

~~~json
{
  "id": "evt-901",
  "schemaVersion": "1.0",
  "type": "report.ready",
  "source": "https://api.example.net",
  "subject": "op-701",
  "time": "2026-11-27T02:02:00Z",
  "data": {
    "operationId": "op-701",
    "aggregateVersion": 3,
    "reportId": "report-301",
    "status": "SUCCEEDED"
  }
}
~~~

### 20.1. Elements to Agree Upon

| Element | Must Describe |
| --- | --- |
| `eventId` | Uniqueness scope and stability across retries |
| `type` | Catalog of event types and business meanings |
| `schemaVersion` | Rules for adding, changing, or removing fields |
| `time` | Business timestamp, distinct from delivery time |
| `subject` | Which resource/operation produced the event |
| `data` | Snapshot vs. delta, permissions, and data minimization |
| `aggregateVersion` | Resource-scoped version for ordering |
| Signature headers | Algorithm, signed bytes, timestamp, key rotation |
| Retry policy | ACK criteria, attempts, backoff, and horizon |
| Retention | Events, attempts, status lookups, and replay windows |

### 20.2. Compatibility When Adding Fields

Receivers may **ignore unrecognized fields** per policy so senders can add metadata non-breakingly, while **rejecting unsupported `schemaVersion` values** when payload meaning is unsafe to interpret.

Never assume every event change is compatible. Redefining `report.ready` from "file ready to download" to "file started uploading" is a **semantic** breaking change even if the JSON structure stays identical.

### 20.3. Event Docs Do Not Replace Source-of-Truth Contracts

If an event arrives before a status GET reflects `SUCCEEDED` due to read-replica lag, clients need the **consistency model**: read primary, perform bounded lookup retries, or rely on signed event payloads per commitments. Never immediately assume the event is forged or recreate the job just because one GET did not show it yet.

## 21. Sender Retries Differ From Receiver Processing Retries

There are two independent retry loops:

~~~text
B: Delivery retries
  POST evt-901 -> 503
  wait + jitter -> POST evt-901 -> 204
  delivery ends

A: Business processing retries
  inbox evt-901 -> fetch report timeout
  wait + jitter -> fetch report succeeds
  mark PROCESSED
~~~

The **first loop** answers "did the notification arrive and get recorded?" The **second loop** answers "did the receiver complete the triggered business work?"

### 21.1. Never Ask the Sender to Resend After ACK Just Because A's Downstream Failed

After 204, A owns retrying its inbox event within deadlines. Manual replay remains a recovery tool when necessary, not a substitute for internal retries.

### 21.2. Protecting Side Effects During Internal Retries

If A receives `payment.succeeded`, updates its database, and sends an email, the worker might crash between steps. Upon retrying, it must not send duplicate emails if the contract specifies one email. Use:

- Business idempotency keys.
- Outboxes for emails/notifications.
- Conditional state transitions.
- Per-event processing checkpoints.
- Downstream reconciliation when call outcomes are uncertain.

### 21.3. Long Processing Should Not Hold Webhook Connections Open

A receiver running reports or syncs directly inside the callback handler risks timing out, causing sender retries while the handler is still active. **Durable inbox then 2xx** decouples lifecycles and bounds concurrency per layer.

## 22. Canceling Tasks and Terminal-State Webhooks

An operation can receive a cancellation request:

~~~http
POST /v1/operations/op-701/cancellation HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{ "reasonCode": "USER_REQUESTED" }
~~~

Cancellation acceptance response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operationId": "op-701",
  "status": "CANCEL_REQUESTED"
}
~~~

**A `202` on cancel does not prove `CANCELLED`.** Workers may have committed and later report `SUCCEEDED`, or actually stop and report `CANCELLED`. Webhooks must reflect **real state-machine status**, never conflating cancel intent with cancel completion.

### 22.1. Two Competing Outcomes

~~~text
CANCEL_REQUESTED -> CANCELLED
CANCEL_REQUESTED -> SUCCEEDED (if past point of cancellation)
~~~

If `operation.cancel_requested` and `operation.succeeded` arrive out of order, receivers must not flip terminal state by arrival order. Use `aggregateVersion` or GET operation to reconcile.

### 22.2. Never Create a New Task Merely Because a Cancel Response Was Lost

If A sent cancellation and lost the response, inspect the operation before issuing new business intents. Cancel requests should be idempotent per operation ID/intent without spawning duplicate refunds or reverse shipments.

## 23. Error Codes and Problem Details on Both Sides

### 23.1. When Initiating Operations

| Scenario | Suggested Status | Action |
| --- | --- | --- |
| Job accepted for later processing | **202** | Track status |
| Resource created immediately | **201** | Use created resource |
| Invalid input | **400/422** | Fix request |
| Unauthorized | **401/403** | Handle authn/authz |
| Same idempotency key, different payload | **409** per contract | Fix intent/key |
| Job/rate quota exceeded | **429** | Wait per policy |
| Service temporarily unable to accept | **503** | Bounded retry with idempotency |
| Timeout after sending POST | **Insufficient proof of outcome** | Reconcile by key/business ID |

### 23.2. When Webhook Delivery Fails

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://partner.example.org/problems/webhook-inbox-unavailable",
  "title": "Unable to persist notification",
  "status": 503,
  "code": "WEBHOOK_INBOX_UNAVAILABLE"
}
~~~

`code` is a receiver-defined extension, not a required RFC 9457 member. Senders should not parse `detail` to make retry decisions; rely on **status + contract and defined signals**.

### 23.3. When Event Content Has Issues

- **Bad signature:** do not process body; return authentication error per policy.
- **Unsupported event type:** contract must state whether to ACK-and-ignore, 4xx, or quarantine. Avoid infinite retries for events the receiver will never understand.
- **Invalid schema:** usually permanent; handle compatibility and alert.
- **Already-received consistent event:** ACK 2xx without repeating business effects.
- **Receiver job fails post-ACK:** handle via inbox worker retries/DLQ without blaming the sender.

### 23.4. Do Not Leak Data in Errors

Never return raw requests, access tokens, signatures, secrets, stack traces, or cross-tenant data inside Problem Details. Use request IDs, `eventId` (if safe), and stable error codes for investigation.

## 24. OpenAPI 3.1: Documenting Operations and Webhooks

OpenAPI 3.1 can describe **job-creation endpoints**, **GET status**, and **outbound webhooks**. Condensed example:

~~~yaml
openapi: 3.1.0
info:
  title: Async Report API
  version: 1.0.0
paths:
  /v1/reports/exports:
    post:
      summary: Accept a report export request
      security:
        - apiOAuth: [reports:export]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [reportType, month]
              additionalProperties: false
              properties:
                reportType:
                  type: string
                  enum: [ORDERS_SUMMARY]
                month:
                  type: string
                  pattern: '^[0-9]{4}-[0-9]{2}$'
      responses:
        "202":
          description: Job accepted, not yet finished
          headers:
            Location:
              schema:
                type: string
            Retry-After:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        "409":
          description: Idempotency intent conflict
        "422":
          description: Invalid input
        "429":
          description: Rate limit exceeded
  /v1/operations/{operationId}:
    get:
      summary: Read operation status
      security:
        - apiOAuth: [operations:read]
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Current state, including FAILED
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        "404":
          description: Not found or undisclosed
webhooks:
  reportFinished:
    post:
      summary: Provider sends event when report finishes
      description: >
        Callback URL is registered separately by the subscriber.
        Sender retries per published policy. Receiver must verify
        signature over raw bytes, deduplicate by event ID, and
        return 2xx only after durable persistence.
      security:
        - webhookSignature: []
      parameters:
        - name: X-Webhook-Event-Id
          in: header
          required: true
          schema:
            type: string
        - name: X-Webhook-Timestamp
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ReportEvent'
      responses:
        "204":
          description: Event received and durably persisted
        "400":
          description: Invalid event
        "401":
          description: Invalid signature
        "503":
          description: Inbox unable to persist event yet
components:
  securitySchemes:
    apiOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://login.example.net/token
          scopes:
            reports:export: Create reports
            operations:read: Read statuses
    webhookSignature:
      type: apiKey
      in: header
      name: X-Webhook-Signature
      description: >
        Signed with HMAC over timestamp + raw body per custom contract;
        must verify MAC, timestamp, and replay.
  schemas:
    Operation:
      type: object
      required: [operationId, status]
      properties:
        operationId:
          type: string
        status:
          type: string
          enum: [QUEUED, RUNNING, CANCEL_REQUESTED, SUCCEEDED, FAILED, CANCELLED]
        result:
          type: object
        error:
          type: object
    ReportEvent:
      type: object
      required: [id, type, source, subject, time, data]
      properties:
        id:
          type: string
        type:
          type: string
          enum: [report.ready, report.failed]
        source:
          type: string
          format: uri
        subject:
          type: string
        time:
          type: string
          format: date-time
        data:
          type: object
          required: [operationId, status]
          properties:
            operationId:
              type: string
            status:
              type: string
~~~

This is an **illustrative OpenAPI snippet, not a complete production specification**: specify Problem Details, secret rotation, retry schedules, cancellation, tenant permissions, callback registration, and retention. The `apiKey` security scheme only **documents the presence of the signature header**; OpenAPI **does not automatically enforce HMAC, anti-replay, or raw-body checking**.

### 24.1. Callback URL Is Not a Fixed Provider Path

The `webhooks` section in OpenAPI 3.1 describes requests **proactively sent by the provider** to the subscriber's configured endpoint; it does not mean the provider hosts or creates that endpoint for the receiver.

### 24.2. Contract Changes Can Break Clients

If a new release changes `202` semantics, event types, retry horizons, signature schemes, or status fields, old receivers/SDKs may misbehave. Enforce versioning, advance notice, and two-way compatibility tests.

## 25. Integration Scenario: Export Report, Lost ACK, and Redelivered Event

Suppose A creates a monthly report at B and wants to email the owner once the file is ready.

### 25.1. Illustrative Contract

| Concern | Rule |
| --- | --- |
| Create report | POST with `Idempotency-Key` per business intent |
| Acceptance | `202` + `operationId` + `statusUrl` |
| Status | `QUEUED` → `RUNNING` → `SUCCEEDED`/`FAILED` |
| Notification | `report.ready` or `report.failed` |
| Event identity | Keep `eventId` constant on redelivery |
| Webhook ACK | `2xx` after durable inbox |
| Retry | Backoff + jitter within bounded retry horizon |
| Dedup | `Unique(providerId, eventId)`, idempotent worker |
| Security | HTTPS + HMAC + timestamp + tenant authorization |
| Recovery | GET operation, replay/list events if supported |
| Business effect at A | Mark report ready and send at most one email per intent |

Exact timeouts, TTLs, and retry schedules must be formally agreed upon by both sides.

### 25.2. Initial Delivery

B has operation `op-701` in `SUCCEEDED` with `evt-901` in its outbox. B sends:

~~~http
POST /webhooks/operations HTTP/1.1
Host: partner.example.org
Content-Type: application/json
X-Webhook-Event-Id: evt-901
X-Webhook-Timestamp: <unix-seconds>
X-Webhook-Signature: v1=<mac>

{
  "id": "evt-901",
  "type": "report.ready",
  "subject": "op-701",
  "data": {
    "operationId": "op-701",
    "status": "SUCCEEDED",
    "reportId": "report-301"
  }
}
~~~

A verifies the signature, writes to the inbox successfully, and tries returning `204`, yet **the network drops the response**.

### 25.3. B Retries Second Time

B does not know A saved the event, so on its backoff schedule it resends `evt-901`. A detects the existing unique key with matching payload and replies `204` fast without **sending a second email**.

### 25.4. A's Worker Fails Downloading the File

A already ACKed delivery, yet GET report file from B returns `503`. A keeps the inbox status `PENDING`/`RETRY_SCHEDULED` and performs bounded **internal** retries. After downloading and verifying checksums, A transitions to `PROCESSED` and triggers the notification email via its own outbox.

### 25.5. A Stale Event Arrives Late

If A subsequently receives an old `report.running` event or a lower-version event, it must not revert the UI from `SUCCEEDED` back to `RUNNING`. A compares versions or calls GET operation to verify truth.

### 25.6. No Webhook After 24 Hours

If B exhausts its retry horizon and moves the event to DLQ, A can still use GET operation to see `op-701` succeeded. B might support manual replay; A must stay idempotent after replay too.

**Lesson:** job status, delivery status, and business processing status are **three separate datasets that must link via `operationId`/`eventId`/`businessId`**.

## 26. Sender and Receiver Pseudocode With Explicit Bounds

### 26.1. Sender Delivery Worker

~~~text
deliver(event, subscription):
    assert subscription is authorized and active

    while attempts < maxAttempts:
        if now >= event.deliveryDeadline:
            deadLetter(event)
            alertOperations()
            return

        if circuitBreakerIsOpen(subscription):
            scheduleWithinDeadline()
            return

        headers = signRawBodyWithFreshDeliveryTimestamp(
            event.rawBody, subscription.secretVersion
        )
        result = postHttps(
            subscription.validatedCallback,
            headers,
            event.rawBody,
            timeout=deliveryAttemptTimeout
        )

        recordAttemptMetadataWithoutSecrets(result)

        if result matches contractSuccessAck:
            markDelivered(event.id, subscription.id)
            return

        if result is contractPermanentFailure:
            quarantineAndAlert(event, result)
            return

        delay = boundedBackoffWithJitter(attempts)
        applyRetryAfterIfPermitted(result, delay)
        scheduleRetry(event, subscription, delay)
        return

    deadLetter(event)
~~~

Persist **delivery state and retry schedules** durably, and prevent two workers from dispatching the same attempt uncontrolledly. Concurrent attempts can still occur in distributed systems; receivers must deduplicate.

### 26.2. Receiver HTTP Handler

~~~text
onWebhook(request):
    if bodyTooLarge(request):
        return HTTP 413

    rawBody = readRawBodyWithinLimit(request)
    provider = identifyTrustedSubscription(request)
    if provider is unknown:
        return HTTP 401

    if not verifyHmacConstantTime(provider, rawBody, request.headers):
        return HTTP 401
    if timestampOutsideAllowedWindow(request.headers):
        return HTTP 400

    event = validateSchemaAndTenant(rawBody, provider)
    if event invalid:
        return contractDefined4xx

    result = insertInboxAtomicallyIfAbsent(
        provider.id, event.id, verifiedTenant, digest(rawBody)
    )

    if result == ALREADY_PRESENT_AND_MATCHES:
        return HTTP 204
    if result == ID_COLLISION_OR_MISMATCH:
        alertSecurity()
        return contractDefinedError
    if result == TEMPORARY_STORAGE_FAILURE:
        return HTTP 503

    return HTTP 204
~~~

### 26.3. Receiver Inbox Worker

~~~text
processInbox(eventId):
    lockOrClaimInboxEvent(eventId)
    if alreadyProcessed(eventId):
        return

    event = loadEvent(eventId)
    current = loadBusinessState(event.subject)

    if staleVersion(event, current):
        markProcessedAsStale(eventId)
        return

    if gapOrConflict(event, current):
        reconcileFromProviderApi()
        retryOrEscalateWithinPolicy()
        return

    applyAtomicBusinessTransitionIfAllowed(event)
    enqueueSideEffectsIdempotently(eventId)
    markProcessedAtomicallyWherePossible(eventId)
~~~

This pseudocode only explains architecture. Operations against external services need dedicated idempotency/compensation rather than assuming automatic distributed transactions.

## 27. Acceptance Test Matrix

| Test | Expected Result |
| --- | --- |
| Valid export POST, background work needed | `202` + `operationId` and `statusUrl` |
| Server crashes after accepting job before persisting | Does not falsely return durable acceptance |
| Client times out after accepted POST | Reconcile by key/businessId, no duplicate intent created |
| GET status while `RUNNING` | `200` + `status=RUNNING` |
| GET status when `FAILED` | `200` + `status=FAILED` and safe error code |
| Job lacks measurable progress | Does not fabricate `progressPercent` |
| Queue overfilled | `429`/`503` per contract, no unbounded intake |
| Poll every 100 ms | `429` or throttled per policy |
| Job `SUCCEEDED` yet webhook not sent yet | Outbox retains event for delivery |
| Sender sends webhook first time | Receiver verifies and persists inbox |
| Receiver ACKs 204 before persisting and crashes | Test catches event-loss hazard |
| Receiver persists then 204 drops | Sender retries, receiver detects duplicate |
| Two attempts for same event arrive concurrently | Unique constraint stops duplicate processing |
| Same `eventId` yet mismatched payload | Collision detected, data not overwritten |
| Sender retries same event | Event ID unchanged |
| Fresh timestamp signed on retry | Signature verifies against raw bytes and new timestamp |
| Bad signature | Event ignored, error returned per policy |
| Signing key rotated | Supports bounded overlap window |
| Signed request replayed inside valid window | Deduplicated, no duplicate side effects |
| Signed request replayed too late | Rejected per timestamp policy |
| Receiver inbox storage fails | No fake `2xx` ACK, retries possible |
| Receiver returns 429 and `Retry-After` | Sender honors per contract + retry horizon |
| Receiver returns permanent 400 | Stops retrying infinitely if classified permanent |
| Receiver returns 503 | Bounded backoff+jitter retries |
| Retry horizon exhausted | DLQ/quarantine + alerts/replay path |
| Manual replay of old event | Does not duplicate business effects |
| Event version 9 arrives before version 8 | Does not regress state to version 8 |
| Gap detected in delta sequence | Reconciles/replays before unsafe delta apply |
| Subscription points to localhost/private IP | Blocked by SSRF protection |
| DNS/redirect resolves to internal network | Blocked per connection policy |
| Cross-tenant webhook | Never viewed or applied outside permissions |
| Thin event arrives before GET replica updates | Retries lookup / reads consistent source |
| Event ACKed, A's worker gets 503 | Retries internally without asking B for new event |
| Worker A crashes after sending email | Side effect protected from duplication |
| Cancel requested yet job still `SUCCEEDED` | Final state honors contract, no false cancellation |
| HTTP error responses | Never echo secrets, raw bodies, or cross-tenant data |
| Schema/event-type changes | Compatibility tested per version and policy |
| Inbox ID deleted before replay window | Test catches reprocessing hazard |

**Tests must deliberately drop responses and inject crashes**, not merely walk happy paths. Measure final business outcomes, not just HTTP 2xx counts.

## 28. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "202 means the work is done." | 202 only accepts for later processing |
| "202 response turns into 200 when worker finishes." | Requires separate status GET or notification |
| "GET status returning 200 means job succeeded." | May be `200` + `status=FAILED` |
| "Webhooks always arrive exactly once." | Retries can cause duplicates |
| "Webhooks always arrive in emit order." | Queues, retries, and networks reorder events |
| "A returning 204 means business logic finished." | May have only persisted durable inbox |
| "ACKing before DB write is faster and safe." | Crashes permanently drop events |
| "If receiver sent 204, sender never resends." | ACKs can drop; sender remains unsure |
| "Retrying an event needs a fresh event ID." | Keep `eventId` same for dedup |
| "Validating JSON body alone authenticates." | Need signature/source/tenant checks |
| "HTTPS proves the caller is the provider." | HTTPS does not authenticate inbound webhook senders by default |
| "Base64 or secret URLs equal signatures." | Provide neither integrity nor origin proof |
| "Signing parsed JSON equals signing raw body." | Byte changes alter the MAC |
| "Timestamps stop all replays." | Within the time window, event dedup is still needed |
| "Valid HMAC means event belongs to right tenant." | Still verify subscription/tenant/resource |
| "All 4xx never retry, all 5xx always retry." | Depends on provider contract; no universal webhook rule |
| "`Retry-After` forces every sender to obey." | Depends on delivery contract |
| "Backoff is enough without caps." | Need max attempts/horizon and DLQ |
| "Dead-letter means the error is handled." | Requires monitoring, replay, and reconciliation |
| "Webhooks replace all status lookups." | Missed/delayed events still need an authoritative source |
| "Transactional outbox guarantees receiver exactly-once." | Still requires inbox and idempotent business ops |
| "Polling faster makes the job finish sooner." | Only increases load |
| "`CANCEL_REQUESTED` guarantees `CANCELLED`." | Cancel may lose to commit |
| "A callback URL is harmless input." | Poses SSRF and data-leak risks |
| "Adding JSON fields is always compatible." | Depends on schemas, decoders, and semantics |
| "Event ID, request ID, and operation ID are identical." | They identify different entities and lifecycles |

## 29. Self-Check Questions

**Question 1.** An API returns 202 for a report export request. May the client display "Report completed"?

**Answer:** No. 202 only indicates the job was accepted for processing; track status or wait for terminal notification.

**Question 2.** B sends a webhook, A saves to its inbox, and the 204 response is lost. Why does B resend the same event?

**Answer:** B received no ACK and cannot tell whether delivery succeeded. Retrying is expected; A must deduplicate by `eventId`.

**Question 3.** A returns 204 right before writing its inbox and crashes. What is the risk?

**Answer:** B stops retrying while A loses the event, missing business updates. Persist durably before ACKing.

**Question 4.** When B retries the same event, should it generate a new `eventId`?

**Answer:** No. Keep `eventId` unchanged for the same logical event; delivery attempt IDs may change.

**Question 5.** Event version 8 arrives after version 9. May it overwrite version 9?

**Answer:** Not by default. Check versions/ordering and the source of truth; discard or reconcile per snapshot/delta contract.

**Question 6.** Why can verifying MACs after parsing and re-serializing JSON fail?

**Answer:** Whitespace, key order, and encoding change bytes. Under raw-byte contracts, verify original raw body bytes.

**Question 7.** Is a ±5-minute timestamp window enough to stop all replays?

**Answer:** No. In-window replays still succeed; combine with event deduplication and business idempotency.

**Question 8.** Receiver returns 429 with `Retry-After`. Should the sender retry forever until it succeeds?

**Answer:** No. Enforce retry budgets/horizons and backoff/jitter per provider contract; route to DLQ/reconciliation afterward.

**Question 9.** Why are both an outbox on B and an inbox on A needed?

**Answer:** Outboxes prevent B from losing events if it crashes after commit; inboxes durably persist and deduplicate on A across retries.

**Question 10.** A provider lets partners enter arbitrary callback URLs. What major risk arises?

**Answer:** SSRF, redirects, or DNS rebinding to internal networks/metadata endpoints. Enforce HTTPS, host/IP validation, and egress controls.

**Question 11.** Receiver ACKs 204, yet downloading the report hits 503. Who must retry?

**Answer:** The receiver retries via its inbox worker per policy; the sender need not emit a new event merely because downstream processing lagged.

**Question 12.** If no webhook arrives by the end of the retry horizon, how can the job outcome be determined?

**Answer:** Call GET operation/business state or use published replay/event-list/reconciliation paths. Never assume the job failed.

## 30. Checklist for Designing Asynchronous and Webhook APIs

- [ ] `202` is interpreted as **accepted**, never `SUCCEEDED`.
- [ ] Server publishes `operationId`, `statusUrl`, and state machine.
- [ ] Acceptance persists durably per commitment before returning `202`.
- [ ] Clients separate GET status HTTP success from the job's **business status**.
- [ ] Jobs define queue budgets, execution deadlines, quotas, concurrency limits, and retention.
- [ ] Polling intervals / `Retry-After` / backoff+jitter protect status endpoints from overload.
- [ ] Webhooks are independent HTTP requests to verified subscription URLs.
- [ ] Senders publish **event types, schema versions, `eventId`, timestamps, and tenant scopes**.
- [ ] Event ID stays constant across retries; attempt IDs are separate.
- [ ] Receivers verify **raw-body signatures**, timestamps, providers, and tenants.
- [ ] Secrets are securely stored, rotated, and overlapped for finite windows.
- [ ] Body size limits, timeouts, TLS, anti-replay, and rate limits are enforced.
- [ ] Subscription callbacks guard against SSRF, internal redirects, private/link-local IPs, and DNS rebinding.
- [ ] Receivers **persist inbox durably before returning 2xx**.
- [ ] Duplicate accepted events receive idempotent ACKs without repeating business effects.
- [ ] Unique constraints / atomic inserts hold across multiple server instances.
- [ ] Business processing uses transactions and side-effect idempotency.
- [ ] Senders use outboxes or equivalent to reduce post-commit event loss.
- [ ] Retry policies explicitly define retryable statuses, max attempts, and retry horizons.
- [ ] Retries apply exponential backoff+jitter, concurrency caps, and storm protection.
- [ ] Dead-letter queues, monitoring, manual replay, and reconciliation handle exhausted retries.
- [ ] Inbox dedup retention covers retry horizons and replay windows.
- [ ] Late/out-of-order events are handled per versions, snapshot/delta rules, and business invariants.
- [ ] Authoritative GET endpoints exist with clear consistency policies.
- [ ] Webhooks carry minimal data without leaking tokens/PII in logs.
- [ ] `400`/`401`/`403`/`409`/`429`/`503` and timeouts follow contracts rather than guesswork.
- [ ] OpenAPI 3.1 documents job creation, status endpoints, and outbound webhooks.
- [ ] Tests cover lost ACKs, crashes, duplicates, out-of-order arrivals, retry expiration, signatures, and SSRF.
- [ ] Alerts watch queue age, webhook failures, inbox backlogs, DLQs, and business lag.
- [ ] Changes to event schemas, retry schedules, or 202 semantics undergo **API compatibility** review.

## 31. Conclusion and References

**Acceptance responses, slow background work, and notification retries are three parts of a single contract.** `202 Accepted` says the request was accepted for later processing without guaranteeing success. Operation resources let clients look up state; webhooks announce major changes yet may lag, drop, repeat, or reorder.

Reliable integrations require **durable job persistence**, **webhook ACKs after durable inbox writes**, **bounded retries with backoff+jitter**, **stable `eventId`s for deduplication**, **outboxes/inboxes and business idempotency**, **signatures/timestamps for source verification**, and **reconciliation paths against the source of truth**. These mechanisms reinforce one another and cannot be replaced by any single HTTP status code.

When authoring API contracts, explicitly document **states, 202/2xx semantics, retry rules, retry horizons, schemas/versions, security, tenant isolation, retention, and compatibility**. Only when both parties share that understanding do slow work and notification retries become predictable, testable, and safely recoverable.

**Guiding references:** RFC 9110 (*HTTP Semantics*, especially `202`, status codes, and `Retry-After`); RFC 9457 (*Problem Details for HTTP APIs*); RFC 9111 (*HTTP Caching*); RFC 2104 (*HMAC*); OpenAPI Specification 3.1 (especially top-level `webhooks`); CloudEvents Specification 1.0 (when using standard event envelopes); OWASP *Server-Side Request Forgery Prevention Cheat Sheet*. URIs, event types, payloads, retry schedules, signatures, and timeframes in this lesson are educational examples; confirm actual contracts and systems before implementation.
