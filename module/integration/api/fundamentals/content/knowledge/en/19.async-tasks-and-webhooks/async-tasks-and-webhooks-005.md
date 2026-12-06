# Contracts for Task Cancellation, Expiration, and Result Retrieval

## 1. Long-Running Tasks Do Not End When the Server Returns HTTP 202

An order management system exposes a reconciliation report export endpoint. The report can take several minutes to read data, aggregate it, and build a CSV file. The client calls:

```http
POST /v1/report-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: export-tenant9-2026-11-v1
Content-Type: application/json
Accept: application/json

{
  "periodFrom": "2026-11-01T00:00:00Z",
  "periodBefore": "2026-12-01T00:00:00Z",
  "format": "csv"
}
```

The server accepts the request and returns:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_901",
  "state": "QUEUED",
  "statusUrl": "/v1/operations/op_901"
}
```

**`202 Accepted` does not mean the report has already been generated successfully.** It indicates the request was accepted for processing, while the final outcome does not yet exist at response time. Using `Location` to point to the tracking resource is an **example API design choice**, not a requirement that every HTTP `202` response carry a status URL.

Unavoidable questions follow immediately:

- The user clicks **Cancel** while the job is running: can the server stop it immediately?
- If the job finishes right as the cancel request arrives, will the client see `SUCCEEDED` or `CANCELLED`?
- If the status URL lasts 7 days while the file is kept only 24 hours, what will a client fetching the file after 2 days receive?
- If a signed download URL expires after 5 minutes while the file still exists, can a fresh link be requested?
- If the user closes the app after submitting the request, how do they find the operation again?
- If a success webhook arrives after the file has already been purged, how should the event be interpreted?
- If the job-creation request committed yet the response was lost, will a retry create a second job?

All of these belong to the **task lifecycle contract**, not merely queue implementation details.

This lesson belongs to the chapter **Long-Running Tasks, Asynchronous Processing, and Webhooks** of module `INTEGRATION_API_FUNDAMENTALS`. The module focuses on designing APIs as communication contracts between systems—from request–response, exchanged data, HTTP, errors, and versioning to security, reliability, performance, and compatibility.

**After this lesson**, you will be able to design operation states, distinguish cancellation from rollback, publish expiration policies, let clients safely re-retrieve results, handle webhooks and bounded retries, and test race conditions and disconnects.

## 2. Three Concepts to Separate: Task, Result Resource, and Cancel Command

An asynchronous API typically involves at least three distinct concepts:

| Concept | Role | Illustrative URI |
|---|---|---|
| **Task creation request** | Initiates a long-running business intent | `POST /v1/report-exports` |
| **Operation/status resource** | Reads status, timestamps, errors, and result links | `GET /v1/operations/op_901` |
| **Result resource** | Reads generated data or downloads the file | `GET /v1/report-exports/exp_901/content` |
| **Cancellation request command** | Asks the system to stop work if still possible | `POST /v1/operations/op_901/cancel` |

An **operation** describes execution; a **result** is the output resource that may persist after the worker stops; **cancel** is a state-transition request, distinct from deleting the operation or deleting the result.

Do not automatically assume:

```text
DELETE /v1/operations/op_901
```

means "cancel work" or "delete status record" unless the contract explicitly says so. HTTP `DELETE` means requesting removal of the target resource's association; it does not inherently define cancelling an active background job. Some APIs deliberately use DELETE for cancel under their contract, which must be documented and tested; other APIs separate `POST .../cancel` for clarity.

### 2.1. An Operation ID Is an Identifier, Not Proof of Permission

`op_901` may be returned in `Location`, bookmarked, or appear in logs. Simply knowing this ID **does not mean the caller is allowed to view status or download results**. Every endpoint must authenticate and authorize by tenant, user/application, and specific operation.

### 2.2. Work Might Not Produce a File Result

Some tasks send notifications, kick off verification workflows, import data, or sync with partners. Results can be:

- A new resource, e.g., `/v1/imports/imp_901`.
- A CSV/PDF file with a download URL.
- A JSON representation with processed record counts.
- Just a success status and statistics, with no data body.
- A terminal error recorded in the operation.

The contract must specify **which retrieval paths exist**, never forcing clients to assume every `SUCCEEDED` produces a downloadable file.

## 3. Task States Must Be Clear and Have Terminal Endpoints

An illustrative state model:

```mermaid
stateDiagram-v2
    [*] --> QUEUED: Create operation
    QUEUED --> RUNNING: Worker claims job
    QUEUED --> CANCEL_REQUESTED: Cancel requested
    RUNNING --> CANCEL_REQUESTED: Cancel requested
    QUEUED --> CANCELLED: Cancelled before start
    RUNNING --> SUCCEEDED: Commit succeeded
    RUNNING --> FAILED: Terminal failure
    RUNNING --> TIMED_OUT: Processing deadline exceeded
    CANCEL_REQUESTED --> CANCELLED: Worker stopped and confirmed
    CANCEL_REQUESTED --> SUCCEEDED: Already passed point of no return
    CANCEL_REQUESTED --> FAILED: Processing failed before stopping
    CANCEL_REQUESTED --> TIMED_OUT: Did not finish before deadline
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    TIMED_OUT --> [*]
```

These names are **illustrative application enums**, not standard HTTP or webhook statuses. Other systems use `PENDING`, `PROCESSING`, `DONE`, `ABORTED`, or different terms; what matters are **semantics and transitions**.

| State | Meaning | Terminal? | What the Client Should Do |
|---|---|---|---|
| `QUEUED` | Work recorded, no worker processing yet | No | Track on contracted schedule |
| `RUNNING` | Worker is processing | No | Track, may request cancel if allowed |
| `CANCEL_REQUESTED` | System recorded cancel request, not yet confirmed stopped | No | Wait for terminal state; do not claim already cancelled |
| `CANCELLED` | Workflow finished stopping per policy | Yes | Inspect cleanup info and remaining effects |
| `SUCCEEDED` | Work satisfied business completion criteria | Yes | Retrieve result if still within retention |
| `FAILED` | Work ended with a terminal error | Yes | Read structured error, check if new intent may be initiated |
| `TIMED_OUT` | Execution deadline elapsed and system finalized this outcome | Yes | Read recovery/cleanup info; do not infer full rollback |

**An `EXPIRED` state does not necessarily belong inside the same execution state machine.** Expiration of the **status resource** or **result resource** is a retention matter that can occur after an operation already `SUCCEEDED` or `CANCELLED`. If a system chooses to use `EXPIRED` as a state, clarify whether it means **execution expired, data expired, or access expired** to prevent ambiguity.

### 3.1. Terminal States Should Be Immutable Regarding Established Outcomes

A terminal operation should not jump back to `RUNNING` on client retry. To re-run, create a **new operation/attempt with a clear link**. If a business audit uncovers an issue later, publish a related event or status resource per contract instead of silently rewriting confirmed history.

## 4. Representation Model of an Operation

A readable representation with stable semantics:

```http
GET /v1/operations/op_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "op_901-v3"

