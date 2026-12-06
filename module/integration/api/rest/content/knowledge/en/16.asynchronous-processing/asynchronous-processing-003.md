# Job Resources, Status, Progress, and Results

## 1. When a Request Cannot Wait Until Completion

Exporting 500,000 orders to CSV can take several minutes. Holding an HTTP connection open until finished risks client/gateway timeouts and makes tracking hard if the browser closes.

A sound REST design turns the **work in progress into a resource with its own URI**, such as `/exports/jobs/j-7e21`. The initiating request only accepts responsibility for processing; the client later reads status, progress, and retrieves the result once available. This is **asynchronous processing at the HTTP contract level**, not merely slapping `@Async` onto a controller.

This lesson belongs to the **Asynchronous Processing** chapter of the `INTEGRATION_API_REST` module, combining resources, HTTP, idempotency, security, OpenAPI, and Java/Spring testing.

After this lesson, learners can:

- Design the lifecycle **create job → monitor → succeed/fail → retrieve result**.
- Distinguish `202 Accepted` from `201 Created`, `200 OK`, and the job's business state.
- Model state, progress, errors, result URLs, expiration, and job cancellation.
- Protect job creation from duplicate retries and workers from duplicate queue deliveries.
- Implement a Spring/DB/worker skeleton, document it in OpenAPI, and test critical race conditions.

## 2. A Job Is a Resource, Not a Long-Lived HTTP Connection

An illustrative contract:

| Endpoint | Purpose | Typical response |
| --- | --- | --- |
| `POST /exports/jobs` | Request creation of a data export | `202 Accepted`, `Location` pointing to the job |
| `GET /exports/jobs/{jobId}` | Read status/progress/result | `200 OK` with representation |
| `GET /exports/jobs/{jobId}/result` | Fetch the file after job succeeds | `200` returning file or `303` to a secure download URL |
| `POST /exports/jobs/{jobId}/cancellation-requests` | Request cancellation of a running job | `202 Accepted` or state-based response |

`POST /exports/jobs` creates a **work request**: the server accepts it, durably persists job state, and enqueues processing. With this model, we choose **202** because processing is not finished. If an API mainly expresses **creating a job resource that is already complete at request time**, `201 Created` can also fit; the choice must align with published semantics. `202` **is not a promise** that the job will definitely finish: HTTP 202 means the request has been accepted for processing, though processing may not have started, may fail, or may be rejected during execution.

### Creating a Job over HTTP

```http
POST /exports/jobs HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "export-9b29"

{
  "format": "csv",
  "from": "2026-11-01T00:00:00Z",
  "to": "2026-12-01T00:00:00Z"
}
```

```http
HTTP/1.1 202 Accepted
Location: /exports/jobs/j-7e21
Content-Type: application/json
Cache-Control: no-store

{
  "id": "j-7e21",
  "kind": "orders-export",
  "state": "QUEUED",
  "createdAt": "2026-11-18T10:00:00Z",
  "updatedAt": "2026-11-18T10:00:00Z",
  "progress": {
    "stage": "QUEUED",
    "processedItems": 0,
    "totalItems": null,
    "percent": null
  },
  "result": null,
  "error": null,
  "links": {
    "self": "/exports/jobs/j-7e21",
    "cancel": "/exports/jobs/j-7e21/cancellation-requests"
  },
  "pollAfterSeconds": 5
}
```

`Location` here helps the client discover the job URI; the body carries the current representation. `pollAfterSeconds` is an **illustrative API convention**, not a standard HTTP field. Some APIs use `Retry-After` to suggest polling schedules on 202, but wait semantics on 202 must be **clearly published in the contract**; do not assume every HTTP client or proxy understands it as a standard polling directive.

**Invariant:** once the server returns 202 with an ID, the job must already be durably persisted or guaranteed to be queryable and resumable per contract. Returning 202 before writing to the DB and losing the job on process crash is a critical bug.

## 3. A State Machine Is Clearer Than a "done" Boolean

