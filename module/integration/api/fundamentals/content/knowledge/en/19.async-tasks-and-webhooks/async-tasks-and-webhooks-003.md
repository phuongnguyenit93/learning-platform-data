# Queued, Running, Succeeded, Failed, and Cancelled States

## 1. Why Does a Long-Running Task Need Its Own State Contract?

Suppose a user requests an export report covering millions of orders. The API must check permissions, query data, generate a file, save the file, and notify the result. This process can take several minutes; keeping a single HTTP connection open the entire time risks timeouts at the gateway, client, and backend systems.

Instead of waiting until the file finishes generating, the API can **accept an asynchronous task**:

```http
POST /v1/report-exports HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: export-orders-2026-11-27

{
  "type": "orders",
  "fromDate": "2026-11-01",
  "toDate": "2026-11-27",
  "format": "csv"
}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-1042
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "OP-1042",
  "status": "queued",
  "createdAt": "2026-11-27T09:00:00Z",
  "links": {
    "self": "/v1/operations/OP-1042"
  }
}
```

The client receives an **operation ID** and can track progress rather than waiting on a long response. Yet at the moment `202` arrives, the report **is not necessarily created**. The task may transition through:

```text
queued → running → succeeded
                 ↘ failed
queued/running → cancellation_requested → cancelled
                                           or succeeded / failed
```

For API integrations, statuses must be understood as a **contract about commitments and business effects**, not merely strings for rendering a progress bar.

Within the chapter **Long-Running Tasks, Asynchronous Processing, and Webhooks** of module `INTEGRATION_API_FUNDAMENTALS`, this lesson analyzes how to build state lifecycles, HTTP responses, polling, webhooks, retries, idempotency, and task cancellation. The goal is to design APIs as clear, testable, and reliably operable communication contracts between systems.

## 2. Distinguishing HTTP Request, Operation, and Business Resource

These three entities are frequently confused:

| Entity | Description | Example | Lifecycle |
| --- | --- | --- | --- |
| **HTTP request** | A single client exchange sending a message and receiving a response or network error. | `POST /report-exports`. | Milliseconds to seconds; can time out. |
| **Operation/task/job** | A logical unit of work accepted and tracked by the system. | `OP-1042` generating a report file. | Seconds to minutes/hours; may outlive the HTTP request. |
| **Business resource/result** | The object/outcome that the operation creates, modifies, or affects. | File `REPORT-18` or a refund record. | Has its own lifecycle; may outlive the operation. |

A client can send **multiple HTTP requests to look up the same operation**. An operation may create **one or more business resources**, or fail without producing the desired outcome.

### 2.1. HTTP 202 Is Not a Completion Status

Per HTTP semantics, `202 Accepted` means the request has been **accepted for processing**, but processing **has not completed and may ultimately not be carried out**. HTTP provides no automatic mechanism to "re-send a final status" for an already-issued `202` response. The API must provide an appropriate tracking mechanism, such as an operation resource or webhook.

Conversely:

- `201 Created` can be used when **a resource has truly been created**. If that resource is a pending *job*, `201` only proves the job resource was created, **not that the business result is finished**.
- `200 OK` on `GET /operations/{id}` means the status-lookup request succeeded; even when `status:"failed"`, the GET response can still be `200`.
- `204 No Content` can indicate a specific HTTP operation completed without a body, but should not replace a status resource for work still pending.

### 2.2. Do Not Conflate Operation Status With Business Status

An operation "send refund request to payment provider" may have `succeeded` because it **was sent and accepted**, while the business refund remains `pending_settlement`. If consumers read `succeeded` as "the customer received the money," the system will misreport.

The contract must specify **success of what**: generating a file, finishing batch processing, recording a payment, or final settlement. If an operation only completes an intermediate step, name and describe its postconditions accurately.

## 3. Five Basic States and Their Meanings

An approachable model consists of five states: **queued, running, succeeded, failed, cancelled**.

| State | Illustrative Machine Name | Required Commitment Meaning |
| --- | --- | --- |
| **Queued** | `queued` | The operation has been durably accepted, but primary execution has not started yet. |
| **Running** | `running` | A worker is executing, or the operation is in an incomplete processing phase by definition. |
| **Succeeded** | `succeeded` | The postconditions of **this operation** have been met per the contract. |
| **Failed** | `failed` | The operation ended without meeting postconditions; the server will no longer automatically retry this operation under current policy. |
| **Cancelled** | `cancelled` | Cancellation has taken effect to the committed extent, and no further business effects outside cancellation bounds will proceed. |

Two points to note:

1. **The names are not standard HTTP enums.** HTTP does not mandate `queued` or `running`. The API must document exact names, types, transitions, and meanings.
2. **`failed` should generally represent terminal failure**, whereas a single failed execution (*attempt*) that will soon be retried **is not yet** a terminal operation failure.

If the system wants to distinguish `pending`, `scheduled`, `retry_wait`, or `cancellation_requested`, intermediate states can be added; do not expose them casually if clients only understand the five basic states.

### 3.1. "Terminal" and "Non-Terminal" States

Under the illustrative contract:

```text
Non-terminal: queued, running, cancellation_requested
Terminal:     succeeded, failed, cancelled
```

**Terminal** means the operation has reached a final decision on its outcome. Clients generally stop continuous polling and proceed to handle the result/error, confirm, or store state.

Never automatically equate `cancelled` with `failed`. This distinction matters for UI, audits, metrics, and recovery; cancellation can be a valid user intent rather than a system failure.

## 4. State Machine Model: Which Transitions Are Allowed?

A state machine turns words like "waiting/running/done" into testable rules.

```mermaid
stateDiagram-v2
    [*] --> queued: accepted
    queued --> running: worker_start
    queued --> cancelled: cancel_before_start
    queued --> cancellation_requested: cancel_request
    running --> succeeded: commit_success
    running --> failed: terminal_error
    running --> queued: retry_scheduled
    running --> cancellation_requested: cancel_request
    cancellation_requested --> cancelled: cancellation_effective
    cancellation_requested --> succeeded: completed_before_cancel
    cancellation_requested --> failed: failed_during_cancel
    succeeded --> [*]
    failed --> [*]
    cancelled --> [*]
```

The diagram is **one illustrative design**. Not every API allows `running → queued` or `queued → cancellation_requested`. A very short operation might finish directly from `queued` if handled synchronously; another system may use `scheduled` or `finalizing`.

### 4.1. Illustrative Transition Table

| From | To | Governing Condition | Who May Execute? |
| --- | --- | --- | --- |
| None | `queued` | Authn/validation/authz pass; operation persisted durably. | API on acceptance. |
| `queued` | `running` | Worker validly claims job, not cancelled/expired, valid lease. | Scheduler/worker. |
| `running` | `succeeded` | Postconditions achieved and result evidence committed. | Worker/domain service. |
| `running` | `queued` | Retryable attempt failure; deadline/attempt budget not exhausted. | Retry policy/worker. |
| `running` | `failed` | Terminal error, retry budget exhausted, or unprocessable by domain. | Worker/reconciliation. |
| `queued` | `cancelled` | Can prevent unstarted job from running; cancel committed cleanly. | Cancellation handler. |
| `queued/running` | `cancellation_requested` | Cancel accepted, not yet guaranteed effective. | Cancellation handler. |
| `cancellation_requested` | `cancelled` | Worker stopped per commitment and handled necessary release/compensation. | Worker/coordinator. |
| `cancellation_requested` | `succeeded` | Work committed completion before cancellation took effect. | Worker; depends on contract. |

Every transition must be **guarded at the authoritative state store**, not checked in a controller and updated later.

### 4.2. What Happens Once a Terminal State Is Reached?

With an immutable terminal model:

```text
succeeded → running      // Invalid
failed → succeeded       // Invalid without a separate correction mechanism
cancelled → running      // Invalid
```

If business rules require re-running, create a **new operation** (or a new attempt before the old operation is marked terminal). If history must be corrected, record an explicit correction/reconciliation entry with a clear audit trail instead of silently reversing a terminal status.

## 5. Designing the API to Accept Tasks

### 5.1. Resource-Oriented Endpoint

```http
POST /v1/report-exports HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 1e4aa0bc-2fe1-4787-bc67-demo

{
  "type": "orders",
  "fromDate": "2026-11-01",
  "toDate": "2026-11-27",
  "format": "csv"
}
```

Suppose the server verifies export permissions and persists the operation and data needed to recover the work. When **accepting for asynchronous processing**:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-1042
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "OP-1042",
  "status": "queued",
  "createdAt": "2026-11-27T09:00:00Z",
  "statusVersion": 1,
  "links": {
    "self": "/v1/operations/OP-1042",
    "cancel": "/v1/operations/OP-1042/cancellation"
  }
}
```

`Location` here points to the **operation monitor** per API convention. This header does not define "how soon the job completes." When calling GET on that URI, the client must receive status information matching the published schema.

### 5.2. Immediately Creating a Job Resource With `201`

An API can model `POST /v1/jobs` as **immediately creating a job resource**:

```http
HTTP/1.1 201 Created
Location: /v1/jobs/J-42
Content-Type: application/json