{
  "id": "op_901",
  "kind": "REPORT_EXPORT",
  "state": "RUNNING",
  "submittedAt": "2026-11-27T09:00:00Z",
  "startedAt": "2026-11-27T09:00:04Z",
  "finishedAt": null,
  "progress": {
    "completedUnits": 1600,
    "totalUnits": 4200
  },
  "cancelable": true,
  "cancelRequestedAt": null,
  "executionDeadlineAt": "2026-11-27T09:30:00Z",
  "statusExpiresAt": "2026-12-04T09:00:00Z",
  "result": null,
  "error": null,
  "_links": {
    "self": "/v1/operations/op_901",
    "cancel": "/v1/operations/op_901/cancel"
  }
}
```

This is an **illustrative schema** using API-chosen fields. Not every operation needs `progress`; progress may be only an estimate, and totals may be unknown.

### Fields Worth Considering

| Field | Role |
|---|---|
| `id`/`kind` | Identifier and task type |
| `state` | Authoritative persisted state |
| `submittedAt`/`startedAt`/`finishedAt` | Lifecycle timestamps |
| `progress` | Publishable progress, with accuracy caveats |
| `cancelable` | Indicates **when this representation was generated** whether cancel may be requested |
| `cancelRequestedAt` | Records when cancel intent was accepted |
| `executionDeadlineAt` | Maximum allowed execution cutoff per policy |
| `statusExpiresAt` | When status resource access is expected to expire |
| `result` | Result info only once present and authorized |
| `error` | Terminal error code/info per policy |
| `_links` | URIs so clients navigate without guessing path patterns |

**`cancelable: true` is a snapshot**, not a guarantee that a cancel request a few milliseconds later will succeed; the job may have just crossed the point of no return.

## 5. Creating Tasks: Returning the Acceptance Code and Lookup Path

The initiation contract may return:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Retry-After: 10
Cache-Control: private, no-store

{
  "id": "op_901",
  "state": "QUEUED",
  "statusUrl": "/v1/operations/op_901"
}
```

Points to clarify:

- **`202`**: request accepted for processing, final success not yet guaranteed.
- **`Location`**: in this example points to the tracking resource; a product convention.
- **`Retry-After: 10`**: can be used by the API **as a hint to wait before polling**; HTTP RFCs do not mandate this polling semantic on every `202`.
- **`Cache-Control`**: response contains user/tenant info and must not be reused improperly.
- **Operation ID**: suitable for durable client storage and lookup after app restarts.
- **Idempotency**: if the client misses `202`, retrying the creation request must retrieve the original operation rather than spawning a duplicate.

### When a Task Finishes Quickly

An API may return the result immediately if completed synchronously, or still return `202` and transition quickly to `SUCCEEDED`. Both can be acceptable if **response semantics are consistently published**. Never let clients assume POST always returns `202` and then silently change the schema in a live version to return a binary file.

## 6. Lost Creation Response: Locate the Operation Instead of Creating Another

Suppose the server created `op_901`, yet the `202` response was lost. The client sees only a timeout. This is an **uncertain request outcome**, not proof that creation failed.

One solution binds `Idempotency-Key` to **a business intent**:

```http
POST /v1/report-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: export-tenant9-2026-11-v1
Content-Type: application/json

{
  "periodFrom": "2026-11-01T00:00:00Z",
  "periodBefore": "2026-12-01T00:00:00Z",
  "format": "csv"
}
```

When retrying **the same key and meaningful content within the supported window**, the server can return `op_901` or the status representation of the recorded intent, without creating a second export.

**Do not reuse the same key for different content** such as changing `periodBefore` or switching CSV → PDF. The server must check the fingerprint and return a stable error rather than silently attaching old results to a new request.

### Publish Separately

- Key namespace by tenant, client, and operation.
- How meaningful fields—including filters and formats—are matched.
- Retention window of idempotency records (which may differ from `statusExpiresAt`).
- Behavior when the operation completed yet the key is still retained.
- Lookup capability by `clientRequestId` or business intent once the key expires.

A task surviving 7 days does not mean the idempotency key is retained 7 days, and a 24-hour key **does not promise permanent protection against duplicate reports**.

## 7. What Does "Cancel Task" Actually Request?

Cancellation can mean several things in business terms:

1. **Stop scheduling** work that has not started.
2. **Ask a worker to stop** at a safe stopping point.
3. **Prevent subsequent steps** while keeping already-completed work.
4. **Undo/compensate** partial effects via a separate business action.
5. **Suppress publishing results** while unable to halt in-flight effects in external systems.

**Do not equate "cancel" with "roll back everything."** For an aggregating CSV report, stopping the worker and deleting temporary files may be simple. For money transfers, emails, or partner API calls, already-occurred side effects may be irreversible.

The contract must state:

- In which states cancellation may be requested?
- After acceptance, does the server commit to **stopping completely** or **best effort**?
- Is there a **point of no return**?
- How does cancellation affect generated results, temp files, notifications, and fees?
- When side effects occurred, is there a separate **compensation** workflow?
- What timestamp/commit boundary determines whether cancel arrived **before or after commit**?
- Which resource does the client read to see whether cancellation succeeded?

A trustworthy API never uses `CANCELLED` for both "request received" and "stop confirmed."

## 8. Designing the Cancellation Endpoint

A clear approach is a **command resource**:

```http
POST /v1/operations/op_901/cancel HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

Response when the server recorded the request yet has not finished stopping:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "op_901",
  "state": "CANCEL_REQUESTED",
  "cancelRequestedAt": "2026-11-27T09:05:00Z",
  "cancelable": false,
  "statusUrl": "/v1/operations/op_901"
}
```

**`202` here means the cancel request was accepted**, not confirmation that the terminal outcome is `CANCELLED`.

### 8.1. Immediate Cancellation Before the Worker Runs

If the operation is still `QUEUED` and the server can prevent the scheduler from picking it up, it can transition straight to `CANCELLED` and return `200 OK` with the terminal representation, or `204 No Content` per contract. Not every case must pass through `CANCEL_REQUESTED`, provided behavior is explicit.

### 8.2. Canceling a Running Task

A `RUNNING` job usually needs cooperative cancellation. The server should return `202` or the recorded status, and then the worker checks the cancel flag and transitions to terminal per the actual outcome.

### 8.3. Canceling After Terminal State

If the operation already `SUCCEEDED`, there are two contract choices:

- Return `409 Conflict` with code `OPERATION_ALREADY_COMPLETED` and leave the result untouched.
- Return `200` with the `SUCCEEDED` representation showing cancel no longer applies, if the command is defined as idempotent/no-op.

**There is no single mandatory HTTP status** for every too-late cancel request. What you must never do is confirm `CANCELLED` when the job actually `SUCCEEDED`.

### 8.4. Cancellation Differs From Metadata Deletion

If users want to delete report files or operation history after completion, provide separate **retention/delete handling**. Never let `POST .../cancel` wipe audit evidence when the job actually sent data to a third party.

## 9. Accepting a Cancel Request Does Not Guarantee Cancellation

Consider the flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Operation API
    participant W as Worker
    participant DB as Operation Store
    C->>A: POST /operations/op_901/cancel
    A->>DB: Set CANCEL_REQUESTED (atomic)
    DB-->>A: Recorded successfully
    A-->>C: 202 Accepted / CANCEL_REQUESTED
    W->>DB: Check cancel flag at safe point
    W->>W: Stop work, clean up cleanable resources
    W->>DB: Write terminal CANCELLED
    C->>A: GET /operations/op_901
    A-->>C: 200 OK / CANCELLED