Returning only `{"done":false}` leaves the client unable to tell whether the job is waiting, running, cancellable, or failed. A practical model can use:

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: worker claim
    QUEUED --> CANCELLED: cancel accepted before start
    RUNNING --> SUCCEEDED: result committed
    RUNNING --> FAILED: terminal failure
    RUNNING --> CANCEL_REQUESTED: client asks to cancel
    CANCEL_REQUESTED --> CANCELLED: worker stops safely
    CANCEL_REQUESTED --> SUCCEEDED: completion wins race
    CANCEL_REQUESTED --> FAILED: processing fails
    QUEUED --> FAILED: scheduling failure
    SUCCEEDED --> EXPIRED: retention ends
    FAILED --> EXPIRED: retention ends
    CANCELLED --> EXPIRED: retention ends
```

In this example, `QUEUED` and `RUNNING` are in-progress states; `CANCEL_REQUESTED` is a **pending cancellation request**, with no guarantee it can be cancelled; `SUCCEEDED`, `FAILED`, and `CANCELLED` are processing outcomes; `EXPIRED` reflects the job/result data retention lifecycle.

| State | Meaning | What the client should do |
| --- | --- | --- |
| `QUEUED` | Job accepted, not yet picked up by a worker | Wait/poll on schedule |
| `RUNNING` | Worker is processing | Display progress; do not assume result exists |
| `CANCEL_REQUESTED` | Server recorded cancellation request | Keep monitoring for final outcome |
| `SUCCEEDED` | Result durably produced and ready per contract | Follow `result.href` |
| `FAILED` | Work ended unsuccessfully | Display safe error, consider creating a new job |
| `CANCELLED` | Work stopped per cancellation policy | Stop waiting for a result |
| `EXPIRED` | Job or artifact retention window ended | Start a new request if needed |

Definitions and state transitions must be **enforced server-side**—for instance, preventing a worker from moving `SUCCEEDED → RUNNING`, or two workers from writing conflicting terminal states. **Internal** worker retries can happen while the job remains `RUNNING` or pass through a `RETRY_WAIT` state if the API chooses to expose it; infrastructure retries need not always be surfaced as public states.

## 4. GET Job: HTTP Success Does Not Mean Job Success

When a client queries the status of an existing job:

```http
GET /exports/jobs/j-7e21 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "j-7e21",
  "state": "RUNNING",
  "progress": {
    "stage": "WRITING_FILE",
    "processedItems": 120000,
    "totalItems": 200000,
    "percent": 60
  },
  "result": null,
  "error": null,
  "pollAfterSeconds": 5
}
```

`200 OK` means **the GET on the status resource succeeded**, not that the data export succeeded. Even when the job is `FAILED`, fetching the job's error representation is still typically **200**, with `state: "FAILED"` and an `error` object. Do not return `500` on every GET of a failed job: 500 should describe a **failure handling the current HTTP GET**, not a background failure already recorded as the job's state.

If the job does not exist or access must be hidden, return `404`; unauthorized access can return `403` per policy. Check authorization both when creating and when viewing a job.

### Successful Terminal State

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "j-7e21",
  "state": "SUCCEEDED",
  "finishedAt": "2026-11-18T10:02:10Z",
  "progress": {
    "stage": "DONE",
    "processedItems": 200000,
    "totalItems": 200000,
    "percent": 100
  },
  "result": {
    "href": "/exports/jobs/j-7e21/result",
    "mediaType": "text/csv",
    "sizeBytes": 14802033,
    "expiresAt": "2026-11-25T10:02:10Z"
  },
  "error": null
}
```

**Commit order:** persist the file durably with proper read permissions **before** marking `SUCCEEDED`. Transitioning to SUCCEEDED before the object store holds the file gives the client a broken link. Artifact creation, DB updates, and cleanup must be designed for partial failure at every step; if DB and object storage cannot share a transaction, use a file publication flow and verified state reconciliation.

## 5. Progress Is Meaningful Only When the Server Defines the Denominator

Progress is often mistaken for an “always accurate” percentage counter. In practice, total record counts may be unknown, data may change while being read, or a final step may take longer than all previous steps combined.