{"id":"J-42","status":"queued"}
```

`201` is reasonable if the job resource itself has been created; `status: "queued"` makes clear the work is not yet complete. **Do not conclude that every async task must return 202.** Choose HTTP semantics according to the resource and actual commitment.

### 5.3. A Job Must Not Be Falsely "Accepted" When Persistence Fails

If the server returns `202` while the operation resides only in memory and vanishes on a process crash, the consumer may never find `OP-1042`. When the contract promises durable acceptance, the provider must persist enough data to recover before acknowledging, e.g., a transaction creating the operation + outbox/queue-intent.

If admission control sees the queue is full before accepting the request, reject appropriately (`429`/`503` depending on source) rather than returning `202` and silently dropping the work.

## 6. Status Resource: A Stable Representation Across Every Phase

An illustrative contract:

```json
{
  "id": "OP-1042",
  "kind": "orders_export",
  "status": "running",
  "statusVersion": 4,
  "createdAt": "2026-11-27T09:00:00Z",
  "startedAt": "2026-11-27T09:00:20Z",
  "finishedAt": null,
  "progress": {
    "completedUnits": 4000,
    "totalUnits": 10000,
    "unit": "orders",
    "percent": 40
  },
  "attempt": 1,
  "links": {
    "self": "/v1/operations/OP-1042",
    "cancel": "/v1/operations/OP-1042/cancellation"
  }
}
```

Status is more than `status`; consumers also need **identity, operation type, timestamps, results/errors, and action links**. However, each added field must have a clear meaning and access policy.

| Field | Contract Meaning | Notes |
| --- | --- | --- |
| `id` | Identifies one logical operation. | Never use sequential IDs in place of authorization. |
| `kind` | Type of work. | Helps consumers choose UI and result schemas. |
| `status` | Current canonical status. | Enums and transitions must be published. |
| `statusVersion` | Monotonically increasing version committed with status/monitor updates. | Prevents backward or out-of-order updates. |
| `createdAt` | Time the operation was recorded. | Server-side UTC and RFC 3339. |
| `startedAt` | Time processing started per definition. | May be empty while queued; retries may need separate timestamps. |
| `finishedAt` | Time terminal status was recorded. | Not necessarily when the customer receives a webhook. |
| `progress` | Estimated progress or completed units. | Do not promise 100% accuracy if only heuristic. |
| `attempt` | Worker execution count for the operation. | Not how many HTTP requests the client sent. |
| `result`/`links.result` | Result or URI to download/lookup result. | Present only when appropriate; must authorize. |
| `error` | Filtered failure reason. | Must not contain stack traces, tokens, or PII. |
| `links.cancel` | Capability to request cancellation per contract. | Presence of the link does not bypass permission and state checks. |

### 6.1. Distinguishing Absent Fields, `null`, and Real Values

`finishedAt: null` while running means "no finish timestamp yet" if defined so by the schema. Omitting `result` may mean it has not succeeded or is excluded from the projection; clients should not infer `result:null` always means failure. For `error`, it is best to return the error structure only on `failed` and set clear rules for `cancelled`.

### 6.2. Design Around Consistent Snapshots

Never return `status:"succeeded"` with `finishedAt:null` and an unready `result` because three fields came from different caches, unless the contract deliberately supports such consistency and documents it clearly. At minimum, the operation monitor should represent **a coherent snapshot** of committed status and metadata.

## 7. Waiting States: Accepted, Pending, Queued, and Scheduled

These terms frequently appear in UIs yet are not strictly synonymous:

- **`accepted`:** the API accepted the work; may denote the **acceptance event** rather than a long-lived state.
- **`pending`:** broad "not finished yet"; too vague if used for both awaiting resource allocation and awaiting user action.
- **`queued`:** placed into the processing pipeline awaiting a worker; the contract must state whether the job is durably persisted.
- **`scheduled`:** set to run after a specific timestamp, not waiting immediately.
- **`retry_wait` or `delayed`:** an attempt failed and is waiting out backoff; the operation is not terminal.

If the API exposes only the five basic states, it can group `scheduled`/`retry_wait` under `queued` while adding:

```json
{
  "status": "queued",
  "reasonCode": "RETRY_BACKOFF",
  "nextAttemptAt": "2026-11-27T09:06:00Z"
}
```

`nextAttemptAt` is the **provider's scheduling estimate**, not an SLA and not a mandatory HTTP `Retry-After`. A provider might choose not to disclose waiting reasons for security or scheduler volatility reasons.

### 7.1. Do Not Say "Processing Started" While Still in Queue

If the UI displays "Processing 70%" before a worker has even picked up the task, users are misled. `queued` can report an **estimated queue position**, but queues and priorities shift constantly, so queue position must never serve as a completion-time promise.

### 7.2. Full Queue: Accepted Differs From Rejected

If a job has not been durably persisted, return a rejection response like `429` (caller exceeded rate/quota) or `503` (service-wide intake capacity exhausted). Never return `202` and hand out an unqueryable job ID.

## 8. Running State: One Operation Can Have Multiple Attempts

`running` can span reading data, calling downstream services, computing, uploading, and finalizing. One worker attempt hitting a network error does not necessarily mean the **logical operation** terminally failed.

```text
09:00:00 queued, attempt=0
09:00:20 running, attempt=1
09:01:10 transient connection error → queued, nextAttemptAt=09:02
09:02:00 running, attempt=2
09:02:30 succeeded, finishedAt=09:02:30
```

This is **one successful operation with two attempts**, not two independent operations. Clients must not send a new `POST` just because the attempt counter increased.

### 8.1. Lease/Heartbeat and Dead Workers

A scheduler can grant a **lease** to a worker claiming a job. The worker renews a heartbeat; if the lease expires, the system can let another worker reclaim the work.

| Issue | Required Rule |
| --- | --- |
| Worker A stops | Job must be recoverable after lease/deadline expiration. |
| Worker A is alive but network is slow | Worker B may reclaim; require a **fencing token/version** so A cannot write stale results. |
| Two attempts overlap | Must protect business side effects, not just status. |
| Delayed heartbeat | Do not mark terminal `failed` on a single missed beat; define a policy. |
| Attempt exceeds deadline | Timeout/retry or terminal fail depending on budget. |

### 8.2. Do Not Let Stale Workers Resurrect Terminal States

If a user already cancelled a job and old worker A wakes up after a timeout trying to write `running` or `succeeded`, storage must reject invalid transitions via expected version/lease tokens. If an external side effect already committed irreversibly, status must reflect reality; never write a "pretty cancelled" to mask an irreversible success.

## 9. Succeeded State: Describing Postconditions, Not Just Function Return

An export can be `succeeded` when:

1. The dataset was queried under published permissions/snapshots.
2. The file was created, verified, and stored at an authoritative location.
3. Result metadata and download permissions were committed.
4. The operation monitor points to a result accessible under the contract.

```http
GET /v1/operations/OP-1042 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "op-1042-v7"

{
  "id": "OP-1042",
  "status": "succeeded",
  "statusVersion": 7,
  "createdAt": "2026-11-27T09:00:00Z",
  "finishedAt": "2026-11-27T09:05:30Z",
  "result": {
    "reportId": "REPORT-18",
    "format": "csv"
  },
  "links": {
    "self": "/v1/operations/OP-1042",
    "result": "/v1/reports/REPORT-18/download"
  }
}
```

The result URI has **its own access controls**. If using signed download URLs, enforce TTLs, narrow scopes, and avoid logging; never assume anyone possessing the link in the response is allowed to download.

### 9.1. Task `succeeded` Does Not Guarantee the Consumer Received the Webhook

Webhook delivery is a **separate process**. A job might succeed at 09:05 while webhook delivery fails a few times and finally succeeds at 09:10. Never revert job status from `succeeded` back to `running` merely because the callback has not been delivered yet.

### 9.2. Partial Success

If a job processes 1,000 items and 900 succeed, do not ambiguously record `succeeded`. Choose:

- **All-or-nothing:** if any item fails, the operation becomes `failed` and rolls back/compensates per contract.
- **Best-effort batch:** operation `succeeded` means "finished scanning batch," while `result` distinguishes 900 succeeded / 100 failed.
- **Partial terminal status:** add `partially_succeeded` if the application truly needs it and clients are prepared to handle it.

There is no universal rule; what matters is **verifiable postconditions and non-misleading responses**.

## 10. Failed State: Attempt Failure Differs From Operation Terminal Failure

`failed` should inform consumers that automatic progress on this operation has ceased under the current workflow, or that the contracted outcome cannot be achieved.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "OP-1042",
  "status": "failed",
  "statusVersion": 8,
  "finishedAt": "2026-11-27T09:07:00Z",
  "attempt": 3,
  "error": {
    "code": "EXPORT_SOURCE_UNAVAILABLE",
    "message": "Unable to complete report export.",
    "retryableByClient": false
  }
}
```