```

This is **a successful cancellation path**, not a guarantee that every workload has a safe point. When a worker handles an external task lacking a cancel API, it may only record `CANCEL_REQUESTED` and wait for the external system's outcome to determine terminal state.

### 9.1. Cancellation Must Survive Restarts

A cancel flag kept only in an API instance's RAM disappears on restart. With distributed queues/workers, the cancel request must be **persisted** and visible to all relevant workers.

### 9.2. Do Not Let Clients Decide Terminal Status

A client sending a cancel request expresses an **intent**, not proof that the worker stopped. The API should not let clients directly PATCH `state=CANCELLED` without server-controlled authorization and transition checks.

## 10. Completion vs. Cancellation Races Need Authoritative Ordering

A task may finish right when a cancel request arrives:

```text
T1: Worker finishes creating file
T2: Client sends POST /cancel
T3: Worker writes SUCCEEDED
T4: API processes cancel request
```

Or the storage order may be:

```text
T1: API writes CANCEL_REQUESTED
T2: Worker has not yet read cancel flag
T3: Worker commits SUCCEEDED result
```

Merely looking at request **send** order does not determine the outcome. There must be an **authoritative decision point** at the store/coordinator to settle final state.

### Compare-and-Swap Transition Rules

Illustrative pseudocode:

```text
requestCancel(op):
    CAS(op, state IN [QUEUED, RUNNING], state = CANCEL_REQUESTED)
    if op already terminal:
        return terminal state / conflict per contract

workerComplete(op, result):
    verify commit authority and op version
    if cancellation won before required commit point:
        stop/cleanup, transition to CANCELLED
    if business result already committed and irreversible:
        transition to SUCCEEDED; late cancel rejected/no-op
```

This is a **mental model**, not a complete algorithm for external side effects outside the database. If an external provider already executed a transaction before the local DB updated, run reconciliation rather than falsely declaring `CANCELLED`.

### Rules Clients Must Know

- **`CANCEL_REQUESTED` can end in `SUCCEEDED`** if policy defines cancellation as best effort and the operation already passed the point of no return.
- Terminal **`SUCCEEDED` or `CANCELLED`** must reflect business reality, independent of which client arrived first by local clock.
- Retrying cancel must not spawn a new operation or run compensation multiple times.
- Webhooks may arrive out of order; GET authoritative operation status resolves current state.

## 11. Cancel Once or Multiple Times: Safe Retry Design

A client sends `POST .../cancel`, the server writes the flag, yet the response is lost. When the client retries, the server must not launch a second "cancellation workflow" that deletes data twice or sends duplicate cancel commands to partners.

A sensible policy:

```text
Cancel command for op_901:
- Accept one cancel intent per operation while within the cancel window.
- If already CANCEL_REQUESTED and same request arrives again:
  return current status without triggering a second side effect.
- If already CANCELLED:
  return terminal state or published idempotent result.
- If already SUCCEEDED/FAILED:
  return terminal state or conflict per policy.
```

If cancel carries a business payload (e.g., `reason`, `refundMode`), distinguish retries with **identical content** from requests with different semantics. Use `Idempotency-Key` with a fingerprint or a dedicated command ID for complex cancellations.

Not every cancel needs an idempotency header: a command can be server-defined as **idempotent by operation ID**, as long as matching rules are documented clearly.

## 12. Cooperative Cancellation Inside Workers

A CSV export worker can check for cancellation signals at safe points:

```text
for each data batch:
    verify operation lease is still valid and no cancel flag set
    read bounded batch
    write to staging file
    update recoverable checkpoint

before publishing:
    perform final check of cancel flag and commit authority
    if allowed:
        publish an immutable result version
        write SUCCEEDED + resultRef per transaction/policy
    if cancel won:
        clean up staging or schedule cleanup
        write CANCELLED