| Property | Recommended meaning | Rule |
| --- | --- | --- |
| `stage` | Business-meaningful processing stage | Stable name, e.g., `QUERYING`, `WRITING_FILE`, `UPLOADING` |
| `processedItems` | Number of work units processed | Do not imply exported rows successfully written if filtering applies |
| `totalItems` | Expected total units | Use `null` if unknown; declare if estimated |
| `percent` | Percentage per defined measurement model | `null` if unmeasurable; 0–100 when populated |
| `updatedAt` | Last recorded state/progress timestamp | Helps detect stuck jobs |
| `attempt` | Worker attempt count if exposed | Optional; avoid leaking infrastructure details |

**Do not set `percent = 100` just because all rows were read** if writing or uploading the file is not finished yet. Stages can be weighted, provided this is documented as an estimate. If the total changes or a worker resumes from an earlier checkpoint, percentage can decrease; do not promise **monotonicity** unless the implementation guarantees it. The UI may keep `percent` monotonic intentionally, but never claim it mirrors exact true progress.

For jobs with an unknown denominator (sending webhooks, awaiting approvals, queries with unknown item counts), represent it as:

```json
{
  "state": "RUNNING",
  "progress": {
    "stage": "QUERYING",
    "processedItems": 12400,
    "totalItems": null,
    "percent": null
  }
}
```

which is far better than a fabricated percentage. Do not update the DB on every single row of a huge job; checkpoint or update progress at reasonable intervals or batch sizes to balance write cost and observability lag.

## 6. Background Processing Errors and Downloading Results

A job can fail once the worker is running, **after** the initiating request received 202. HTTP cannot send a “final response” back over an already-ended request; the client must read status or receive notifications through a registered channel.

```http
GET /exports/jobs/j-7e21 HTTP/1.1

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "j-7e21",
  "state": "FAILED",
  "finishedAt": "2026-11-18T10:01:22Z",
  "error": {
    "type": "https://api.example.test/problems/export/source-unavailable",
    "code": "export.source_unavailable",
    "title": "Unable to complete export",
    "retryable": true
  },
  "result": null
}
```

This is the **API's own job error model**, not a standard HTTP Problem Details response for the GET request. An API may reuse `type`/`title` fields, but must specify how job errors are represented. `retryable: true` only hints at creating a **new job per contract rules**, not an instruction for infinite retries. Do not put exceptions, SQL, internal storage paths, or customer data in the error.

When the job succeeds, the client calls:

```http
GET /exports/jobs/j-7e21/result HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: text/csv
Content-Disposition: attachment; filename="orders-export.csv"
Cache-Control: private, no-store

order_id,total_minor_units
ord-1,123000
ord-2,45000
```

The download endpoint must **check authorization** for the job and artifact on every GET; do not rely on a guessable URL pointing to public object storage. Another option is returning `303 See Other` to a short-lived signed URL; that approach must enforce expiration, scope, and rules preventing token leakage via logs/Referer. If the result has expired, `410 Gone` can be used for a result resource that once existed and is no longer available, or `404` per hiding/retention policy. Document this in the contract.

**Export data consistency:** background jobs may read continuously changing data. If the export must reflect a precise point in time, the request needs an *as-of* timestamp, snapshot/watermark, or versioned data mechanism; merely having a job ID does not make a long-running read a consistent snapshot.

## 7. Bounded Polling; SSE/Webhooks Are Optional

Clients can periodically call `GET /exports/jobs/{id}`, but must not poll relentlessly. Minimal rules: use the server-provided URI; continue only while state is non-terminal; apply `pollAfterSeconds` per contract with non-negative jitter; stop upon exceeding deadline/max attempts or when the user stops watching. On `429`/`503`, honor `Retry-After` if present; `401`/`403` errors must be handled via auth rather than hot retries. A timeout on GET does not mean the job failed.