**`HTTP 200` here is the result of GET operation, not the success of the export.** `retryableByClient` is an illustrative extension: clients should not infer from a single boolean that re-sending `POST` is safe. Consider permissions, idempotency, business effects, and supported restart workflows.

### 10.1. Classifying Root Causes

| Cause | Internally Handleable? | When Does It Become Terminal `failed`? |
| --- | --- | --- |
| Flaky upstream connection | Retry backoff, circuit breaker. | Deadline or retry budget exhausted. |
| Insufficient permission to read data | Can stop immediately. | Permissions gone and no valid path to proceed. |
| Business input became invalid | Reconcile/reject if invariants fail. | Final conclusion reached for the operation. |
| Worker crash | Reclaim via lease, re-run safely. | Not terminal by default if recoverable. |
| External action in unknown state | Query external status or reconcile. | Only after reliable determination; do not mark "failed" on a single timeout. |
| Related resource TTL expired | Policy-specific. | Can no longer complete according to contract. |

### 10.2. Avoid Exposing Internal Details

Never place `stackTrace`, SQL, tokens, emails, payment details, or internal hostnames in public `error` objects. Use stable `code` values, safe messages, and `requestId`/`operationId` for authorized operations teams to look up logs.

### 10.3. `failed` Does Not Mean All Side Effects Were Reversed

A batch might send 30 emails and fail on the 31st. If the operation becomes `failed`, those 30 emails **cannot be recalled**. The contract must describe partial effects, compensation, or access to per-item results. For money/ledgers, never claim a settled transaction rolled back merely because orchestration failed later.

## 11. Cancelled State: A Cancel Request Is Not a Cancel Outcome

A client wants to stop a running export:

```http
POST /v1/operations/OP-1042/cancellation HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{"reason":"user_requested"}
```

The server may **accept the request** while a worker is still writing a file or calling downstream services. If stopping is not yet confirmed:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-1042
Content-Type: application/json

{
  "id": "OP-1042",
  "status": "cancellation_requested",
  "statusVersion": 5
}
```

Once effective:

```json
{
  "id": "OP-1042",
  "status": "cancelled",
  "statusVersion": 6,
  "finishedAt": "2026-11-27T09:03:00Z",
  "cancellation": {
    "requestedAt": "2026-11-27T09:02:50Z",
    "effectiveAt": "2026-11-27T09:03:00Z"
  }
}
```

### 11.1. Levels of Cancellation Commitment

| Cancellation Level | What Does the System Promise? | Example |
| --- | --- | --- |
| **Best-effort cancellation** | Will try to halt unstarted steps; may complete before cancellation processes. | Nearly-done export; file compression does not stop immediately. |
| **Cooperative cancellation** | Worker checks cancel flag at checkpoints and stops safely. | Paginated batch processing with checkpoints. |
| **Compensating cancellation** | Some effects already created, so workflow executes compensating actions. | Inventory reserved, must release reservation. |
| **Non-cancellable phase** | After commit/cutoff, this operation cannot be cancelled. | Payment settled; must create a new business refund. |

**Never promise "cancelled = nothing ever happened"** if the operation emitted irreversible side effects. Specify which checkpoints can stop, which effects remain, and when cancellation counts as successful.

### 11.2. Canceling a Task Does Not Mean Deleting the Monitor

`DELETE /operations/{id}` can mean deleting the operation resource/metadata, **not automatically requesting task cancellation**. If an API uses DELETE to request cancellation, publish its semantics clearly; for stateful workflows with side effects, `POST /operations/{id}/cancellation` or a cancellation subresource is usually less ambiguous.

## 12. Races Between Succeeded, Failed, and Cancelled

A scenario:

```text
T1 worker is finishing file upload
T2 user sends cancel
T3 worker commits result
T4 cancel handler reads state
```

If the worker and cancel handler act concurrently without concurrency control, the API could return `cancelled` even though the file exists and a `succeeded` webhook was emitted.

### 12.1. Conflict-Handling Table

| Authoritative Status at Cancel Handling | Potentially Appropriate Response | Notes |
| --- | --- | --- |
| `queued`, unclaimed by worker | Atomically transition to `cancelled`; return `200`/`202` per contract. | Terminal only after ensuring no worker can start it. |
| `running`, still stoppable | Write `cancellation_requested`, return `202`. | Cancellation not yet guaranteed. |
| `succeeded` | `409 Conflict` or `200` describing completion per contract. | Do not say "cancelled" if result already committed. |
| `failed` | `409` or return existing terminal status. | Do not turn failed into cancelled without a specific business reason. |
| `cancelled` | Return cancelled status per contract (idempotent cancel request). | Do not trigger duplicate cancellation effects. |
| `cancellation_requested` | Return cancellation-in-progress status. | Do not duplicate compensation. |

### 12.2. A Conditional Update Step

```sql
UPDATE operations
SET status = 'cancellation_requested',
    status_version = status_version + 1,
    cancellation_requested_at = CURRENT_TIMESTAMP
WHERE id = :operation_id
  AND tenant_id = :trusted_tenant_id
  AND status IN ('queued', 'running')
  AND status_version = :expected_version;
```

This statement is meaningful only when transaction/DB isolation truly protects state. After **0 rows** updated, re-read status with proper authorization and decide the response. If the implementation allows cancelling `queued` directly, logic must block workers from claiming it concurrently. If work was already dispatched to an external provider, check whether compensation/suspension is supported there.

### 12.3. Stale Workers and Fencing

A worker may hold stale data in memory, especially after a lease expires. A completion handler must verify the expected version/lease token and check cancellation policy. However, if an irreversible external side effect already committed, do not simply block the status update and consider it done: reconcile with the authoritative source and bring the operation to an outcome reflecting reality.

## 13. HTTP Errors When Requesting Cancellation or Interacting With Status

| Scenario | Illustrative Status | Handling Guidance |
| --- | --- | --- |
| Cancel request accepted, not yet effective | `202 Accepted` | Track monitor; `cancellation_requested`. |
| Synchronous cancel succeeded with representation | `200 OK` | Return `cancelled` with version. |
| Synchronous cancel succeeded, no body | `204 No Content` | Client GETs monitor for status if needed. |
| Operation already succeeded and non-cancellable | `409 Conflict` | Refresh state; use separate compensating workflow if needed. |
| Monitor version changed, `If-Match` stale | `412 Precondition Failed` | Re-fetch and reconsider. |
| API requires precondition but missing | `428 Precondition Required` | Add proper conditional header. |
| Operation missing / undisclosed | `404 Not Found` | Do not enumerate IDs/tenants. |
| Monitor expired retention and intentionally purged | `410 Gone` when known and disclosable | Not every deletion requires `410`. |
| Unauthenticated or unauthorized caller | `401`/`403` per policy | Separate token issues from authorization. |
| Quota exceeded or system overloaded | `429`/`503` | Bounded backoff and retry. |

These choices are **not automatically dictated by HTTP**. An API may choose an idempotent `200` response when cancelling an already-cancelled/succeeded operation to simplify consumer synchronization, provided it never misstates the outcome. What is mandatory by design is that status code, state, and side effects **align under a single contract**.

## 14. Internal Retries, Client Retries, and Operation Identity

Separate three kinds of repetition:

1. **Client retries the operation-creation HTTP request** when a response is lost.
2. **Scheduler/worker retries an attempt** due to internal errors.
3. **Webhook sender retries delivery** because the consumer callback endpoint has not ACKed.

None of these should spuriously create **three new operations**.

### 14.1. Idempotency When Creating Tasks

A client resends:

```http
POST /v1/report-exports HTTP/1.1
Idempotency-Key: export-orders-2026-11-27
Content-Type: application/json

{"type":"orders","fromDate":"2026-11-01","toDate":"2026-11-27","format":"csv"}
```

Under the illustrative contract, the same key within scope and **the same request fingerprint** should return a reference to **the same `OP-1042`**, rather than creating two independent exports. If the same key has a different payload, return an error with a stable code, commonly `409` per API design.

| Idempotency Rule | What Must Be Specified |
| --- | --- |
| Identity/scope | Which tenant/client/endpoint shares the key space? |
| Key format | Characters/length; keys must have sufficient entropy or be scope-bound. |
| Fingerprint | Which method, URI, body, and parameters must remain identical? |
| TTL | How long does the server remember the key, and what happens after TTL? |
| Concurrency | How are two nearly simultaneous POSTs with the same key atomically deduplicated? |
| Replay | Does the server return the old `202`, current operation, or resource/result URL? |
| Cancelled/completed | Do retries with the same key still point to the old operation even after cancelled/failed/succeeded? |

**The same key does not protect all worker effects.** Outbox/inbox patterns, unique constraints, and idempotency when calling external providers must still be designed separately.

### 14.2. Do Not Infer Failure From Timeouts

```text
Client → POST export
Server → commits operation OP-1042
Gateway → loses 202 response
Client → times out
```

The client **does not know** whether the request was accepted. Reuse the same idempotency key and query the operation/status per the API contract instead of generating a new key. For payments/refunds, changing keys on retries after timeouts can cause duplicate financial effects.

### 14.3. Attempt Retries Do Not Revert Operations to Terminal Failure

If a worker hits a transient error but still has retry budget, keep status `queued` with `reasonCode=RETRY_BACKOFF` or add `retrying`. Never mark terminal `failed` and silently flip back to `running` if the contract states terminal statuses are immutable.

## 15. Polling: Tracking Operations Without Causing Request Storms

A polling flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant W as Worker
    C->>A: POST /report-exports
    A-->>C: 202 + Location: /operations/OP-1042
    C->>A: GET /operations/OP-1042
    A-->>C: 200 queued
    W->>A: Update running
    C->>A: GET /operations/OP-1042
    A-->>C: 200 running
    W->>A: Commit result, succeeded
    C->>A: GET /operations/OP-1042
    A-->>C: 200 succeeded + result link
```