```

This is conceptual pseudocode. With multiple workers, separate:

- **Cancel flag:** intent to stop.
- **Lease/ownership:** which worker currently owns the operation.
- **Fencing/version:** prevents stale waking workers from overwriting newer results.
- **Checkpoint:** progress usable for safe retry/resume if needed.
- **Terminal commit:** where success or cancellation settles consistently.
- **Cleanup:** temporary resource cleanup that can run separately without being skipped on worker crashes.

### 12.1. Safe Points Depend on the Business Domain

- While computing: can stop between batches.
- While uploading a file to storage: can abort multipart uploads if supported by the provider.
- While sending emails: once the provider accepts an email, it likely cannot be recalled.
- While calling payments: cancel may not reverse a charge; requires dedicated void/refund logic.
- While writing transactional data: can roll back only before commit; post-commit needs compensation if applicable.

**Never casually label an operation `CANCELLED` when irreversible side effects occurred and the contract defines cancel as "no effect."** If cancelling only halts remaining work, publish partial-effect statuses.

## 13. Cancellation Does Not Automatically Undo: Partial Effects and Compensation

Suppose a batch import created 800 of 1,000 resources when cancel arrived. At least three policies exist:

| Policy | Meaning | What Must Be Published |
|---|---|---|
| **All-or-nothing** | Publish no success until all complete; roll back via transaction if feasible | Can external side effects truly all roll back? |
| **Stop future work, keep committed work** | 800 created resources remain; 200 unworked | Must return counts and ways to look up created resources |
| **Compensating workflow** | Stop work and run compensating actions to reverse reversible effects | Compensation can fail too; needs its own status and audit |

Representation of cancellation with partial effects:

```json
{
  "id": "op_import_77",
  "state": "CANCELLED",
  "progress": {
    "completedUnits": 800,
    "totalUnits": 1000
  },
  "effects": {
    "committedRecords": 800,
    "rolledBackRecords": 0,
    "cleanupState": "PENDING"
  },
  "finishedAt": "2026-11-27T09:08:00Z"
}
```

This is an **example schema**, not universal across APIs. `CANCELLED` in this contract must be defined as "stopped further processing," **not "no records were ever created."**

If the task is a payment, post-cancel refund may be **a separate business operation** with its own permissions, idempotency, and state; never pretend money never moved.

## 14. Execution Deadlines Differ From HTTP Client Timeouts

Several clocks are frequently confused:

1. **HTTP request timeout:** e.g., the client waits at most 10 seconds for `POST /report-exports`.
2. **Execution deadline:** e.g., workers may run the task until 09:30 UTC.
3. **Retention deadline:** status/files are retained until post-completion deadlines.

If the client times out after 10 seconds, **the operation may still be running**. An HTTP timeout is not a job-cancel command unless the API and infrastructure contractually propagate cancellation.

Example:

```text
09:00:00 Client POSTs export
09:00:01 Server commits op_901 = QUEUED
09:00:10 Client times out due to lost response
09:00:11 Worker picks up job and begins running
09:08:00 Operation SUCCEEDED
```

If the client treats timeout as failure and sends a new POST with a new key, it can create two reports and raise load. Retain the intent ID/idempotency key and locate the existing operation.

### 14.1. Job Timeouts May Need Cleanup

When `executionDeadlineAt` arrives:

- Prevent workers from holding resources indefinitely.
- Set `TIMED_OUT` or `FAILED` per schema.
- Isolate already-occurred side effects.
- Abort/cancel upstream requests if supported, without assuming upstream did not commit.
- Keep enough evidence to reconcile/retry without duplicating.

**Execution deadline expiration does not mean immediately deleting operation status or results.**

## 15. Expiration: Multiple Independent Policies Are Needed

A system may require at least six "clocks":

| Expiration Type | Illustrative Bound | What Expires? |
|---|---|---|
| **Request/initiation window** | Client allowed to start before 18:00 | Authority to **initiate** task per business schedule |
| **Execution deadline** | `executionDeadlineAt` = 09:30 | Work cannot run past this cutoff per policy |
| **Cancel window** | Until publish/commit step begins | Ability to **effectively request cancellation** |
| **Operation status retention** | `statusExpiresAt` = after 7 days | Right to read the **operation/status resource** |
| **Result retention** | `resultExpiresAt` = after 24 hours | Right to retrieve **result data/files** |
| **Signed URL expiry** | Download URL valid 5 minutes | One **specific download link capability** expires |
| **Idempotency record retention** | At least 24 hours post-terminal | Proof for detecting duplicate creation requests |
| **Webhook delivery retention** | Events retried over a published window | Notification redelivery window, not result lifetime |

**Values like 5 minutes, 24 hours, and 7 days are design examples, not HTTP standards.**

### Never Use One TTL for Everything

If operation status is deleted after 5 minutes while the file stays 24 hours, clients cannot locate the file. If status stays 7 days while the file stays 24 hours, status must state **result expired** rather than serving a dead link and leaving users guessing.

If idempotency records expire before a client retries after an outage, an old POST can spawn a new operation; you may need business uniqueness or an intent-ID lookup endpoint.

### Distinguish Expiry From Revocation

A file may be **revoked early** due to user permission changes, data deletion requests, or unsafe content detection. That is an **access/retention policy change**, not necessarily "TTL elapsed." Clients need appropriate errors and recovery paths without leaking sensitive reasons.

## 16. Representing Expiration Timestamps in the Contract

A succeeded operation may return:

```json
{
  "id": "op_901",
  "state": "SUCCEEDED",
  "submittedAt": "2026-11-27T09:00:00Z",
  "startedAt": "2026-11-27T09:00:04Z",
  "finishedAt": "2026-11-27T09:08:00Z",
  "statusExpiresAt": "2026-12-04T09:00:00Z",
  "result": {
    "kind": "FILE",
    "resourceUrl": "/v1/report-exports/exp_901/content",
    "resultExpiresAt": "2026-11-28T09:08:00Z",
    "contentType": "text/csv",
    "sizeBytes": 529440
  }
}
```

Conventions to publish:

- Timestamps use explicit offset/UTC format (e.g., RFC 3339).
- **Inclusive/exclusive** boundary: at the exact instant `resultExpiresAt`, is reading still allowed?
- Is TTL measured from **`submittedAt`**, **`finishedAt`**, or **last download**? Never leave to guesswork.
- Physical cleanup may lag slightly behind expiration, yet **logical access control** must follow published rules.
- If the result was deleted early by policy, does the representation indicate it (within disclosable limits)?
- Once status expires, is there still an endpoint to look up old jobs by business ID?
- Client and server clocks can skew; near critical cutoffs, SDKs should estimate time conservatively rather than calling right at the boundary.

**Never assume an object remains readable merely because physical cleanup hasn't run yet.** Access policies can deny access immediately once the logical deadline passes.

## 17. What Should HTTP Return When a Resource Has Expired?

When reading an operation/result URI that once existed and was purged by retention, `410 Gone` is a valid choice if the server **knows and is willing to disclose** that the resource is no longer available and this condition is likely permanent.

Example:

```http
GET /v1/report-exports/exp_901/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/result-expired",
  "title": "Result is no longer available",
  "status": 410,
  "code": "RESULT_EXPIRED",
  "detail": "The report file has passed its retention period."
}
```

`code` is an API-defined extension member, not a mandatory member of RFC 9457.

### 17.1. 404 or 410?

| Scenario | Potentially Appropriate Policy |
|---|---|
| URI/ID never existed | `404 Not Found` |
| Resource existed, was removed, and server wants to disclose | `410 Gone` |
| Caller lacks permission to know existence or expiration | `404` per masking policy, or `403` if appropriate |
| Result expired while status remains | `GET operation` still returns `200` with `SUCCEEDED` and result unavailable info |
| Signed URL expired while result remains | Issue fresh URL after auth if policy permits; do not assume file deleted |
| Operation deleted so server has no history of it | May only return `404`, cannot reliably know `410` |

**`410` is not mandatory whenever TTL expires.** It makes sense only when the system knows the resource is gone and intends to communicate that fact. Authorization/privacy outweighs the convenience of disclosing that an operation once existed.

### 17.2. Do Not Promise Identical Regeneration Without Retained Source Data

Once a result expires, the server may allow generating a new report for a published **snapshot/time-range** or ask the user to create a new operation. Since source data may have changed, the new report **will not necessarily match the old file**. Contracts must distinguish **re-downloading the same saved result** from **re-running the task**.

## 18. Re-Retrieving Results: Different Forms

You can separate:

1. **Read status:** `GET /v1/operations/{id}`.
2. **Read result metadata:** `GET /v1/report-exports/{id}`.
3. **Download bytes:** `GET /v1/report-exports/{id}/content`.
4. **Get short-lived download URL:** API returns a fresh link if the result remains and caller has permission.
5. **Regenerate a new report:** create a new operation, not a download retry.

### 18.1. Small JSON Results

For KPI-computation jobs:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op_301",
  "state": "SUCCEEDED",
  "result": {
    "processedOrders": 4200,
    "totalAmountMinor": 813000000
  }
}
```

For small payloads, the API can embed `result` directly in the operation representation or expose a separate resource. Enforce body limits, permissions, and consistency.

### 18.2. Large Files

For multi-hundred-MB CSVs, status should hold **metadata/links** instead of Base64-embedding inside JSON. Downloads should support streaming; if files are immutable, APIs can support `Range` and `ETag` to resume interrupted downloads per HTTP range semantics.

### 18.3. Redirecting to Results

Some APIs use `303 See Other` to point clients to the result after an operation finishes:

```http
HTTP/1.1 303 See Other
Location: /v1/report-exports/exp_901/content
Cache-Control: private, no-store
```

This is **one contract option**, not mandatory for every asynchronous operation. If used on a status endpoint, consider whether client SDKs expect `200` JSON or auto-follow redirects; never introduce this change silently into a live API version without a compatibility plan.

### 18.4. When the Result Is Gone While the Operation Remains

```json
{
  "id": "op_901",
  "state": "SUCCEEDED",
  "result": {
    "kind": "FILE",
    "available": false,
    "reason": "EXPIRED",
    "resultExpiresAt": "2026-11-28T09:08:00Z"
  }
}
```

Never change state to `FAILED` just because the file expired **after the operation already succeeded**. History ("task succeeded") and current state ("file is no longer downloadable") are two distinct facts.

## 19. Signed Download URL Expiry Differs From File Retention

Suppose the report stays for 24 hours, yet the API issues signed links valid for 5 minutes:

```json
{
  "download": {
    "url": "https://downloads.example.test/temporary/opaque-signature",
    "expiresAt": "2026-11-27T09:13:00Z"
  },
  "resultExpiresAt": "2026-11-28T09:08:00Z"
}
```

This link is an illustrative placeholder URL, not a real signature. When it expires at 09:13, **the result may still exist until the next day**.

Proper workflow:

1. Client authenticates to the API to request fresh download metadata/URL.
2. Server checks that the operation/result is still within retention and the caller currently has permission.
3. Server issues a fresh signed URL with a short TTL, scoped to object, method, and required conditions.
4. Client downloads the file and handles link expiry; never tries tampering with signatures or assuming an old link can be extended by modifying query parameters.

If the file passed `resultExpiresAt` or was revoked, the API must not issue a new URL merely because a previous link was validly issued earlier.