```typescript
type Job = {
  state: "QUEUED" | "RUNNING" | "CANCEL_REQUESTED"
    | "SUCCEEDED" | "FAILED" | "CANCELLED" | "EXPIRED";
  pollAfterSeconds?: number;
};
const terminal = new Set(["SUCCEEDED", "FAILED", "CANCELLED", "EXPIRED"]);

async function monitorJob(url: string, signal: AbortSignal): Promise<Job> {
  for (let attempt = 0; attempt < 120; attempt++) {
    const response = await fetch(url, {
      signal, credentials: "include", cache: "no-store"
    });
    if (response.status === 429 || response.status === 503) {
      await waitAccordingToRetryAfter(response, signal);
      continue;
    }
    if (!response.ok) throw new Error("Unable to read job");
    const job = await response.json() as Job;
    if (terminal.has(job.state)) return job;
    await waitWithPositiveJitter(
      Math.max(1, Math.min(job.pollAfterSeconds ?? 5, 60)), signal
    );
  }
  throw new Error("Polling limit exceeded");
}
```

The TypeScript snippet is pseudocode: `waitAccordingToRetryAfter` and `waitWithPositiveJitter` are project-defined and must support cancellation and deadline checks. Production code also needs network timeout handling, URL/scheme/host restrictions, and avoiding sending credentials to untrusted origins. For multi-hour jobs, the UI can pause polling and resume later using the safely stored job URI.

**SSE/webhooks** can deliver progress faster, but dropped connections, duplicates, and out-of-order events can still happen. SSE needs reconnection; webhooks need signatures, replay protection, destination URL controls, and idempotent consumers. **GET job remains the canonical source of state** to reconcile missed notifications.

## 8. Job Cancellation Is a Request, Not an Instant Guarantee

The client sends:

```http
POST /exports/jobs/j-7e21/cancellation-requests HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: "cancel-j-7e21"
Content-Type: application/json

{"reason":"Export no longer needed"}
```

```http
HTTP/1.1 202 Accepted
Location: /exports/jobs/j-7e21
Content-Type: application/json

{"id":"j-7e21","state":"CANCEL_REQUESTED"}
```

Workers must check the cancellation flag at **safe checkpoints** (before expensive phases, between batches, before publishing the file), then roll back or clean up temporary artifacts per policy. However:

- A `QUEUED` job can be cancelled immediately.
- A `RUNNING` job may transition to `CANCEL_REQUESTED` and stop after a few seconds.
- A worker may already commit the result right when cancellation arrives: **SUCCEEDED can win the race**.
- Terminal jobs can return `409 Conflict`, `200`, or another idempotent response per contract; never claim every cancellation always succeeds.

If `DELETE /exports/jobs/{id}` is used, **explicitly specify** whether it means cancelling execution, deleting metadata, or both; those two meanings must not be ambiguous. A `cancellation-requests` resource clearly expresses creating a **cancellation request**.

## 9. Idempotency: Preventing Duplicate Job Creation and Queue Reprocessing

A client may send `POST /exports/jobs`, the server creates the job, and the response is lost on the network. Uncontrolled retries create multiple exports, burn CPU, and can cause repeated side effects.

**HTTP idempotency keys** are an application contract: for the same caller/scope, key, and payload fingerprint, the server returns the same acceptance/job outcome per published rules. Reusing a key with a different payload must be rejected, e.g., `409 Conflict`; do not treat keys as a system-wide “random cache.”

Safe workflow:

1. The client generates a new key **for one export intent**; retries of that intent keep the same key.
2. The server binds the key to caller/tenant, endpoint, and normalized parameter hash; enforce a unique constraint in the DB.
3. Write **job + idempotency record + outbox event in the same transaction** before returning 202.
4. Requests with the same key, payload, and scope receive the same job (per response replay policy).
5. Requests with the same key but a different payload are rejected—never silently create a new job.
6. Publish the key TTL, limits, and post-expiration behavior; do not promise eternal deduplication if keys are only retained for a few days.

**HTTP idempotency differs from worker idempotency.** Queues often deliver **at least once**. A worker crashing after processing but before acking causes the event to be redelivered. Thus workers need:

- Conditional job claiming with state/lease/fencing tokens, preventing two workers from writing terminal states concurrently.
- Batch checkpoints where helpful, with resume/cleanup logic.
- Unique identifiers for artifacts, events, and side effects so redelivering the same message never exports data or charges twice.
- Message ack **only after** durably persisting progress/results; track retries and dead-letter queues.