### 15.1. What the Polling Contract Should Define

- Operation monitor URI obtained from `Location` or `links.self`; use only URLs/hosts supplied by the trusted service.
- Allowed queries, rate limits, cache behavior, and auth/tenant scope.
- How to detect terminal states and when to stop polling.
- Appropriate client timeout/deadline if the operation takes longer than expected.
- On `429`/`503`, clients should use `Retry-After` and jittered backoff to avoid synchronized retries.
- If a token expires mid-way, consumers obtain fresh credentials via the authorized flow without losing the operation ID.
- If the status endpoint returns `404`/`410` after retention, whether another lookup mechanism exists for the business result.

### 15.2. Using Conditional GET to Reduce Load

If the monitor returns an ETag:

```http
GET /v1/operations/OP-1042 HTTP/1.1
Authorization: Bearer <access-token>
If-None-Match: "op-1042-v4"
```

When the authorized representation has not changed, the server can return:

```http
HTTP/1.1 304 Not Modified
ETag: "op-1042-v4"
Cache-Control: private, no-cache
```

`304` is a conditional GET result, **not "operation completed."** Clients reuse the appropriately stored representation. Always check authorization before returning `304`; never leak validators for another tenant's operation.

**Do not confuse `no-cache` with `no-store`:** `no-cache` allows storing a response subject to revalidation; `no-store` forbids storing the response under cache semantics. If data is sensitive and policy forbids client caching, use `no-store`; in that case, conditional revalidation depends on whether the client holds a valid cached representation. Pick one consistent policy instead of emitting contradictory headers.

### 15.3. Throttling Polling

Clients should generally wait between requests and lengthen intervals as operations run longer. `Retry-After`, when present on `429`/`503`, is a directive to respect; an API can also **publish its own polling interval** in the body or docs. Never assume `Retry-After` is mandatory on `202` or treat it as an SLA for job completion.

Set an **overall deadline** for the UX/request workflow, but do not automatically issue a cancel command just because the user closed a screen or the client stopped polling. Operations can continue running independently.

## 16. Webhooks: State-Change Notifications Do Not Replace the Source of Truth

If a consumer exposes a public callback endpoint, the provider can send webhooks on state transitions instead of requiring continuous polling. An illustrative message:

```http
POST /integrations/orders-webhook HTTP/1.1
Host: partner.example.net
Content-Type: application/json
X-Webhook-Event-Id: evt-701
X-Webhook-Timestamp: 1795770350
X-Webhook-Signature: <signature-example>

{
  "eventId": "evt-701",
  "eventType": "operation.succeeded",
  "occurredAt": "2026-11-27T09:05:30Z",
  "operation": {
    "id": "OP-1042",
    "kind": "orders_export",
    "status": "succeeded",
    "statusVersion": 7
  }
}
```

**Header names and JSON schemas here are illustrative conventions**, not a mandatory webhook format for all APIs. `X-Webhook-Timestamp` in this example uses hypothetical Unix epoch seconds; real implementations must publish units, signing methods, and canonical inputs. The placeholder value is not a valid signature.

### 16.1. Webhook Delivery Is Not Job Status

```text
09:05:30 Job OP-1042 transitions to succeeded (committed)
09:05:31 Publisher sends evt-701
09:05:36 Consumer times out, provider unsure if received
09:06:00 Provider resends evt-701
09:06:02 Consumer ACKs successfully
```

The operation **remained succeeded** at all four timestamps. A webhook sender failing does not mean the export must become `failed`. If the system needs to track notification delivery, maintain a **delivery status** separate from operation status.

### 16.2. Delivery Can Be Duplicated or Out of Order

Never assume callbacks are delivered exactly once or strictly in state order. Consumers need to:

- Store `eventId` within sender scope to deduplicate.
- Compare `statusVersion` or per-operation version when updating projections.
- If an older `operation.running` arrives after `operation.succeeded`, **do not resurrect/regress the operation**.
- Use `GET /operations/{id}` as the authoritative source when reconciliation is needed.
- ACK quickly after safely persisting the event; execute business work in a worker if appropriate.

Providers need bounded retries, exponential backoff, dead-letter/reconciliation, and delivery failure observability. An HTTP `2xx` from a callback only proves ACK under the webhook contract; it **does not guarantee the consumer finished business processing**.

### 16.3. Webhook Safety

Receivers should verify origin and integrity: a common approach is an HMAC signature over the **raw request body** plus timestamp/metadata defined by the protocol. Verify signatures using constant-time comparison, enforce timestamp age / replay windows, TLS, secret rotation, and sender authorization.

Never parse JSON and re-serialize it before signing/verifying, because whitespace or property normalization can alter the signed bytes. Never trust externally sent ID/status headers prior to signature/authentication verification. Avoid putting raw access tokens, emails/addresses, or sensitive results in payloads when consumers only need an operation ID and status.

## 17. Durable State Storage and Atomic Processing

A minimal storage model:

```sql
CREATE TABLE operations (
  id VARCHAR(100) PRIMARY KEY,
  tenant_id VARCHAR(100) NOT NULL,
  kind VARCHAR(80) NOT NULL,
  status VARCHAR(40) NOT NULL,
  status_version BIGINT NOT NULL,
  request_fingerprint VARCHAR(128) NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE NOT NULL,
  started_at TIMESTAMP WITH TIME ZONE NULL,
  finished_at TIMESTAMP WITH TIME ZONE NULL,
  next_attempt_at TIMESTAMP WITH TIME ZONE NULL,
  attempt_count INTEGER NOT NULL DEFAULT 0,
  result_ref VARCHAR(200) NULL,
  public_error_code VARCHAR(120) NULL
);

CREATE TABLE operation_keys (
  tenant_id VARCHAR(100) NOT NULL,
  operation_type VARCHAR(80) NOT NULL,
  idempotency_key VARCHAR(255) NOT NULL,
  operation_id VARCHAR(100) NOT NULL,
  request_fingerprint VARCHAR(128) NOT NULL,
  PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);
```

This schema is **for teaching only**: it omits all FKs, checks, indexes, lease/fencing, retention, authorization, encryption, and transaction constraints. Production must explicitly enforce valid statuses and transition guards.

### 17.1. Acceptance and Enqueue Need the Same Durable Commitment

A common race:

```text
1. INSERT operation status=queued into DB
2. COMMIT
3. Publish queue message
4. Process crashes before step 3
```

Clients see the operation `queued` while no worker ever receives it. One mitigation pattern is the **transactional outbox**:

```text
BEGIN TRANSACTION
  INSERT operation
  INSERT operation-idempotency-key record
  INSERT outbox event TaskRequested
COMMIT

Separate publisher reads outbox and delivers event to worker queue
```

If the publisher delivers a duplicate message on a lost ACK, the consumer must deduplicate/fence so effects are not doubled. An outbox solves atomicity between **the database record and the publish intent** within one DB transaction; it does not magically make brokers or external side effects exactly-once.

### 17.2. Conditional Completion at Commit

One way to guard completion from a worker:

```sql
UPDATE operations
SET status = 'succeeded',
    status_version = status_version + 1,
    finished_at = CURRENT_TIMESTAMP,
    result_ref = :result_ref
WHERE id = :operation_id
  AND tenant_id = :tenant_id
  AND status = 'running'
  AND status_version = :expected_version
  AND lease_token = :current_lease_token;
```

This is a **structural example**: `lease_token` must exist in the production schema even though it was omitted from the simplified table above. If the UPDATE affects **0 rows**, the worker must not emit `operation.succeeded`; it must inspect whether the operation was cancelled, version moved, or lease expired.

To ensure webhooks are published only after completion commits, write the **outbox event in the same transaction** as the status and result reference update. Avoid publishing success before commit and rolling back later, which makes consumers believe a state that never existed.

## 18. Consistency Across Status, Results, and Notifications

At least three related pieces of data exist:

1. **Operation monitor:** `status`, version, timestamps, and error.
2. **Business result:** generated file, refund, payment, shipment, or report.
3. **Notification delivery:** webhook/outbox/inbox delivery and ACK status.

They do not necessarily become visible simultaneously across all systems.

### 18.1. Choose the Authoritative Source Explicitly

For instance, if `succeeded` means "file is downloadable," the server must commit terminal status only after the file is durable and its download reference is accessible per policy. If the file was only uploaded to temporary storage awaiting an antivirus scan, status may remain `running` or `finalizing` until the postcondition holds.