### Treat Signed URLs as Controlled Capabilities

Signed URLs often carry credentials in query strings. Keep full URLs out of analytics, public logs, uncontrolled referrers, or webhooks to unneeded parties. Restrict validity periods, allowed HTTP methods, object/version scopes, and provider constraints. Short-lived links do not substitute for BOLA/tenant checks when **issuing** links.

## 20. File Downloads: Reliability and HTTP Semantics

A ready file result can be downloaded:

```http
GET /v1/report-exports/exp_901/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: text/csv
```

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="orders-2026-11.csv"
Content-Length: 529440
ETag: "exp_901-file-v1"
Cache-Control: private, no-store

<CSV bytes>
```

This is illustrative; `Content-Length` is accurate only when matching exact byte length. For private documents, pick caching directives carefully.

### 20.1. Resuming Downloads With Range

When files are immutable and the server supports byte ranges:

```http
GET /v1/report-exports/exp_901/content HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Range: bytes=100000-
If-Range: "exp_901-file-v1"
```

If the range is valid and the representation unchanged, the response can be `206 Partial Content` with `Content-Range` and the corresponding bytes. `416 Range Not Satisfiable` handles invalid/unsatisfiable ranges. If the file expired or permissions were revoked, **enforce access control first**—never serve bytes just because the client knows the ETag.

**`206` is not a default code for polling or JSON pagination**; it carries dedicated HTTP range semantics.

### 20.2. Checksums and Integrity

When consumers need to verify the downloaded file matches the generated version, the API can publish a `sha256`/digest and size for **that exact file version**. ETags are not always cryptographic file hashes across all backends. If a file is regenerated, assign a new version/result ID or update the validator properly.

### 20.3. Sensitive Files and Content-Disposition

For PII-bearing data, `Content-Disposition: attachment` and `Cache-Control: private, no-store` are commonly chosen per policy. Properly escape/encode `filename` headers rather than concatenating raw user strings into HTTP responses.

## 21. Webhooks Are Event Signals, Not Replacements for Authoritative Status

Instead of constant polling, clients can register webhooks for operation state transitions. Example:

```http
POST /callbacks/report-events HTTP/1.1
Host: consumer.example.test
Content-Type: application/json
X-Webhook-Event-Id: evt_809
X-Webhook-Timestamp: 1795770480
X-Webhook-Signature: <signature-example>

{
  "id": "evt_809",
  "type": "report-export.succeeded",
  "occurredAt": "2026-11-27T09:08:00Z",
  "data": {
    "operationId": "op_901",
    "state": "SUCCEEDED",
    "statusUrl": "https://api.example.test/v1/operations/op_901"
  }
}
```

**Header names, schemas, and signature styles are illustrative API conventions.** Do not assume every webhook shares these fields or signatures.

### 21.1. Webhooks Can Arrive Late, Duplicated, or Out of Order

Scenario:

```text
09:05:00 operation RUNNING
09:05:01 client requests cancel
09:05:02 operation CANCEL_REQUESTED
09:05:03 operation SUCCEEDED because job already committed
09:05:04 webhook succeeded emitted
09:05:06 webhook cancel_requested arrives late
```

The consumer **must not overwrite `SUCCEEDED` with `CANCEL_REQUESTED`** just because an event arrived late. Use operation versions/sequences or GET authoritative status to establish current state.

### 21.2. A "Succeeded" Event Does Not Guarantee the File Still Exists on Arrival

If webhook delivery is delayed over several days, the event accurately reflects **that the task completed at T1**, while the result already expired at T2. Clients must check `resultExpiresAt` and perform an authorized GET; never treat an old event as perpetual download permission.

### 21.3. Replaying Webhooks Must Not Spawn New Tasks

Webhook consumers typically need **deduplication by event ID and scope**. Delivering the same event multiple times must not cause downstream services to send duplicate emails, post duplicate ledger entries, or start duplicate reports.

## 22. Webhook Security and Callback Data

A webhook is an inbound HTTP request to the consuming system; both sides must define a trust model:

- Producers must validate allowed **callback destinations**, preventing callers from supplying internal URLs causing SSRF.
- Consumers must verify **signatures/HMAC or equivalent authentication** per contract, never trusting `type`/`operationId` from an unverified body.
- When using HMAC over raw bodies, compute verification over the **exact signed bytes**, never parsing JSON and re-serializing with altered field order.
- Enforce timestamp/nonce or replay windows per policy alongside durable event deduplication.
- Use HTTPS and manage/rotate secrets; keep secrets out of logs.
- Include only **minimal metadata** in webhooks; avoid embedding broad-permission signed download links or unnecessary personal data.
- Track callback attempts, retry/backoff, and delivery statuses separately from operation status.

A webhook may authenticate cleanly even after the caller lost permission to download the report. Result authorization must be enforced **at access time**, not merely when the event was emitted.

### Delivery Semantics

Many webhook systems offer **at-least-once delivery** within a retry window, meaning duplicates can arrive; some offer only best-effort delivery. Contracts must clarify delivery windows, ordering, ACK rules, retryable statuses, and how to look up missed events/states.

**Never promise exactly-once delivery merely by including an event ID.** Preventing duplicate effects requires consumers to persist dedup state and execute idempotent business logic.

## 23. Polling: Cadence, Retry-After, and Thundering Herds

When webhooks are unused or current state needs verification, clients call:

```http
GET /v1/operations/op_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

An in-progress status response may use a **custom convention**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Retry-After: 15
Cache-Control: private, no-store