In-process `@Async` can suit short tasks without durability guarantees; it **does not natively provide durable queues, recovery, or exactly-once processing**. “Exactly once” across multiple systems should never be promised without designing and proving every side-effect boundary.

## 10. Transaction Boundaries and Worker Model

A reliable execution flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    participant O as Outbox publisher
    participant Q as Queue
    participant W as Worker
    participant S as Object storage
    C->>A: POST /exports/jobs + Idempotency-Key
    A->>D: Transaction: create job + idempotency + outbox
    D-->>A: Commit
    A-->>C: 202 + Location /exports/jobs/{id}
    O->>D: Read unpublished outbox
    O->>Q: Publish job-created event
    Q->>W: Deliver (may duplicate)
    W->>D: Conditional claim + mark RUNNING
    W->>S: Write temporary artifact
    W->>S: Publish durable result
    W->>D: Conditional SUCCEEDED + result metadata
    W-->>Q: Ack
    C->>A: GET /exports/jobs/{id}
    A->>D: Read status
    A-->>C: 200 SUCCEEDED + result link
```

**Transactional outbox** closes the gap between DB writes and event publishing: the server never emits an event before writing the job (avoiding “ghost jobs”), nor writes the job hoping the publish never gets lost. Outbox and job share a transaction; the publisher may send duplicates, so downstream must stay idempotent.

### Conditional State Transitions in the DB

```sql
-- A worker claims the right to run a QUEUED job.
UPDATE export_jobs
SET state = 'RUNNING',
    version = version + 1,
    started_at = CURRENT_TIMESTAMP
WHERE id = :job_id
  AND tenant_id = :tenant_id
  AND state = 'QUEUED'
RETURNING id, version;
```

If no row is returned, the worker **must not proceed**: the job may already be claimed or cancelled. Real implementations also need **leases, recovery when a worker dies, and fencing tokens** for long-running jobs; a CAS on `QUEUED` only resolves the initial claim race, not a worker dying while `RUNNING`. Every progress or terminal-state update must verify that the claim token/version is still valid.

During export, temporary files may exist even if the DB rolls back; enforce cleanup rules with TTLs. Only emit `SUCCEEDED` once the artifact is published and verified to exist; if the DB update fails after upload, retries must **reuse or clean up** the artifact by job ID to avoid unbounded duplication.

## 11. Java/Spring: Durable Job Creation, Separating Controller from Worker

The Java 17+/Spring Boot 3 example below illustrates the HTTP contract; services, repositories, and policies are project abstractions that must implement validation, authorization, error mapping, and transactions.

```java
record CreateExportRequest(String format, Instant from, Instant to) {}
record ExportJobView(String id, String state, Object progress,
                     Object result, Object error) {}

@RestController
@RequestMapping("/exports/jobs")
class ExportJobController {
    private final ExportJobService service;
    ExportJobController(ExportJobService service) { this.service = service; }

    @PostMapping
    ResponseEntity<ExportJobView> create(
            @Valid @RequestBody CreateExportRequest request,
            @RequestHeader("Idempotency-Key") String key,
            Authentication principal) {
        ExportJobView job = service.accept(request, key, principal);
        return ResponseEntity.accepted()
            .location(URI.create("/exports/jobs/" + job.id()))
            .cacheControl(CacheControl.noStore()).body(job);
    }

    @GetMapping("/{id}")
    ResponseEntity<ExportJobView> get(
            @PathVariable String id, Authentication principal) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore())
            .body(service.getAuthorized(id, principal));
    }

    @PostMapping("/{id}/cancellation-requests")
    ResponseEntity<ExportJobView> cancel(
            @PathVariable String id, Authentication principal) {
        return ResponseEntity.accepted()
            .body(service.requestCancel(id, principal));
    }
}
```

**Service boundary:** within a single transaction, validate permissions/quota and parameters, compute the canonical fingerprint, look up a record matching `(tenant, operation, idempotencyKey)`, return the existing job if the payload matches, or throw 409 if different. Otherwise, persist `job(QUEUED) + idempotency record + outbox event` and commit **before returning 202**. You must place a **UNIQUE constraint** in the DB and handle races between two POSTs with the same key; merely checking existence with SELECT then INSERT is insufficient.

The worker pulls the job ID from the queue, claims with a **lease + fencing token**, processes in batches, saves checkpoints, and checks the cancellation flag. Only after the artifact is durably published does it transition to `SUCCEEDED` via a conditional update preserving the claim. Upon duplicate message delivery or an old worker waking after losing its lease, no second result or transition may be created. Example flow:

```text
queue event(jobId)
  -> tryClaimWithLease(jobId): if null, ignore
  -> RUNNING; read batches, checkpoint, renew lease
  -> if cancelled: clean temp files, record CANCELLED while still holding claim
  -> if completed: publish artifact, record SUCCEEDED + result
  -> if recoverable error: bounded retry; terminal -> FAILED
  -> ack/nack queue based on durable outcome