For payments, `succeeded` may mean only "payment authorization received," while final settlement is reflected by the `payment` resource. **Operation names should help readers understand the postconditions.**

### 18.2. Snapshots and Versions Prevent Backward Display

Suppose a client receives:

```text
Webhook evt-11: OP-1042 running, statusVersion=6
GET operation:   OP-1042 succeeded, statusVersion=7
Webhook evt-12: OP-1042 queued, statusVersion=4 (delayed delivery)
```

The client should keep the newest snapshot `version=7` and ignore older versions. If versions are not guaranteed monotonically sequential or span multiple partitions, use another ordering/causality rule; **never rely on client timestamps to decide order** due to clock skew.

### 18.3. Terminal Status Differs From Expired Result Status

An export may have `succeeded`, yet its download file expired after seven days. **There is no need to change the operation to `failed`** to express this. The download resource has its own retention, e.g., returning `410 Gone` or `404` per contract; the monitor can store `resultExpiredAt`/`resultAvailable` if consumers need it.

## 19. Safe Cancellation: Checkpoints, Cleanup, and Compensation

Cancellation is not an exception thrown arbitrarily at any instant. It requires **safe boundaries**.

### 19.1. A Step-by-Step Export

```text
Step 1: authorize + snapshot query
Step 2: read pages
Step 3: write temporary CSV
Step 4: finalize/upload
Step 5: publish report reference
```

If cancel arrives during step 2, the worker can stop at the end of a page, delete the temp file, and commit `cancelled`. If the cancel request arrives after step 5, the file is already available and the operation can be `succeeded`; deleting the file requires a separate cleanup operation.

### 19.2. Irreversible Side Effects

With `POST /refunds`, if the payment provider already executed the refund, calling cancel **cannot return money back to the previous state**. Distinguish orchestration cancellation from business adjustment/recovery.

| Stage | How Can It Be Cancelled? |
| --- | --- |
| Downstream request not sent yet | Stop, release hold/reservation if any. |
| Sent, status unknown | Reconcile before deciding; do not assume downstream did not receive it. |
| Pending, provider supports cancel | Send cancellation with separate idempotency and track confirmation. |
| Irreversibly settled/committed | Never falsely record cancelled; use a new refund/adjustment workflow if business rules permit. |

### 19.3. Cancellation SLA

If a product promises "cancels within 10 seconds," define the start point, end point, applicable operation types, and non-cancellable phase exceptions. Accepting a cancel request in 10 seconds **differs** from halting business effects within 10 seconds.

## 20. HTTP Error Contract and Problem Details

Endpoints for creating operations, reading status, and requesting cancellation typically produce different errors:

| Scenario | Usually Appropriate HTTP Status | Client Handling |
| --- | --- | --- |
| Invalid JSON/request | `400`, or `422` for semantic errors per contract | Fix input, do not retry unchanged request. |
| No valid token | `401 Unauthorized` | Obtain credentials via authorized flow. |
| Insufficient permission to create/read/cancel | `403 Forbidden` or `404` hiding existence per policy | Do not bypass permissions. |
| Operation ID not found | `404 Not Found` | Check ID; do not probe other tenants. |
| Resource had history, expired retention, and is gone | `410 Gone` if server knows and chooses to disclose | Handle expiry. |
| Cancel operation past point of no return | `409 Conflict` | Read current status; choose another workflow. |
| Stale `If-Match` | `412 Precondition Failed` | Re-fetch and decide again. |
| Missing required precondition | `428 Precondition Required` | Provide proper validator. |
| Duplicate key with different payload | `409` per contract | Do not treat as replay of same operation. |
| Exceeded request/queue quota per client | `429 Too Many Requests` | Follow `Retry-After`, backoff/defer. |
| Service temporarily overloaded | `503 Service Unavailable` | Backoff, preserve operation identity. |
| Gateway timeout after POST | `504 Gateway Timeout` or no HTTP response | Request may still have committed; reconcile by key. |

### 20.1. Problem Details When Cancellation Is Disallowed

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.shop.example/problems/operation-not-cancellable",
  "title": "Cannot cancel task in its current state",
  "status": 409,
  "code": "OPERATION_NOT_CANCELLABLE",
  "operationId": "OP-1042"
}
```

`code` and `operationId` are **API extensions**, not mandatory members of RFC 9457. Never return reasons like "operation belongs to another customer processing a refund" if the caller is unauthorized to know the ID, state, or business effect.

### 20.2. Monitor GET Errors Differ From Business Errors Inside the Monitor

`GET /operations/OP-1042` returning `HTTP 200` with `status:"failed"` is a successful lookup response. `GET` returning `HTTP 503` is a failure **to query the monitor at that moment**; never mark `status:"failed"` on the operation based on a lookup error.

## 21. Authorization and Privacy Across the Entire Lifecycle

An operation ID is not a credential. Even if IDs are sufficiently random, the resource server must still:

1. Verify credentials and audience.
2. Bind the operation to authorized tenants, owners, and actors.
3. Authorize **create, track, view result, and cancel** separately.
4. Prevent status, errors, or progress from leaking another tenant's data.
5. Protect downloaded results, signed URLs, and retention.
6. Enforce quotas on polling, creation, cancellation, and callback retries.

### 21.1. Do Not Let Operation Status Become a Business Enumeration Channel

When unauthorized, returning `404` per policy can hide existence. Never return `409 OPERATION_ALREADY_SUCCEEDED` for another user's operation: doing so leaks its state. Fields like `rowsProcessed`, `fileSize`, `errorDetails`, and `resultUri` can also be sensitive.

### 21.2. Webhook Callbacks Are Dangerous Input/Output Without Controls

If an API lets clients register callback URLs, the provider must mitigate **SSRF**: never arbitrarily call localhost, metadata endpoints, internal addresses, or unsafe redirects; use allowlists and egress policies, architecture-appropriate DNS/IP validation, and TLS. Manage per-subscription secrets, sign payloads, avoid logging credentials, and bound retries/delivery sizes.

At the same time, receivers must not trust any webhook solely because it looks valid. Enforce signature verification, replay protection, subscription scoping, event-type allowlists, and deduplication.

### 21.3. Operation Results and Changing Permission Scopes

If a user loses data-read permissions after an export is created, do not assume `GET /reports/REPORT-18/download` stays allowed forever just because the link appeared in the monitor. Define the policy: whether permissions are checked at snapshot creation or at download time, whether files/tokens are revoked on role changes, and how offline exports are handled.

## 22. Monitor Retention, Terminal States, and Compatibility

Operation resources and business results can have different retention periods:

| Data | Retention Meaning | Consumer Impact |
| --- | --- | --- |
| Operation monitor | Retained for clients to query status, errors, and audit. | After TTL, `GET /operations/{id}` may return `404`/`410`. |
| Idempotency key record | Prevents duplicate POST retries within a published window. | After TTL, resending the same key may create a new operation. |
| File/result | Needed to download or query outcomes. | May expire earlier or later than the monitor. |
| Webhook delivery record | Retry/reconciliation of callback status. | Clients should not be forced to rely solely on webhooks to learn job success. |
| Audit/traces | Supports compliance and investigation. | Dedicated access and retention policies, avoiding excess PII. |

A terminal response can indicate:

```json
{
  "id": "OP-1042",
  "status": "succeeded",
  "finishedAt": "2026-11-27T09:05:30Z",
  "monitorExpiresAt": "2026-12-04T09:05:30Z",
  "result": {
    "downloadAvailableUntil": "2026-11-30T09:05:30Z"
  }
}
```

These timeframes are **illustrative policies only**. There is no universal HTTP retention standard for async operations. Align TTLs across idempotency, callback retries, and the window callers need to recover from disconnects.

### 22.1. Changing State Enums Affects SDKs

Older clients recognizing only `queued`, `running`, `succeeded`, `failed`, and `cancelled` can crash if the server suddenly adds `cancellation_requested` or `partially_succeeded`. Publish compatibility rules, version enums, or define unknown-state handling (treating unknown values as non-terminal/unknown under a safe policy rather than assuming success).

### 22.2. Do Not Turn `failed` Into Retryable Post-Release Without Notice

If `failed` was previously terminal and a new release starts retrying and flipping `failed → running`, older clients will have stopped polling and may report inaccurate results. Better to separate `retry_wait` from terminal failure and keep terminal semantics stable.

## 23. OpenAPI 3.1: Describing the Complete Operation Lifecycle

The specification below focuses on **modeling**: creating a report export, reading the monitor, requesting cancellation, and interpreting terminal status. Production requires full OAuth flows, tenant policies, error catalogs, and TTLs.

```yaml
openapi: 3.1.0
info:
  title: Async Report Export API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateExport:
      type: object
      additionalProperties: false
      required: [type, fromDate, toDate, format]
      properties:
        type:
          type: string
          enum: [orders]
        fromDate:
          type: string
          format: date
        toDate:
          type: string
          format: date
        format:
          type: string
          enum: [csv]
    Operation:
      type: object
      required: [id, kind, status, statusVersion, createdAt, links]
      properties:
        id:
          type: string
        kind:
          type: string
          enum: [orders_export]
        status:
          type: string
          enum:
            - queued
            - running
            - cancellation_requested
            - succeeded
            - failed
            - cancelled
        statusVersion:
          type: integer
          minimum: 1
        createdAt:
          type: string
          format: date-time
        startedAt:
          type: [string, "null"]
          format: date-time
        finishedAt:
          type: [string, "null"]
          format: date-time
        progress:
          type: object
          properties:
            completedUnits:
              type: integer
              minimum: 0
            totalUnits:
              type: [integer, "null"]
              minimum: 0
            unit:
              type: string
            percent:
              type: [number, "null"]
              minimum: 0
              maximum: 100
        result:
          type: object
          properties:
            reportId:
              type: string
        error:
          $ref: "#/components/schemas/OperationError"
        links:
          type: object
          required: [self]
          properties:
            self:
              type: string
              format: uri-reference
            result:
              type: string
              format: uri-reference
            cancel:
              type: string
              format: uri-reference
    OperationError:
      type: object
      required: [code, message]
      properties:
        code:
          type: string
        message:
          type: string
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
paths:
  /report-exports:
    post:
      summary: Accept an asynchronous report export request
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
          description: >
            Within tenant/operation scope, one key and fingerprint
            will not create another logical operation during the contract TTL.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateExport"
      responses:
        "202":
          description: Operation accepted; not yet complete
          headers:
            Location:
              description: URI for tracking the operation
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "400":
          description: Invalid input
        "409":
          description: Idempotency key already used for a different request
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "429":
          description: Operation creation quota exceeded
        "503":
          description: System unable to durably accept
  /operations/{operationId}:
    get:
      summary: Read operation status
      security:
        - bearerAuth: []
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
        - name: If-None-Match
          in: header
          schema:
            type: string
          description: Revalidate cached operation representation if allowed
      responses:
        "200":
          description: Current monitor status even when failed/cancelled
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "304":
          description: Cached representation still valid, no body
        "401":
          description: Unauthenticated
        "404":
          description: Not found or undisclosed
        "410":
          description: Monitor retention expired, if disclosed by API
  /operations/{operationId}/cancellation:
    post:
      summary: Request cancellation of operation if still possible
      security:
        - bearerAuth: []
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Effective representation returned when processed immediately
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "202":
          description: Cancellation accepted, completion of cancellation not yet confirmed
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "409":
          description: Operation cannot be cancelled in its current state
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "404":
          description: Operation not found or undisclosed