{"id":"op_901","state":"RUNNING"}
```

Here `Retry-After: 15` is used by the API as a **hint to wait 15 seconds before polling again**. HTTP `Retry-After` has a standard syntax, yet attaching it to `200` polling responses must be documented; clients **must not assume every `200` carrying that header shares the same meaning**.

### Good Polling Practices

- Set minimum intervals and apply exponential backoff/jitter where suitable.
- Do not poll aggressively while `QUEUED` or `CANCEL_REQUESTED`.
- On `429 Too Many Requests`, honor `Retry-After` and coordinate pollers sharing a quota.
- Maintain an overall deadline/cancellation when the user stops watching.
- Never hold threads/connections open indefinitely awaiting long responses unless using long polling under a dedicated contract.
- After client restarts, read back saved operation IDs rather than creating new tasks.
- Stop polling at terminal states; expired results are a separate access condition.

### 23.1. Webhooks and Polling Can Work Together

Webhooks reduce latency and polling volume; status GET confirms true state when events are delayed, duplicated, or lost. Clients commonly treat **webhooks as notifications and API status as the source of truth**, depending on published consistency guarantees.

## 24. ETag and Conditional GET for Status Resources

When status updates infrequently, APIs can support conditional requests:

```http
GET /v1/operations/op_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
If-None-Match: "op_901-v3"
```

If the representation has not changed and the precondition matches, the server can return:

```http
HTTP/1.1 304 Not Modified
ETag: "op_901-v3"
Cache-Control: private, no-cache
```

This is a **bandwidth optimization**; it does not eliminate request counts or replace rate limiting. Here `private, no-cache` lets private caches store representations but **requires revalidation before reuse**; `no-cache` differs from `no-store`. For sensitive data requiring `no-store`, clients might not store representations for `304` reuse. Define rules for validators, permissions, caching, and representations across users/tenants so shared ETags never leak cross-caller data.

When status transitions to `SUCCEEDED`, the server returns `200` with a new ETag and representation. **Never return `304` when access permissions have been revoked** just because the client's ETag matches an older snapshot.

## 25. Endpoint-Specific Error and Recovery Contracts

Errors at **operation creation**, **cancellation**, **status lookup**, and **result retrieval** carry different semantics.

| Status | Illustrative Scenario | Client Action |
|---|---|---|
| `200 OK` | Read operation/metadata succeeded, or cancel completed per contract | Inspect `state` and payload, do not infer solely from HTTP status |
| `201 Created` | Operation resource creation completed synchronously by design | Save returned URI |
| `202 Accepted` | Initiation or cancel request accepted, final result not yet ready | Track status; do not treat as business success |
| `204 No Content` | Cancel/no-op finished with no response body | GET status if terminal state confirmation needed |
| `303 See Other` | API points to result resource upon completion | Follow `Location` per permissions and redirect policy |
| `400 Bad Request` | Missing/invalid payload, unrecognized cancel command | Fix request |
| `401 Unauthorized` | Missing/invalid credentials | Handle authentication |
| `403 Forbidden` | Unauthorized to view/cancel/download operation | Do not treat ID as permission |
| `404 Not Found` | Operation/result missing or hidden for privacy | Verify ID and permissions |
| `409 Conflict` | Too late to cancel, terminal rejects cancel, state conflict | Re-read state and handle per error code |
| `410 Gone` | Result/status purged from retrieval and server discloses it | Do not retry old download; consider creating new job |
| `412 Precondition Failed` | `If-Match` version guard mismatch | Re-read ETag/version before retrying change |
| `429 Too Many Requests` | Poll/cancel/create quota exceeded | Slow down per `Retry-After`/limits |
| `500`/`503`/`504` | Service/upstream error or lost connection | Never assume task uncreated or side effects unexecuted; look up/reconcile |

### 25.1. Example: Canceling Too Late

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/operation-not-cancelable",
  "title": "Operation cannot be canceled",
  "status": 409,
  "code": "OPERATION_ALREADY_COMPLETED",
  "detail": "The operation has already reached a terminal state.",
  "statusUrl": "/v1/operations/op_901"
}
```

`code` and `statusUrl` are RFC 9457 extension members. Never return stack traces, user document contents, or another tenant's operation info.

### 25.2. Terminal Job Error Differs From HTTP Status-Read Error

When a job is `FAILED`, `GET /operations/op_901` can still return **`200 OK`** with:

```json
{
  "id": "op_901",
  "state": "FAILED",
  "finishedAt": "2026-11-27T09:09:00Z",
  "error": {
    "code": "SOURCE_DATA_UNAVAILABLE",
    "message": "Report data source was unavailable.",
    "retryable": true
  }
}
```

HTTP `200` means **reading the status resource succeeded**, not that the job succeeded. If an API expresses business errors differently, clearly separate the two layers so clients are never misled.

## 26. Authorization, Tenant Isolation, and Privacy Across the Lifecycle

Operation status can disclose:

- Report names, date ranges, and tenants.
- Progress counts, internal errors, and scanned record totals.
- Result paths or signed URLs.
- Initiating users and sensitive parameters.

Therefore, all these endpoints need **operation- and result-level authorization**:

```text
GET  /v1/operations/op_901
POST /v1/operations/op_901/cancel
GET  /v1/report-exports/exp_901
GET  /v1/report-exports/exp_901/content
POST /v1/report-exports/exp_901/download-links
```

### Verification Principles

1. Caller is authenticated with the proper grant type (application/delegated).
2. Operation belongs to an authorized tenant and user/group.
3. Permission to **cancel** may differ from permission to **view status**.
4. Permission to **download results** may differ from permission to **initiate jobs**; evaluate at download time.
5. Retention and data deletion requests apply across storage, CDNs, previews, and backups per policy.
6. Never trust self-declared owner/tenant IDs in requests for access decisions.
7. Never use random operation IDs or signed URLs as an excuse to skip object-level authorization when issuing/managing links.

### 26.1. User Loses Permissions Mid-Job

An employee starts an export and then transfers departments. The contract must decide:

- May the running job continue?
- Who can cancel the job and who can retrieve the result?
- Must permissions be re-checked when workers read sources, publish, and serve downloads?
- Must already-staged results in storage be revoked immediately?

No single policy fits every system, yet **permission at POST time must not automatically imply permanent read access to the result**.

## 27. Consistency Across Operation, Storage, and Webhooks

A real workflow spans multiple components:

```text
API → Operation DB → Queue → Worker → Object Storage → Webhook Delivery
```

Failures can happen at any boundary:

- Queue receives job while Operation DB failed to record.
- Worker creates file yet crashes before updating `SUCCEEDED`.
- Operation DB records `SUCCEEDED` while the file is not safely published.
- `succeeded` webhook fires before download links become readable.
- Client requests cancel while worker is finalizing the file.
- Worker retries after lease expiry and accidentally writes a second file.

### A Helpful Commit Rule

Transition to `SUCCEEDED` only once business results and reference metadata are **reliably recorded** per contract. When publishing files to storage outside the transactional database, use staging → finalize/version → status commit with reconciliation. Never declare success hoping the file appears later without published consistency guarantees.

For events/webhooks, use a **transactional outbox** to tie committed state transitions to outbound event records. Consumers must still be **idempotent** because deliveries can repeat.

### Worker Recovery

A worker crash does not immediately fail a job; systems can use lease timeouts and controlled retries. Before re-running, a new worker must reconcile:

- Is `CANCEL_REQUESTED` set on the operation?
- Has the result already committed?
- Was an object/version already published?
- Have downstream side effects already occurred?
- Could the old worker still act after lease expiration?

Fencing/unique constraints and business idempotency prevent two workers from publishing duplicate results, though they do not automatically roll back external side effects.

## 28. End-to-End Examples: Completion, Cancellation, and Expiration

### 28.1. Normal Completion Path

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Operation API
    participant W as Worker
    participant S as Result Storage
    C->>A: POST /report-exports + Idempotency-Key K
    A-->>C: 202 /operations/op_901
    W->>S: Create private report, confirm version
    W->>A: Commit SUCCEEDED + resultRef
    C->>A: GET /operations/op_901
    A-->>C: 200 state=SUCCEEDED, result URL
    C->>A: GET /report-exports/exp_901/content
    A-->>C: 200 file bytes (if authorized and within retention)
```

### 28.2. In-Flight Cancellation Path

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Operation API
    participant W as Worker
    C->>A: POST /operations/op_901/cancel
    A-->>C: 202 state=CANCEL_REQUESTED
    W->>W: Observe cancel flag at safe point
    W->>W: Clean up staging / handle partial effects
    W->>A: Commit CANCELLED + cleanup metadata
    C->>A: GET /operations/op_901
    A-->>C: 200 state=CANCELLED
```

### 28.3. Result Expiration Path

```text
Nov 27 09:08: operation SUCCEEDED, file exp_901 created
Nov 27 09:13: first signed link expires
Nov 27 10:00: client requests new link and downloads file successfully
Nov 28 09:08: resultExpiresAt reached, new download links disallowed
Nov 28 10:00: GET /operations/op_901 still returns 200/SUCCEEDED,
              yet result.available=false, reason=EXPIRED
Dec 04 09:00: statusExpiresAt reached; reading operation may return 410/404
              per existence/permission policy
```

This is an **illustrative timeline** with separate expirations. It shows **link expiry**, **file expiry**, and **operation status expiry** do not occur at the same time.