```

**Do not use plain `@Async` as the durability mechanism** for important jobs: process restarts can lose work. You need queues/outboxes, worker recovery, lease expiration, idempotent side effects, and temp-file cleanup. The HTTP layer does not wait for the worker to finish.

## 12. Security and Operations

Jobs and artifacts can contain sensitive data, so **every POST, GET status, cancellation, and result download must authorize the caller/tenant**. An unguessable ID does not replace authorization. When the worker runs in the background, it must enforce the verified data scope or re-evaluate applicable policies rather than blindly trusting client-supplied parameters.

| Risk | Essential control |
| --- | --- |
| Cross-tenant access | Owner/scope in DB, authorization on every endpoint |
| Oversized jobs, queue abuse | Concurrency quotas, data limits, rate limits, and admission control |
| File leakage via URL | Authenticated download endpoint or short-lived signed URLs; never log tokens |
| Worker crash or duplicate run | Leases, fencing, checkpoints, idempotent side effects, and retry budgets |
| Excessive polling load | `pollAfterSeconds`, 429/Retry-After, jitter, and deadlines |
| Temporary/expired artifacts | TTLs, cleanup, 404/410 or expired state per contract |
| Sensitive payloads in queue/logs | Pass job IDs instead of raw data; redact info, restrict access |

**Retention:** e.g., artifacts live 7 days and job metadata 30 days. If the file expired while the job record remains, clients need a clear signal; do not leave result links failing ambiguously. **Observability:** measure queue wait time, execution duration, job counts by state, FAILED/CANCELLED ratios, retries/lease expirations, and polling rates. Do not use IDs, tokens, or payloads as metric labels. SLOs should measure QUEUED-to-terminal duration, not just HTTP 202 rate.

## 13. OpenAPI: Explicitly Publishing HTTP Statuses and Job States

OpenAPI 3.0.3 excerpt (schemas/security simplified to focus on semantics):

```yaml
openapi: 3.0.3
info: {title: Orders Export API, version: 1.0.0}
paths:
  /exports/jobs:
    post:
      summary: Accept an export request
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema: {type: string}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [format, from, to]
              properties:
                format: {type: string, enum: [csv]}
                from: {type: string, format: date-time}
                to: {type: string, format: date-time}
      responses:
        '202':
          description: Job recorded, not yet guaranteed complete
          headers:
            Location: {schema: {type: string}}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Job'}
        '409': {description: Idempotency-Key reused with a different payload}
        '422': {description: Invalid export parameters}
        '429': {description: Limit exceeded}
  /exports/jobs/{id}:
    get:
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string}
      responses:
        '200':
          description: Job may be running or already terminal
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Job'}
        '404': {description: Job not found or not authorized to disclose}
components:
  schemas:
    Job:
      type: object
      required: [id, state]
      properties:
        id: {type: string}
        state:
          type: string
          enum: [QUEUED, RUNNING, CANCEL_REQUESTED,
                 SUCCEEDED, FAILED, CANCELLED, EXPIRED]
        progress: {type: object}
        result: {type: object, nullable: true}
        error: {type: object, nullable: true}
        pollAfterSeconds: {type: integer, minimum: 1}