```

### 23.1. What OpenAPI Does Not Automatically Guarantee

Schemas do not enforce **valid state transitions, operation viewing permissions, retention, locking/fencing, webhook signatures, idempotency, atomic outboxes, or SLOs**. Behavioral documentation and contract/integration tests are required. If `status` enums drive code generation, consumers need compatibility plans for new states.

### 23.2. Do Not Infer Semantics From HTTP Status Type Alone

`status:"failed"` in a GET body is a **business outcome**. `HTTP 500` on a monitor GET is a **failure of the GET request**. OpenAPI needs to represent these two channels distinctly; otherwise, an SDK might throw an exception when a job fails despite GET succeeding, or vice versa.

## 24. Server-Side Pseudocode: Conditional State Transitions

The TypeScript example below depicts only the guard points. Helpers must be implemented against real storage/queues; **this is not copy-paste production code**.

```typescript
type OperationStatus =
  | "queued"
  | "running"
  | "cancellation_requested"
  | "succeeded"
  | "failed"
  | "cancelled";

async function createExport(request: CreateExport, auth: AuthContext) {
  validateExportRequest(request);
  requirePermission(auth, "reports:export");

  const fingerprint = stableRequestFingerprint(request);
  const scope = { tenantId: auth.tenantId, type: "orders_export" };

  return db.transaction(async (tx) => {
    const existing = await tx.findOperationByIdempotencyKey(
      scope, request.idempotencyKey
    );
    if (existing) {
      if (existing.fingerprint !== fingerprint) {
        throw conflict("IDEMPOTENCY_KEY_REUSED");
      }
      return existing.operation;
    }

    // Atomic unique constraint on scope+key must block concurrent inserts.
    const op = await tx.insertOperation({
      tenantId: auth.tenantId,
      kind: "orders_export",
      status: "queued",
      statusVersion: 1,
      fingerprint
    });
    await tx.insertUniqueIdempotencyKey(
      scope, request.idempotencyKey, op.id, fingerprint
    );
    await tx.insertOutbox("TaskRequested", { operationId: op.id });
    return op;
  });
}

async function workerMarkSucceeded(opId: string, lease: Lease, result: Result) {
  return db.transaction(async (tx) => {
    const rowCount = await tx.compareAndSetStatus({
      operationId: opId,
      expectedStatus: "running",
      expectedLeaseToken: lease.fencingToken,
      nextStatus: "succeeded",
      resultRef: result.id
    });
    if (rowCount !== 1) {
      throw conflict("STALE_WORKER_OR_STATUS");
    }
    await tx.insertOutbox("OperationSucceeded", { operationId: opId });
  });
}

async function requestCancellation(opId: string, auth: AuthContext) {
  requirePermission(auth, "operations:cancel");
  return db.transaction(async (tx) => {
    const operation = await tx.findOwnedOperationForUpdate(
      opId, auth.tenantId, auth.userId
    );
    if (!operation) throw notFound();
    if (operation.status === "cancelled") return operation;
    if (["succeeded", "failed"].includes(operation.status)) {
      throw conflict("OPERATION_NOT_CANCELLABLE");
    }
    if (operation.status === "cancellation_requested") return operation;
    const updated = await tx.changeStatusWithVersion(
      operation, "cancellation_requested"
    );
    await tx.insertOutbox("CancellationRequested", {
      operationId: opId
    });
    return updated;
  });
}
```

### 24.1. Races This Pseudocode Does Not Solve Automatically

- Two requests with the same key can both observe `existing=null`: a **unique constraint** and conflict-catch fetching the original operation are mandatory.
- `workerMarkSucceeded` is safe only if the result was properly created and the transition protects permissions and leases together. External side effects outside the DB transaction still need reconciliation.
- `requestCancellation` does not immediately mark `cancelled` because it must wait for confirmed stopping/cleanup.
- If a worker commits success before cancellation, the handler must read the new state and return conflict or terminal state per contract.
- If a worker loses its lease yet can still call downstream services, downstream needs sender fencing/idempotency.
- If the service restarts before sending a callback, the outbox must preserve the event for the publisher to send later.

## 25. Client Example: Bounded Polling and Terminal State Handling

This JavaScript pseudocode illustrates how a client handles a **logical operation** after `202`. Choose an API providing trusted `links.self` or `Location` rather than guessing URLs from arbitrary IDs:

```javascript
const TERMINAL = new Set(["succeeded", "failed", "cancelled"]);