## 29. Expressing the Contract in OpenAPI 3.1

A condensed OpenAPI spec highlighting what callers need to know:

```yaml
openapi: 3.1.0
info:
  title: Async Report API
  version: 1.0.0
paths:
  /v1/report-exports:
    post:
      summary: Create a report export job
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [periodFrom, periodBefore, format]
              properties:
                periodFrom:
                  type: string
                  format: date-time
                periodBefore:
                  type: string
                  format: date-time
                format:
                  type: string
                  enum: [csv]
      responses:
        "202":
          description: Operation accepted, completion not yet guaranteed
          headers:
            Location:
              schema:
                type: string
            Retry-After:
              description: Suggested polling interval under this contract
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "400":
          description: Invalid parameters
        "409":
          description: State/idempotency conflict per policy
  /v1/operations/{operationId}:
    get:
      summary: View operation status
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Current status
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "404":
          description: Not found or hidden per policy
        "410":
          description: Operation status removed past retrieval retention
        "429":
          description: Polling limit exceeded
  /v1/operations/{operationId}/cancel:
    post:
      summary: Request operation cancellation if still possible
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "202":
          description: Cancellation request recorded; not guaranteed stopped
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "200":
          description: Returned terminal status per command policy
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Operation"
        "403":
          description: Caller lacks permission to cancel
        "404":
          description: Not found or hidden
        "409":
          description: Cannot cancel in current state
  /v1/report-exports/{exportId}/content:
    get:
      summary: Download generated file while valid and authorized
      parameters:
        - name: exportId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Report file
          content:
            text/csv:
              schema:
                type: string
                format: binary
        "404":
          description: Not found or hidden
        "410":
          description: File passed retrieval expiration
components:
  schemas:
    Operation:
      type: object
      required: [id, state, submittedAt, statusExpiresAt]
      properties:
        id:
          type: string
        state:
          type: string
          enum:
            - QUEUED
            - RUNNING
            - CANCEL_REQUESTED
            - CANCELLED
            - SUCCEEDED
            - FAILED
            - TIMED_OUT
        submittedAt:
          type: string
          format: date-time
        startedAt:
          type: [string, "null"]
          format: date-time
        finishedAt:
          type: [string, "null"]
          format: date-time
        statusExpiresAt:
          type: string
          format: date-time
        cancelable:
          type: boolean
        result:
          type: [object, "null"]
          properties:
            resourceUrl:
              type: string
            resultExpiresAt:
              type: string
              format: date-time
        error:
          type: [object, "null"]
          properties:
            code:
              type: string
            message:
              type: string
```

This is a **condensed training schema**, incomplete for production: add security schemes, tenant/role policies, `application/problem+json` errors, idempotency verification, schema versions/ETags, rate limits, download permissions, and webhooks if used.

The **prose specification** must still clarify:

- `202` means acceptance of creation or cancellation, not terminal success.
- State transitions, cancellability, points of no return, and partial effects.
- TTL policies for status, results, signed URLs, idempotency, and webhooks.
- How representations change when results expire while status remains.
- How to re-locate operations after lost responses and client restarts.
- Whether `404`/`410` discloses prior existence.
- Polling/webhook retries, event ordering, deduplication, and access controls.

## 30. Contract Test Matrix: Status, Cancellation, Expiration, and Retrieval

A test merely checking `POST` returns `202` does not prove a job can be cancelled or a result re-downloaded. Verify **committed business state and persisted status**, even under concurrent workers.

| Scenario | Expectation |
|---|---|
| Create valid job | `202`, operation ID/status URL, no promise of completion |
| Lost `202` response after server saves job | Retry with same idempotency key finds original operation, creates no second job |
| Retry same key with different period/format | Mismatch error; never swaps old result onto new request |
| `QUEUED` operation receives cancel | No worker proceeds if policy allows preventing execution |
| `RUNNING` operation receives cancel | `CANCEL_REQUESTED`, does not prematurely report `CANCELLED` |
| Worker observes cancel at safe point | Terminal `CANCELLED`, cleanup recorded per policy |
| Job commits result before cancel | `SUCCEEDED` preserved; cancel does not illegally delete or alter result |
| Two concurrent cancel requests | Only one cancel intent applied; no duplicate compensation |
| Lost cancel response | Retry cancel or GET status produces no second cancel side effect |
| Job cannot stop downstream | Best-effort/partial-effects policy reflected truthfully |
| Job times out | `TIMED_OUT` or defined state; never confuse HTTP timeout with job deadline |
| HTTP POST times out before `202` | Client does not assume job was never created |
| Job `FAILED` | GET status returns appropriate terminal error representation, not forced HTTP `5xx` |
| GET status in `QUEUED`/`RUNNING` | Returns state and polling hints, no unauthorized data |
| GET status when `SUCCEEDED` | Includes versioned `resultRef` and `resultExpiresAt` |
| Status retention longer than result retention | Operation keeps `SUCCEEDED` history while result is no longer downloadable |
| Signed URL expired while file remains | Fresh link can be requested after auth check |
| File passed `resultExpiresAt` | No fresh link issued and no bytes served even if physical cleanup lags |
| Status expired | `410` or `404` per policy and permissions |
| Tenant B user knows Tenant A's `op_901` | Cannot read, cancel, or download A's data |
| User may view status yet cannot cancel | `GET` succeeds, `POST /cancel` denied |
| User's permissions revoked post-initiation | Downloads/new links enforce current permissions per policy |
| Webhook delivered multiple times | Consumer deduplicates events, creates no duplicate side effects |
| Webhook arrives out of order | Never overwrites terminal state with older event |
| Webhook arrives after result expires | Client does not assume file is still available |
| Worker crashes after file upload, before status commit | Reconciles without creating duplicate results or exposing invalid files |
| Two workers pick up job after lease expires | Only one worker commits terminal state/result via fencing/versioning |
| `429 Retry-After` while polling | Client slows down and avoids hot polling |
| Matching status `ETag` | `304` only while permissions and representation remain valid |
| File download interrupted midway | Range/ETag if supported, without creating a new job to resume |
| Download requested before `READY`/`SUCCEEDED` | Appropriate state/error returned, never serves temp file |
| Succeeded job has result purged early by policy | Not mistaken for job `FAILED`; separate access error |
| Cleanup after `CANCELLED` | Never accidentally deletes required ledgers/audits or retained side effects |
| `403`/`404`/`410` errors across tenants | Never leak tenant IDs, report names, or sensitive existence |

### 30.1. Simulating Expiration With a Fake Clock

To test expirations without waiting 7 real days:

```text
Fake clock T0:
    job op_901 SUCCEEDED
    resultExpiresAt = T0 + 24h
    statusExpiresAt = T0 + 7d
    signedUrlExpiresAt = T0 + 5m

T0 + 4m:
    signed URL remains valid if unrevoked

T0 + 6m:
    old signed URL expired
    API can issue fresh link because result has not expired

T0 + 25h:
    API does not issue fresh link
    GET result returns no bytes
    GET operation still shows SUCCEEDED history

T0 + 8d:
    GET operation returns 404/410 per retention policy
```

Test the **exact boundary at `expiresAt`**, clock skew between client and server, and delayed physical cleanup so it never widens access past the deadline.

## 31. Case Study Exercise: Reconciliation Reports and Webhooks

A commerce platform provides `POST /v1/report-exports`, `GET /v1/operations/{id}`, and `POST /v1/operations/{id}/cancel`.