```

A complete contract should add `GET /result`, the cancellation endpoint, security, state-specific schemas, cache headers/policies, Problem Details, job/artifact retention lifetimes, and idempotency key scope/TTL. Fields like `pollAfterSeconds`, `progress`, `result`, and `error` are **API conventions**, not mandatory HTTP fields.

## 14. Testing the Full Lifecycle, Not Just Status 202

| Test | Outcome to prove |
| --- | --- |
| Valid POST | 202 + Location; QUEUED job and outbox committed |
| Same key/payload | Same job; only one processing intent |
| Same key/different payload | 409; no new job created |
| Two concurrent POSTs with same key | Unique constraint prevents duplicates |
| Queue delivers event twice | Worker claim/idempotency prevents two results |
| Worker crashes while RUNNING | Lease expires, bounded resume/retry |
| GET RUNNING | HTTP 200, progress may be null if unestimable |
| Success | Artifact actually exists before SUCCEEDED; authorized download |
| Background failure | GET HTTP 200 with state FAILED/safe error |
| Cancel racing completion | Only one valid terminal transition |
| Tenant B accesses A's job | Cannot GET, cancel, or download |
| TTL expired | Result no longer accessible; 404/410 per contract |

```java
// JUnit-style pseudocode: helpers defined by the project.
@Test
void duplicateSubmissionDoesNotCreateSecondJob() {
    HttpResult a = postExport("key-1", validBody());
    HttpResult b = postExport("key-1", validBody());
    assertEquals(202, a.status());
    assertEquals(a.location(), b.location());
    assertEquals(1, countJobsForKey("key-1"));
    assertEquals(1, countOutboxIntentsForKey("key-1"));
}

@Test
void backgroundFailureIsJobStateNotFailedGet() {
    String id = acceptExport();
    worker.fail(id, "export.source_unavailable");
    HttpResult response = getJob(id);
    assertEquals(200, response.status());
    assertEquals("FAILED", response.json("state"));
    assertEquals("export.source_unavailable", response.json("error.code"));
}
```

Test races with barriers/latches and independent transactions, not `Thread.sleep`. After a concurrent cancellation attempt, wait for a terminal state and verify **there are no two terminal writes**; never treat `CANCEL_REQUESTED` lingering forever as a pass. Duplicate-handling tests must inspect real artifacts/events, not just count HTTP responses. If exporting against a snapshot, reconcile hashes, row counts, and monetary totals at the cutoff timestamp.

## 15. Exercise and Self-Check Questions

**Exercise:** Build `POST /reports/jobs` to export sales reports taking 1–5 minutes, visible only within the caller's tenant, cancellable, and with result files expiring after 48 hours. Deliver five artifacts:

1. **HTTP contract:** request/response 202 + Location, GET status 200, download result 200 or 410 when expired, clear 409/422/429 errors.
2. **State machine:** QUEUED/RUNNING/SUCCEEDED/FAILED/CANCEL_REQUESTED/CANCELLED, detailing the cancel-vs-completion race.
3. **Persistence:** transaction writing job + idempotency + outbox, worker claim/lease, and publishing SUCCEEDED only after durable artifact storage.
4. **Security:** owner/tenant authorization on all endpoints; quotas, TTLs, download URLs, and safe logging data.
5. **Tests:** concurrent duplicate POSTs, duplicate queue events, crash/recovery, failed job, cancellation race, downloading an expired file, and cross-tenant access.

**Self-check:**

- Why does 202 not commit the job to completion, and when is 201 Created also appropriate?
- Why is HTTP 200 on a GET for a job with `state=FAILED` not contradictory?
- When should `progress.percent` be `null` and never promised to increase monotonically?
- Why must the artifact be durably published before SUCCEEDED?
- How does a cancellation request differ from deleting job metadata? Who wins the cancel/completion race?
- How do HTTP idempotency keys and worker idempotency handle two different kinds of duplication?
- Why do SSE/webhooks not replace the GET status source of truth?
- Which test proves there cannot be two terminal outcomes?

**Key takeaway:** Separate **request acceptance** from **task outcome** with a durably persisted job resource that has its own URI. `202` describes acceptance, `GET job` returns state/progress, and result/error/cancellation reflect the lifecycle. Idempotency, transactional outbox, worker leases, authorization, and race testing make background execution reliable beyond a simple `@Async` method.