function sleep(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(new Error("aborted"));
    const timer = setTimeout(done, ms);
    function done() {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }
    function onAbort() {
      clearTimeout(timer);
      signal?.removeEventListener("abort", onAbort);
      reject(new Error("aborted"));
    }
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

function retryAfterMillis(value) {
  if (value == null) return null;
  const trimmed = value.trim();
  if (/^[0-9]+$/.test(trimmed)) {
    const seconds = Number(trimmed);
    return Number.isSafeInteger(seconds) ? seconds * 1000 : null;
  }
  // Production: use strict HTTP-date parser, accounting for server Date/skew.
  const dateMs = Date.parse(trimmed);
  return Number.isFinite(dateMs) ? Math.max(0, dateMs - Date.now()) : null;
}

async function waitForOperation(operationUrl, token, opts = {}) {
  const deadline = Date.now() + (opts.budgetMs ?? 90_000);
  const maxPolls = opts.maxPolls ?? 30;
  const signal = opts.signal;

  // Ensure URL stays on trusted API origin; never send token to other hosts.
  const url = new URL(operationUrl, opts.apiBase);
  const trustedOrigin = new URL(opts.apiBase).origin;
  if (url.protocol !== "https:" || url.origin !== trustedOrigin) {
    throw new Error("Untrusted operation URL");
  }

  let lastVersion = -1;
  for (let poll = 0; poll < maxPolls; poll++) {
    if (signal?.aborted) throw new Error("aborted");
    if (Date.now() >= deadline) throw new Error("polling budget expired");

    // Each production request needs a per-attempt timeout; omitted for brevity.
    const res = await fetch(url, {
      method: "GET",
      headers: {
        Authorization: "Bearer " + token,
        Accept: "application/json"
      },
      signal,
      redirect: "error"
    });

    if (res.status === 429 || res.status === 503) {
      const hint = retryAfterMillis(res.headers.get("Retry-After"));
      const backoff = Math.floor(Math.random() * Math.min(8000, 500 * 2 ** poll));
      const delay = Math.max(hint ?? 0, backoff);
      if (Date.now() + delay >= deadline) break;
      await sleep(delay, signal);
      continue;
    }

    if (!res.ok) throw new Error("Monitor HTTP error: " + res.status);
    const op = await res.json();
    if (typeof op.id !== "string" || typeof op.status !== "string") {
      throw new Error("Invalid operation representation");
    }

    if (Number.isInteger(op.statusVersion) &&
        op.statusVersion < lastVersion) {
      // Do not regress state if reading via stale replica/cache.
      continue;
    }
    if (Number.isInteger(op.statusVersion)) lastVersion = op.statusVersion;

    if (TERMINAL.has(op.status)) return op;
    if (!["queued", "running", "cancellation_requested"].includes(op.status)) {
      throw new Error("Unknown operation state: " + op.status);
    }

    const backoff = Math.floor(Math.random() * Math.min(8000, 500 * 2 ** poll));
    const delay = Math.max(500, backoff);
    if (Date.now() + delay >= deadline) break;
    await sleep(delay, signal);
  }
  throw new Error("Operation status remains unknown within polling budget");
}
```

### 25.1. Safety Conditions Not to Skip

- `opts.apiBase` must be provided and be a trusted HTTPS origin; never forward bearer tokens to other domains from untrusted server/client data.
- `fetch` has no individual timeout in this example; production must combine per-attempt timeouts, total deadlines, and aborts, and handle network errors with backoff.
- When the polling deadline expires, **only the client stops observing**; never assume the operation `failed` or `cancelled`.
- After receiving `failed`, inspect `error.code` per contract to decide whether to create a **new operation**; never retry infinitely.
- For `cancelled`, display the cancellation accurately and inspect partial effects per business contract.
- Never construct result URIs by concatenating `operationId`; use validated links and check permissions.
- In practice, use a shared scheduler so multiple tabs/instances do not poll concurrently and blow quotas.

## 26. State Observability and Operational SLOs

Measuring only `HTTP 202` rates does not show how much work **actually succeeded**. Observe the full lifecycle.

| Metric | Operational Question |
| --- | --- |
| Accepted operations | How many logical operations were durably accepted? |
| Queue wait time | How long from `createdAt` to `startedAt`? P95/P99? |
| Processing duration | Attempt execution time and total operation duration? |
| Terminal success/failure/cancel rate | How many operations met postconditions, failed, or were cancelled? |
| Age of non-terminal operations | Are any queued/running/cancellation_requested operations overdue? |
| Retry attempts | How many attempts per operation, and what are the top error kinds? |
| Lease/heartbeat expiry | Are workers hanging or experiencing network partitions? |
| Cancellation latency | How long from cancellation request to `cancellation_effective`? |
| Idempotency replay rate | Are clients retrying due to timeouts or buggy callers? |
| Outbox age & webhook delivery lag | How late do callbacks reach consumers after commit? |
| Duplicate/out-of-order events | Do consumers need better deduplication/ordering? |
| Result retention expiry | How often do clients hit expired files before downloading? |
| Authorization denials | Are callers probing operation IDs across tenants? |

### 26.1. Separate HTTP SLOs From Business SLOs

- **HTTP admission SLO:** `POST` returns `202` fast under normal operation.
- **Queueing SLO:** most jobs start within target time.
- **Completion SLO:** percentage of operations meeting postconditions within a published timeframe.
- **Webhook delivery SLO:** completeness and latency of delivering events to registered callbacks.

An API with 99.99% successful `POST` requests while 30% of jobs sit stuck in `queued` **is not a healthy asynchronous service**.

### 26.2. Do Not Turn Telemetry Into a Data Leak Channel

Never log raw access tokens, addresses, sensitive filenames, personal data queries, or full payloads. Use access-controlled `operationId`/correlation IDs; avoid high-cardinality user IDs/emails in metric labels. Audits may need actor, timestamp, status, and cancel decisions in a separately controlled system.

## 27. Case Study: Report Export Succeeds Even Though Webhook Arrives After Cancel Request

### 27.1. Context

A partner creates report export `OP-88`, receives `202`, and saves `operationId`. A worker begins querying data. The user submits a cancellation right as the worker finishes uploading.

```text
09:00:00 POST report export → 202, OP-88 queued
09:00:03 Worker claims → running, version 2
09:02:00 Worker finishes uploading temporary file
09:02:01 User POSTs cancellation
09:02:02 Worker commits report result + succeeded, version 3
09:02:03 Cancellation handler reads version 3, cannot cancel
09:02:05 Provider sends operation.succeeded webhook
09:02:07 Consumer receives webhook and updates UI
```

If the cancellation handler wrote `cancelled` based on the stale `running` state read at 09:02:01 without compare-and-swap, the system could show cancelled after the result had already committed. If the `succeeded` webhook arrived slower than a `cancel_requested` callback, the consumer could also roll the UI back to an older state.

### 27.2. Protective Design

1. Every operation has `statusVersion`, and terminal transitions execute atomically.
2. Workers commit `succeeded` only when the result is truly durable, alongside the result reference.
3. The cancellation handler reads state at commit; if already terminally succeeded, it responds that it cannot be cancelled per contract.
4. If cancellation is requested before commit and the worker is at a stoppable checkpoint, use `cancellation_requested` and commit `cancelled` after cleanup; never return cancelled prematurely.
5. Both completion and cancellation transitions produce outbox events after commit; webhooks carry event IDs and versions.
6. Consumers deduplicate callbacks and never apply lower versions; `GET /operations/{id}` is the authoritative status source for reconciliation.
7. Partners do not create a second report export merely because a callback arrives late; they poll or fetch the result via the authorized URI.

### 27.3. Expected Outcome

In one execution schedule, **success wins the race**: operation `succeeded`, cancellation rejected. In another schedule, **cancellation wins before side effects commit**: worker stops and operation becomes `cancelled`. Both outcomes are valid if they honor the contract and never record two conflicting terminal statuses.

### 27.4. Variant: Refund Task

If the operation is a refund, "quick cancel" may be impossible once the provider settles. Separate task orchestration from business refund state; you may need a separate **compensating business operation** rather than marking `cancelled` on an already-effective transaction.

## 28. Contract and Consistency Test Matrix

| Case | Condition | Check Expected Outcome |
| --- | --- | --- |
| Create operation | Valid payload, sufficient auth | `202` + monitor URI, job durably persisted. |
| Create same idempotency key | Retry same payload/scope | Single logical operation, pointing to same ID. |
| Key with different payload | Two POSTs same key, different bodies | Reject conflict, do not accept as old request. |
| Concurrent create same key | Two simultaneous POSTs | Unique constraint/transaction prevents two jobs. |
| Queue fails before commit | Broker/storage unavailable | Do not return fake accepted; return `429`/`503` per cause. |
| Duplicate queue delivery | TaskRequested delivered twice | Do not duplicate business effects. |
| Worker crash | After claim, before commit | Reclaim by lease, operation recovers. |
| Stale worker | Lease expired, old worker tries to commit | Fencing/version blocks stale update. |
| Retryable attempt error | Attempt budget remaining | Operation does not become terminal `failed` prematurely. |
| Permanent error | Attempts exhausted or unrecoverable error | Terminal `failed` with safe error code. |
| Success postcondition | Worker reports completion | Result is genuinely accessible/committed per contract. |
| Polling after success | GET terminal operation | `200` + `succeeded`, not interpreted as POST just succeeded. |
| Polling after failure | GET `failed` operation | `200` + `error`, do not return `500` instead of business status. |
| Cancel before worker claim | `queued` | `cancelled` in transaction; worker no longer runs. |
| Cancel while running | `running` | `cancellation_requested` then terminal reflecting actual outcome. |
| Competing cancel and success | Nearly simultaneous transitions | Single terminal outcome per version/lock, no contradiction. |
| Cancel terminal | `succeeded` or `cancelled` | Response per contract; no fake cancel success. |
| Webhook duplicate | Same `eventId` delivered twice | Single business effect on receiver. |
| Webhook out-of-order | Version 7 then version 4 | UI/projection does not regress state. |
| Bad webhook signature | Invalid HMAC/timestamp | Reject, do not write state. |
| Lost webhook ACK | Receiver processed then provider retries | Safe dedup, no second effect created. |
| Cross-tenant monitor | User B fetches Tenant A's `OP` | No status/result leaked; `403`/`404` per policy. |
| Conditional GET | Unchanged ETag, authorized caller | Valid `304`; no unauthorized resource disclosure. |
| Polling rate limit | Many clients polling aggressively | `429`/`Retry-After`, client backs off with budget. |
| Result expired | File past TTL while monitor remains | Status not flipped to failed; proper link/error contract. |
| Monitor expired | GET after retention | `404`/`410` per policy, no permission inference. |
| Restart/rollback | Service stops between commit and callback | Outbox recovers delivery and monitor stays accurate. |

### 28.1. Combine Unit, Integration, Concurrency, and Fault-Injection Tests

A unit test asserting the handler returns `202` is insufficient. Test real state storage, concurrent compare-and-swap, transaction/outbox, message redelivery, authorization, gateway timeouts, callback handling, and expiry. Critical bugs usually occur **between two lines of code or between two services**, never showing up in sequential tests.

## 29. Applied Exercises

**Exercise 1 — HTTP vs. business status.** Why does `POST` returning `202 Accepted` not prove the file has finished generating? What must the consumer do next?

**Exercise 2 — Job resource.** An API returns `201 Created` with `{"status":"queued"}`. Is that contradictory? Which resource was created?

**Exercise 3 — Terminal states.** Under the five-state contract, which states are terminal? Why should `failed` generally not automatically revert to `running`?

**Exercise 4 — Retryable attempt.** A worker hits a network error on attempt 1 while retry budget remains. Should the operation be terminal `failed` or `queued/running` with attempt metadata?

**Exercise 5 — Polling.** A client receives `GET /operations/OP-1` with `HTTP 200` and `status:"failed"`. Does `200` mean the export succeeded?

**Exercise 6 — Cancellation.** The user clicks cancel and the API returns `202` + `cancellation_requested`. Should the UI show "Cancelled successfully" immediately?

**Exercise 7 — Race.** A worker is about to commit `succeeded` while the cancellation handler writes `cancelled` based on stale status. What mechanism is needed?

**Exercise 8 — Non-cancellable phase.** A refund has already settled, and the user sends cancel. Why can't you simply change operation status to `cancelled`?

**Exercise 9 — Timeout after POST.** A client creates a job, the server commits the operation, but the response is lost. Should the client retry with a new key or the same idempotency key?

**Exercise 10 — Queue crash.** The server saves `queued` and crashes before publishing the message, with no outbox. Why is this a reliability bug?

**Exercise 11 — Delayed webhook.** The consumer already read `succeeded(version=7)` via GET, and then receives `running(version=4)`. Should it update the UI to running?

**Exercise 12 — Duplicate webhook.** The provider sends the same `eventId` twice due to a lost ACK. What must the receiver do before executing business effects?

**Exercise 13 — GET 304.** A client receives `304 Not Modified` while polling. Can that be treated as task success? Where does the status data come from?

**Exercise 14 — Expiry.** The operation monitor is still `succeeded`, yet the download file's TTL expired. Should the monitor be changed to `failed`?

**Exercise 15 — Cross-tenant.** A caller has another tenant's operation ID, with a valid token but no permission. Is an unguessable ID enough protection?

**Exercise 16 — Progress.** A job reports `percent=95` and then must partially re-run due to an error. May percent drop to 70? What semantics should be documented?

**Exercise 17 — Failure and partial effects.** A batch sends 100 emails; after 40 emails are sent, the worker hits a terminal error. Can you say "no emails were sent because status is failed"?

**Exercise 18 — 202 and webhooks.** The provider delivers `operation.succeeded` after 5 minutes while the client stopped polling at minute 2. Does the operation automatically become `cancelled`? Why?

<details>
<summary>Suggested Answers</summary>

1. `202` only commits that the request was accepted for processing, not completed. The client saves the operation ID, GETs the monitor or receives a webhook, and verifies terminal status and result.
2. Not contradictory: `201` confirms the **job resource** was created; the work represented by the job remains `queued`.
3. `succeeded`, `failed`, `cancelled`. If `failed` is terminal and later reverts to `running`, older clients may have stopped polling and reported the wrong status.
4. Keep it non-terminal (`queued` with `retry_wait` or `running` per contract), increment the attempt counter, and do not mark terminal just for an attempt error.
5. No. `200` is GET monitor success; the body states the operation ended in failure.
6. No. Show only "Cancellation requested" or "Cancelling" until the monitor actually reads `cancelled`.
7. Atomic compare-and-swap/version/locking at the authoritative store, plus worker fencing. Prevent two conflicting terminal commits.
8. External effects have already taken effect and cannot be undone merely by changing a status string. Use a new refund/adjustment workflow or return conflict per policy.
9. Same key and same payload within the contracted TTL to retrieve the same logical operation; creating a new key can duplicate effects.
10. The queued operation may stay stuck forever, and consumers receive no outcome. Transactional outbox and publisher recovery persist the publish intent alongside the operation.
11. No. Version 4 is older than 7; keep the newer state and optionally GET the monitor to reconcile.
12. Verify signature/timestamp, deduplicate by event ID within sender scope, and write business effects atomically with the inbox marker.
13. No. `304` validates a cached representation; the client reuses its stored status (if caching is allowed) and never infers task success from the HTTP status.
14. No need. The job finished; the result has its own lifecycle/retention. The API can report download resource expired or return an appropriate `410`/`404`.
15. No. An ID is not permission; enforce tenant/actor/object-level permissions on every GET/cancel/result endpoint.
16. Depends on the contract. If percent represents a work estimate that can decrease, state so clearly; avoid UI assuming monotonicity. You can expose `completedUnits`/`totalUnits`, milestones, or "estimated" progress.
17. No. `failed` does not automatically roll back side effects; the contract must disclose per-item results/partial effects and compensation/reconciliation paths.
18. No. Stopping polling only stops observation; the operation continues independently. Webhook delivery has its own state and does not govern operation termination.

</details>

## 30. Checklist Before Publishing an Operation Lifecycle

1. **Goal:** What does the operation do, and what exact postcondition defines "success"?
2. **Resources:** Are HTTP request, operation monitor, and business result cleanly separated?
3. **Admission:** Are `202`/`201` issued only after meeting acceptance/resource-creation commitments, without fake acceptance?
4. **State enum:** Do `queued`/`running`/`succeeded`/`failed`/`cancelled` and optional states have clear schemas and meanings?
5. **Transitions:** Are all valid edges, terminal states, and forbidden transitions published?
6. **Concurrency:** Are completion, cancellation, and leases protected by CAS, versions/fencing, and transactions?
7. **Attempts:** Are internal retries separate from operation failure; are deadlines/budgets and backoff explicit?
8. **Idempotency:** Does the same key/payload/scope map to one logical operation; are TTL/fingerprint/conflict handling specified?
9. **Durability:** Are operation state and outbox committed durably enough with crash recovery?
10. **Monitor:** Are GET URI, representation, timestamps, progress, result, errors, and `statusVersion` clear?
11. **Polling:** Are intervals, `Retry-After`/429/503, ETag/304, cache/privacy, and client deadlines sensible?
12. **Webhooks:** Are event schemas, signatures, timestamps/replay, at-least-once delivery, deduplication, and ordering addressed?
13. **Cancellation:** Are request vs. effect, checkpoints/cleanup/compensation, non-cancellable phases, and conflict responses defined?
14. **Result:** Is the result accessible only when authorized, with known commit/expiry times, without faking durability?
15. **Consistency:** Do terminal monitor, business state, and webhook delivery have clear authority and reconciliation?
16. **Errors:** Are request HTTP errors separated from business errors in the monitor; do Problem Details avoid leaks?
17. **Authorization:** Are owner/tenant/scope enforced at create, GET, cancel, download, and webhook?
18. **Retention:** Are TTLs published for monitors, idempotency records, files, audits, and webhooks?
19. **Backward compatibility:** Do adding states or changing failure/cancel/progress semantics have consumer migration plans?
20. **Testing:** Are concurrent races, crashes, retries, duplicates/out-of-order, expiry, and multi-tenant isolation tested end-to-end?
21. **Observability:** Are SLOs separated across admission, queue wait, completion, cancellation, and callback delivery?
22. **Caller documentation:** Are there guidelines on stopping polling, handling unknown states, lost responses, fetching results, and when not to retry?

## 31. References and Conclusion

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `202 Accepted`, `201 Created`, `200 OK`, `204 No Content`, `409 Conflict`, `412 Precondition Failed`, `ETag`, and conditional requests.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` and `429 Too Many Requests`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache directives, validators, and revalidation.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error responses, problem type identifiers, and extensions.
- [RFC 7240 — Prefer Header for HTTP](https://www.rfc-editor.org/rfc/rfc7240): how clients express preferences like `respond-async` when supported by an API; **not mandatory for every API to support async via this header**.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288): resource/link relationships in HTTP when APIs use `Link` headers.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): documenting operations, response schemas, and status transitions.
- [CloudEvents Specification](https://github.com/cloudevents/spec): a standardized event metadata format selectable for webhook/event delivery; **not every webhook uses CloudEvents**.
- [OWASP API Security Top 10 — 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level authorization, unrestricted resource consumption, and integration risks.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): further reading on message delivery, consistency, concurrency, and fault tolerance.

**Key takeaway:** **`queued`** means the task was accepted but main execution has not started; **`running`** means it is executing or in an incomplete workflow stage; **`succeeded`** means the task's postconditions have been satisfied; **`failed`** is a terminal failure outcome, distinct from a retryable attempt; **`cancelled`** means cancellation took effect within committed scope, distinct from merely receiving a cancel request. **HTTP `202` only confirms acceptance for processing, not final success.** Building reliable async APIs requires combining state machines, operation monitors, idempotency, concurrency control, bounded retries/cancellations, verified webhooks, and an authoritative status source for client reconciliation.