Product requirements:

- Reports run 2–15 minutes, occasionally longer on large datasets.
- Users may request cancellation if the task has not passed the publish step.
- Tasks have a maximum 30-minute execution deadline.
- Operation status is kept 7 days after creation.
- CSV files are kept 24 hours after completion.
- Signed download URLs expire in 5 minutes and can be reissued while the file exists.
- Webhooks emit `report-export.succeeded`, `failed`, and `cancelled`; deliveries may repeat or lag.
- Users may switch tenants/groups during execution.
- Some workers run once; others may retry after lease expiration.
- Web clients sometimes miss `202` responses, and the team proposes re-sending POST with a new key.
- Developers want to return `200 OK, state=CANCELLED` immediately upon receiving cancel to "keep UI simpler."
- Operations wants to delete operation status right when the file expires to save database space.

**Questions:**

1. Design a state machine including at least `QUEUED`, `RUNNING`, `CANCEL_REQUESTED`, `CANCELLED`, `SUCCEEDED`, and `FAILED`.
2. Why should the API not immediately return `CANCELLED` upon receiving the cancel intent?
3. When the job commits `SUCCEEDED` just as cancel arrives, what mechanism settles the terminal state?
4. How can a client locate `op_901` after missing the job-creation response?
5. Distinguish **execution deadline**, **status expiry**, **result expiry**, and **signed URL expiry**.
6. If the signed URL expires after 5 minutes while the file remains for 20 hours, what must the user do?
7. If the file expires after 24 hours while status remains for 7 days, what should the representation return?
8. When a `succeeded` webhook arrives delayed after `cancel_requested`, what should the client trust as current state?
9. A worker crashes after generating the file yet before writing `SUCCEEDED`: how should recovery work?
10. Does a user from another tenant who knows `operationId` have permission to view status, cancel, or download?
11. When may `410 Gone` be used, and when should `404` be returned?
12. Propose at least ten contract tests covering cancellation, expiration, and retrieval correctness.

### Guided Solutions

- **(1)** State machine with cooperative cancellation branch, and immutable terminal states. `TIMED_OUT` can be its own state if required by policy.
- **(2)** The system might not have stopped the worker yet, may be awaiting a safe point, or downstream may not support cancel; `202/CANCEL_REQUESTED` reflects reality honestly.
- **(3)** Version comparison / transaction at the authoritative store; never rely on request arrival order by client clocks.
- **(4)** Use a stable `Idempotency-Key`, persist idempotency outcomes, and provide an intent lookup endpoint where needed.
- **(5)** Deadline caps execution runtime; status retention governs history lookups; result retention governs data lifespan; URL TTL bounds one specific link.
- **(6)** Request a fresh URL after authorization checks without altering the old signature; allowed only while the result remains valid.
- **(7)** Keep operation `SUCCEEDED`, mark `result.available=false`/`EXPIRED` or provide a dedicated download error; never flip the job to failed.
- **(8)** Events are notifications that may lag or repeat. GET the authoritative operation or use sequence/version to determine true state.
- **(9)** Reconcile file version and metadata, commit result if valid or clean up; prevent two workers from double-publishing.
- **(10)** No. Enforce tenant, object permissions, and action permissions; an ID is not a token.
- **(11)** `410` when known purged and allowed to disclose; `404` when non-existent, history unknown, or masked for privacy.
- **(12)** Test cancel/complete races, duplicate cancel, lost `202`, job timeout, status vs. result TTL, expired link, revoked auth, cross-tenant access, webhook reorder/dedup, crash recovery, and cleanup.

**Extended exercise:** Write an OpenAPI spec with create, status, and cancel endpoints; add `GET /report-exports/{id}/content` with `410`. Draw two sequence diagrams: (a) cancel accepted and worker stops at a safe point; (b) cancel arrives after the job committed. Walk through four clock marks with a fake clock and explain why a single `expiresAt` field cannot work.

## 32. Checklist Before Publishing an Asynchronous Task Contract

- [ ] Operation resource has a reliably returned/stored ID and status URL after `202`.
- [ ] API distinguishes accepting a creation request from final business success.
- [ ] State machine, terminal states, and transition rules are documented.
- [ ] Cancellation is a **request** that may be best-effort; `CANCEL_REQUESTED` differs from `CANCELLED`.
- [ ] Published which states are cancellable and the point of no return.
- [ ] Cancel-vs-complete races have an authoritative decider and never overwrite terminal states wrongly.
- [ ] Cancel retries/idempotency do not cause unintended duplicate compensation/cleanup.
- [ ] Workers implement cancel checks, leases/fencing, safe points, and crash recovery.
- [ ] Partial effects, rollback/compensation, and cleanup are described honestly.
- [ ] Caller HTTP timeouts are not confused with job execution timeouts.
- [ ] Execution deadline, cancel window, status retention, and result retention are separate timestamps.
- [ ] Signed URL TTL is not confused with file lifespan; fresh links can be issued if permitted.
- [ ] Idempotency key retention has its own contract, and clients can locate jobs after lost responses.
- [ ] Result expiration does not mutate `SUCCEEDED` into `FAILED`; representations indicate unavailable results clearly.
- [ ] `404`/`410`/`403` policies are explicit and never leak sensitive resource history.
- [ ] Result download/preview/Range/caching enforce permissions and expirations.
- [ ] Polling specifies cadence, `Retry-After` if contracted, backoff, jitter, and rate limits.
- [ ] Webhooks include authentication, event IDs, retry/dedup, ordering handling, and expiry/delivery windows.
- [ ] Webhooks are notifications, not perpetual download permissions or immutable state sources.
- [ ] Audits record actor/user/tenant, cancellations, result accesses, and state transitions without logging excess tokens/PII.
- [ ] Monitoring tracks stuck jobs, cancel latency, expired result accesses, and storage cleanup backlogs.
- [ ] Contract tests cover duplicate POSTs, cancel-vs-commit races, worker crashes, expiry boundaries, revoked auth, and webhook delays.

## 33. Key Takeaways

**An asynchronous task contract does not end at `202 Accepted`.** Clients need an operation resource with explicit states, a cancellation request path, execution deadlines, status retention, and result retrieval lifespans.

**Cancellation does not mean rollback:** `CANCEL_REQUESTED` only confirms the request, whereas `CANCELLED` must reflect that the worker stopped per policy. When cancellation races with completion, an authoritative commit order is required; work with side effects may need compensation or remain confirmed `SUCCEEDED`.

**Expiration is multi-layered:** execution deadlines differ from status TTL, result TTL, signed URL expiry, idempotency retention, and webhook delivery windows. File expiration does not rewrite the history of a succeeded operation; signed link expiration does not mean the file was deleted; HTTP client timeouts do not prove a job never started.

**Re-retrieval must be safe and reliable:** persist operation IDs/idempotency keys, perform authorized status GETs, download exact-version results within retention, handle `404`/`410` per policy, and use polling/webhooks with backoff and deduplication. These commitments tie into HTTP, security, consistency, and compatibility as essential parts of API design.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (`202`, `200`, `204`, `303`, `404`, `409`, `410`, `412`, and HTTP conditionals); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (caches/validators); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (structured errors); [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) (`429`); [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) (navigation links); [RFC 6266 — Content-Disposition](https://www.rfc-editor.org/rfc/rfc6266) (download filenames); [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530) (integrity); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (describing operations and responses).
