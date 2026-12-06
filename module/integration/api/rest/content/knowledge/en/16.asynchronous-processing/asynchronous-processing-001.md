# When to Separate Request Acceptance from Work Completion

> **Chapter:** Asynchronous Processing  
> **Module:** `INTEGRATION_API_REST` — designing REST APIs around resources, URIs, HTTP methods, and status codes, with clear data contracts; practicing error handling, idempotency, authentication, authorization, and testing using Java/Spring or equivalent technology.

An HTTP request does not necessarily have to wait for the entire business task to finish. For example, exporting a report of millions of transactions can take several minutes; keeping a `POST` connection open until the file is ready is prone to timeouts, wastes resources, and leaves the client unsure whether the work has even started.

The solution is to **separate two milestones**:

1. **Acceptance:** authenticate, validate input preconditions, and persist a job durably enough that processing can continue.
2. **Completion:** a worker executes, updates status, and records the result or failure reason; the client checks progress via another resource.

The hard part is not spinning up another thread: the API must tell the truth about the current outcome, never lose work after responding, never run side effects twice when the client retries, and provide a tracking mechanism after the initial HTTP connection has closed.

## Learning Objectives

After this lesson, you will be able to:

- Decide **when to process synchronously and when to return `202 Accepted`** based on latency requirements, durability, dependencies, and user experience.
- Design the contract `POST` acceptance → `GET` status → access result; distinguish HTTP status from business state.
- Build a durable intake flow and worker in Java/Spring, avoiding misuse of `@Async` as a reliable queue.
- Control retries, idempotency, post-acceptance processing errors, security, retention, and backpressure.
- Write HTTP, transaction, and worker tests proving that the guarantees are actually met.

## 1. Making the Decision: Is Asynchronous Processing Really Needed?

There is no threshold such as “every request longer than 1 second must return `202`” that fits every API. Compare **completion time and variance** against your SLO, client/gateway timeouts, business requirements, and the cost of holding connections open.

| Scenario | Synchronous is usually suitable when | Asynchronous is worth considering when |
| --- | --- | --- |
| Reading or updating a small resource | Results are fast, stable, and the transaction completes within the latency budget. | Requires combining long-running processing, multiple dependencies, or resource-intensive workflows. |
| Generating reports/exports | Small queries, returning results immediately in predictable time. | Must scan large datasets, build large files, with duration ranging from seconds to minutes. |
| Image/video processing | Small transformations with clear resource bounds. | Transcoding, AI inference, or long batches where multiple workers and retry capability are needed. |
| Bulk data import | Only a few rows, fast validation and commit. | Tens of thousands of records needing progress tracking, per-row errors, and rerun capability. |
| Sending emails/notifications | The client only needs the send request recorded, not confirmation of end-to-end delivery. | Providers are slow, quotas fluctuate, policy-based retries are needed; delivery status is required. |
| Payments/order placement | The client **must know immediately** an authoritative outcome to continue the flow, and the system can meet the SLO. | Dependencies yield delayed results; the business allows `PENDING` with lookup/reconciliation channels. |

### Five Questions Before Splitting

1. **Which SLO is affected?** 95% of requests responding fast while 1% take three minutes may require an architectural split rather than simply raising timeouts.
2. **What does the client need to know immediately?** “Report export request accepted” is different from “Report file ready” and different from “Order paid.”
3. **Can the operation be deferred?** If the result is needed right away to make a safe decision, returning `202` may merely push the hard responsibility onto the client.
4. **Is there a mechanism to persist work durably?** If the process dies immediately after sending the response, will the job still be executed or transparently marked failed?
5. **Is the added complexity worth it?** Queues, workers, state machines, retries, idempotency, monitoring, and data cleanup all have to be operated.

**Principle:** use synchronous processing for short tasks whose correct outcome can be confirmed within the time budget. Separate acceptance from completion when duration is uncertain, dependencies are prone to slowness, load is spiky, or the business requires long-running orchestration **and** can tolerate the final result arriving later.

## 2. HTTP Semantics: What Does 202 Say and Not Say?

**`202 Accepted`** means the request **has been accepted for processing, but the work is not yet complete**; processing may not even have started yet and may later be rejected or fail. RFC 9110 describes `202` as a **noncommittal** response, and HTTP has no mechanism for the server to send back a new status code replacing an already-completed response.

Therefore, an API returning `202` should provide a way to determine the **current status** or a path to a job monitor. That is application contract design, not a guarantee that every `202` on the Internet has a polling endpoint.

| Response | Appropriate meaning |
| --- | --- |
| **200 OK** | The current request succeeded; may return data or a result. |
| **201 Created** | The request was fulfilled and resulted in the creation of a resource as described by the HTTP contract; usually includes `Location` pointing to the new resource. |
| **202 Accepted** | The server accepted the request for work **not yet completed**; the client must track the outcome later if needed. |
| **204 No Content** | The request succeeded with no response body; do not use it to claim completion when work is only queued to run. |
| **4xx** | The request was rejected **before acceptance**, e.g., invalid payload, missing permission, conflict, or client quota exceeded. |
| **5xx** | The server could not process/accept the request due to a server-side error; the client must handle an uncertain outcome when no response is received. |

**Distinguish two kinds of “created”:** if the client requests creating **the job resource itself** and that operation completes, `201` can be right. If the client requests **exporting a report** and the system has only accepted the export request, `202` expresses the report-processing state more accurately. Do not choose the status code solely because the backend inserted an `operations` row.

`Location` in a `202` response can be defined by the **API contract** as the URI of the job monitoring resource. Do not assume that `Location` on every `202` carries the same mandatory semantics as `Location` on `201`. `Retry-After`, if used to suggest a polling interval, must also be clearly documented in the contract; it does not mean the result is guaranteed to finish after that many seconds.

## 3. Contract Design: Exporting Reports via an Operation Resource

Suppose a user needs a transaction report over a date range. The API selects these resources:

- `POST /api/exports`: request creation of an export.
- `GET /api/operations/{operationId}`: look up **processing status**.
- `GET /api/exports/{exportId}/file`: download the result **after success**, if authorized.

### 3.1 Accepting the Request

```http
POST /api/exports HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: export-2026-11-18-user-task-01

{
  "fromDate": "2026-11-01",
  "toDate": "2026-11-17",
  "format": "CSV"
}
```

After authenticating, validating, checking quota, and **durably persisting acceptance**, the server can return:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/operations/op-7f2
Retry-After: 5
Cache-Control: no-store

{
  "operationId": "op-7f2",
  "state": "QUEUED",
  "statusUrl": "/api/operations/op-7f2",
  "submittedAt": "2026-11-18T09:00:00Z"
}
```

`QUEUED` is the **application state**; `202` is the **HTTP status of the acceptance request**. Field names and timestamps in the example are an illustrative contract, not a mandatory HTTP format.

### 3.2 Tracking Progress

```http
GET /api/operations/op-7f2 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op-7f2",
  "state": "RUNNING",
  "progressPercent": 45,
  "updatedAt": "2026-11-18T09:00:12Z"
}
```

`200 OK` means **the status lookup succeeded**, not that the export succeeded. `progressPercent` should only be emitted if it can be measured with reasonable reliability; do not fabricate percentages just because a worker is running.

When processing completes:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op-7f2",
  "state": "SUCCEEDED",
  "result": {
    "exportId": "exp-a91",
    "href": "/api/exports/exp-a91/file"
  },
  "completedAt": "2026-11-18T09:01:40Z"
}
```

The client then issues `GET` to the result URL with appropriate access permissions. Another API might use `303 See Other` to redirect from the operation to the result upon success, **if the redirect rule is published**; there is no requirement to use `303`.

### 3.3 If the Worker Fails

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op-7f2",
  "state": "FAILED",
  "error": {
    "code": "EXPORT_SOURCE_UNAVAILABLE",
    "message": "The report could not be generated.",
    "retryable": true
  },
  "completedAt": "2026-11-18T09:01:40Z"
}
```

Do not change the status of the **previously sent `202` response** to `500`. Here the GET operation endpoint itself works normally, so `200` is appropriate even though **the job failed**. Only if the GET operation endpoint itself encounters a system error should an appropriate 5xx code be used.

`error.code` is intended for the client to handle; do not put stack traces, SQL, connection details, or sensitive content into the response. You can choose Problem Details (RFC 9457) for **pre-acceptance HTTP** errors, and a stable error structure inside the operation resource for **post-acceptance** errors.

## 4. Lifecycle: States and Transition Semantics Must Be Published

A minimal state machine:

```mermaid
stateDiagram-v2
    [*] --> QUEUED: Durably accepted
    QUEUED --> RUNNING: Worker claim
    RUNNING --> SUCCEEDED: Result saved
    RUNNING --> QUEUED: Controlled retry
    RUNNING --> FAILED: Unrecoverable error / max attempts reached
    QUEUED --> CANCELLED: Cancelled before running
    RUNNING --> CANCELLED: Cancellation confirmed
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

**`RUNNING → QUEUED`** here merely illustrates one way to organize retries; some systems keep `RUNNING` with an incremented `attempt` or use a `RETRY_WAIT` state. What must stay consistent is the public contract and actual worker behavior.

| State | Meaning | GET operation response |
| --- | --- | --- |
| `QUEUED` | Work persisted, waiting for a worker. | `200` with `state=QUEUED`. |
| `RUNNING` | Worker is executing; may retry internally. | `200` with `state=RUNNING`. |
| `SUCCEEDED` | Final result has been recorded. | `200`, with result URI if applicable. |
| `FAILED` | Could not complete under the defined policy. | `200`, with safe error code and description. |
| `CANCELLED` | Cancelled per business rules, no further processing. | `200`, with cancellation info if permitted. |

**Cancellation does not automatically mean every side effect can be rolled back.** If the job already called an external provider, the API needs to define “best-effort cancellation,” the point of no return, and a reconciliation process. An endpoint `POST /api/operations/{id}/cancel` can return `202` if cancellation itself is asynchronous; returning `409` if already in a non-cancellable state is an appropriate contract choice.

The **retention** period of operations must be published. After retention expires, `410 Gone` can be returned when the server knows the resource is intentionally no longer available, or `404` per policy; do not delete the result while leaving `SUCCEEDED` with a broken link and no expiration rule.

## 5. Critical Point: Acceptance Must Be Durable Before Returning 202

Distinguish two implementations:

**Not reliable enough if using only an in-process thread:**

```java
@PostMapping("/exports")
ResponseEntity<Void> create(@RequestBody ExportRequest request) {
    executor.execute(() -> generateExport(request));
    return ResponseEntity.accepted().build();
}
```

If the JVM restarts right after `202`, the in-memory work can be lost. `@Async` or `CompletableFuture.runAsync` runs work off the request thread, **does not by itself create a durable queue**, does not guarantee continuation after a crash, and does not handle retries or distributed coordination on its own.

**Design with durable acceptance guarantees:**

```mermaid
sequenceDiagram
    participant C as Client
    participant API as Spring REST API
    participant DB as Database
    participant W as Worker
    C->>API: POST /api/exports + Idempotency-Key
    API->>DB: Transaction: operation + idempotency + outbox
    DB-->>API: COMMIT succeeded
    API-->>C: 202 + Location: /api/operations/op-7f2
    W->>DB: Claim job / read outbox
    DB-->>W: Eligible job
    W->>W: Execute, bounded retries
    W->>DB: Persist final state + result
    C->>API: GET /api/operations/op-7f2
    API->>DB: Read state with authorization
    API-->>C: 200 + SUCCEEDED / FAILED
```

If accepting via a message broker, the API must **confirm durable broker acceptance** according to the chosen guarantee level before claiming acceptance. When using a **transactional outbox**, writing the operation and outbox happens in the same DB transaction, and a publisher/worker dispatches the work afterward. Distinguish clearly between “request persisted” and “worker processed.”

A typical failure chain:

| Failure point | Correct behavior |
| --- | --- |
| DB fails to commit operation/outbox. | **Do not** return `202` as durably accepted; return an appropriate server error so the client can check/retry safely. |
| DB commits, but the 202 response is lost on the network. | The job still exists; the client can retry with the **same idempotency key** to receive the operation ID again. |
| Worker dies mid-execution. | The lease expires and the job is claimed/retried per policy; the job is not lost just because a process died. |
| Worker finishes, but message ack is lost. | The message may be redelivered; the handler must be idempotent and not create duplicate results/side effects. |
| Worker fails permanently. | Record `FAILED` with a reason code and store internal details for investigation; do not leave it `RUNNING` forever. |

Job resources need a **deadline**, retry limits, stuck-job detection, locks/leases, and a cleanup process. A queue is not an “infinite buffer”: when the queue is full or there is no capacity within the SLA, the API can reject before accepting (`429` for client quota or `503` when the service is overloaded) instead of accepting everything and letting it wait indefinitely.

## 6. Idempotency and Responses When the Client Resubmits a Request

If the client loses the response after `POST`, it does not know whether the request **never reached the server**, **was saved**, or **already started running**. Creating a new operation on every retry can produce two identical reports, two emails, or even two unintended side effects.

Under the illustrative contract, the client sends a stable `Idempotency-Key` for the **same logical task**. The server stores at minimum:

- Key scope: tenant/user and appropriate operation type.
- The key and fingerprint of the canonicalized request.
- The operation ID created on the first request.
- Key retention expiration and post-expiration handling.

Behavior:

| Call | Handling |
| --- | --- |
| New key, valid payload. | **Atomically** write operation + key + outbox, return `202` and tracking URI. |
| Existing key, **same** payload within validity window. | Return the same operation reference or stored response per contract; **do not create a new job**. |
| Existing key, **different** payload. | Reject with a conflict code (e.g., `409`); do not treat as a safe retry. |
| Two requests with the same key arrive concurrently. | Use a **unique constraint/transaction** so only one operation is created; do not rely on check-then-insert (`SELECT` then `INSERT`). |

**API-level idempotency is not enough if the worker has external side effects.** You need deduplication by operation ID in the worker, idempotency keys in downstream provider protocols where available, unique constraints, or reconciliation. In distributed systems, queues often deliver messages **at least once**; safe design does not rely on assuming “each message definitely runs only once.”

For file exports, a retry may generate temporary artifacts multiple times upon failure; publish a single **authoritative logical result** for the operation rather than multiple conflicting paths.

## 7. Java/Spring: Thin Controller, Acceptance Transaction, and Separate Worker

The following example focuses on the acceptance and tracking contract. This is an **intentional skeleton** that must be integrated with entities/repositories, authentication, DB transactions, queue/outbox, validation, and exception mapping in a real project.

### 7.1 Controller Only Reflects What Has Been Recorded

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import java.net.URI;
import java.time.LocalDate;

record ExportRequest(
    @NotNull LocalDate fromDate,
    @NotNull LocalDate toDate,
    @NotNull String format
) {}

record AcceptedOperation(String id, String state) {}
record OperationView(String id, String state, String resultHref,
                     String errorCode) {}

interface ExportOperations {
    // Implementation ensures durable acceptance commits before returning.
    AcceptedOperation submit(String idempotencyKey, ExportRequest request);
    OperationView findAuthorized(String operationId);
}

@RestController
@RequestMapping("/api")
class ExportController {
    private final ExportOperations operations;

    ExportController(ExportOperations operations) {
        this.operations = operations;
    }

    @PostMapping("/exports")
    ResponseEntity<AcceptedOperation> start(
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @Valid @RequestBody ExportRequest request) {

        // Service must check tenant/user, date limits, and quota.
        AcceptedOperation op = operations.submit(idempotencyKey, request);

        return ResponseEntity.accepted()
            .location(URI.create("/api/operations/" + op.id()))
            .header("Retry-After", "5")  // Example API polling policy.
            .body(op);
    }

    @GetMapping("/operations/{id}")
    ResponseEntity<OperationView> getStatus(@PathVariable String id) {
        return ResponseEntity.ok(operations.findAuthorized(id));
    }
}
```

**Note:** if a required `@RequestHeader` is missing, Spring usually returns a request error (typically `400`), but a production API should return Problem Details with a clear error code; never promise `202` when a required key is missing. `format` needs an allowlist, the start date must not be after the end date, and the request must pass permission/limit checks before acceptance.

### 7.2 Writing Operation and Outbox in One Transaction

Application service pseudocode:

```java
@Transactional
public AcceptedOperation submit(String tenantId, String key,
                                ExportRequest request) {
    String fingerprint = canonicalFingerprint(request);

    // Sketch only: requires unique(tenant_id, operation_type, key).
    // Must handle same-key races via constraint + separate transaction after rollback.
    ExistingSubmission previous = idem.find(tenantId, "EXPORT", key);
    if (previous != null) {
        if (!previous.fingerprint().equals(fingerprint)) {
            throw new IdempotencyConflict();
        }
        return previous.acceptedOperation();
    }

    Operation op = operations.insertQueued(tenantId, request);
    idem.insert(tenantId, "EXPORT", key, fingerprint, op.id());
    outbox.insert("EXPORT_REQUESTED", op.id());

    // Transaction commits when the Spring-proxied method completes.
    // If the transaction rolls back, the caller must not send 202.
    return new AcceptedOperation(op.id(), "QUEUED");
}
```

This snippet is **not complete production code**. The `find → insert` check still has a race without a unique constraint and proper handling of `unique violation`. A transaction that failed a constraint error generally cannot continue being used to read and return results; roll back and look up the existing operation in a **new transaction**, or use an atomic insert-if-absent appropriate to the database.

If using a broker instead of an outbox, pinpoint the exact moment **the broker has durably accepted** the message; do not return `202` before receiving the required confirmation.

### 7.3 Independent Worker and Status Updates

Worker implementation pseudocode:

```text
poll or receive job ID
→ claim job atomically (lease + owner + attempt)
→ check cancelled/expired/deadline
→ execute in bounded steps
→ save result durably
→ transition to SUCCEEDED
→ acknowledge delivery

on transient failure:
  persist retry policy/nextAttempt; release/renew lease safely
on permanent failure or max attempts:
  transition to FAILED with safe error code
on duplicate delivery:
  observe terminal state/result; do not repeat external side effect
```

With Spring, the worker can run in a separate application, use `@Scheduled` to poll the outbox, or integrate a broker consumer. **`@Async` is only an execution-scheduling convenience** and does not replace a durable queue, retries, leases, deduplication, or monitoring. Workers must avoid unbounded processing, enforce concurrency limits, and handle graceful shutdown.

## 8. Polling, Webhooks, and How Clients Track Progress

### Polling

The client receives `Location` and periodically issues `GET` on the operation. Best practices:

1. Poll according to the contract's `Retry-After`/`pollAfterSeconds` if present; use bounded backoff and jitter to avoid synchronizing thousands of clients.
2. Stop upon reaching a terminal state: `SUCCEEDED`, `FAILED`, or `CANCELLED`.
3. Have a client-side deadline, e.g., stop showing a spinner while still allowing the user to check back later.
4. Distinguish status-query errors (`401`/`403`/`404`/`5xx`) from an operation being `FAILED` inside a `200` body.
5. Do not fetch the result URL if the operation is not `SUCCEEDED` or access permission has expired.

### Webhook/Callback

Webhooks can reduce polling when the client is a system with a callback endpoint. They **do not replace the status resource** in every design: callbacks can be lost, duplicated, or arrive out of order, requiring a way to re-check state.

When using webhooks, you need: proper signature/secret verification, replay protection, bounded retries, event ID deduplication, and **never trusting callbacks to arrive first or only once**. A browser application without a public endpoint typically uses polling or an authenticated push channel such as WebSocket/SSE if interactive requirements warrant it.

### Do Not Misuse the Concept of “Progress”

`progressPercent=75` is only meaningful when the unit of measurement is clear, such as 750/1,000 rows processed. For multi-phase jobs (read → compute → write file → upload), a simple percentage is easily misleading. Return `phase` and timestamps, or simply `RUNNING` if no sufficiently reliable measurement exists.

## 9. Errors, Access Control, and System Capacity

### Before Acceptance

The API must still perform checks that can be determined immediately:

| Scenario | Typical response | Effect |
| --- | --- | --- |
| Unreadable JSON or missing required header. | `400 Bad Request`. | Does not create an operation from an invalid request. |
| Syntactically valid payload violating data rules. | `400` or `422` per validation contract. | Client fixes input before retrying. |
| Unauthenticated / unauthorized to create export. | `401`/`403`. | Does not expose others' jobs or data. |
| Existing idempotency key with different payload. | `409 Conflict` per contract. | Prevents creating a conflicting duplicate job. |
| User/tenant quota exceeded. | `429 Too Many Requests`. | Client slows down, optionally honoring `Retry-After`. |
| Queue/storage unavailable; cannot persist durably. | `503 Service Unavailable` or appropriate 5xx. | Does not pretend work was accepted. |

### After Acceptance

Do not try to return a “final HTTP error” for a `POST` that already finished. Record the `FAILED` reason on the operation resource, while GET on the operation can still return `200`. If error details need a standard format, the `error` field can use properties similar to Problem Details or link to an error resource; there is no need to turn the operation resource itself into `application/problem+json`.

### Security

- `operationId` must be hard to guess or always authorized; **an unguessable ID does not replace authorization**.
- Only the request owner or authorized roles may query status and download results; re-verify authorization on every GET.
- Do not put tokens, report contents, or personal data in `Location`/status URLs.
- Result downloads may require short-lived signed URLs and scoped permissions; do not issue URLs valid for too long.
- Define retention limits for files/operations, delete on schedule, and keep report contents out of logs.
- When returning per-user metadata, use an appropriate cache policy (`Cache-Control: no-store` is a conservative choice).

## 10. Testing: Proving Both Acceptance and Completion

A test suite that only checks whether `POST` returns `202` is **insufficient**. It will not catch jobs lost after a crash or workers executing side effects twice.

| Test | Scenario | What must be verified |
| --- | --- | --- |
| T01 — valid acceptance | POST export with a new key. | `202`; `Location` matches contract; operation durably exists in `QUEUED`. |
| T02 — invalid payload | Missing date or `fromDate > toDate`. | 4xx per contract; **no new operation/outbox**. |
| T03 — persistence failure | DB/broker cannot persist durably. | No false `202`; no “ghost” job. |
| T04 — retry after lost response | Acceptance commits, but HTTP response is lost. | Retry with same key/payload returns the **same operation**, no duplicate. |
| T05 — same key, different payload | POST different content with the same key. | `409`; original job remains intact. |
| T06 — two concurrent POSTs with same key | Two requests race to create one export. | Only **one operation and one logical job** are accepted. |
| T07 — successful processing | Worker claims and writes file. | Operation transitions `QUEUED → RUNNING → SUCCEEDED`; result accessible after commit. |
| T08 — permanent failure | Worker cannot process per policy. | Operation becomes `FAILED`; GET returns `200` + safe error code. |
| T09 — worker crash | Worker stops before ack. | After lease/recovery, job is not lost; no duplicate result created. |
| T10 — duplicate message delivery | Same job ID delivered twice. | Consumer is idempotent; no repeated external side effect. |
| T11 — polling while running | GET operation in `RUNNING`. | `200` + running status; no premature download URL exposed. |
| T12 — another tenant reads job | Token does not belong to owner. | `403` or `404` per security contract; no metadata leaked. |
| T13 — overload | Queue or tenant quota full. | `429/503` per policy; no unbounded acceptance. |
| T14 — retention | Operation past retention period. | `404/410` per contract, result link not leaked. |
| T15 — concurrent cancellation | Client cancels just as worker nears completion. | Only one consistent terminal state; does not claim rollback of non-cancellable side effects. |

### MockMvc Example Testing the Acceptance Contract

```java
// Assumes @AutoConfigureMockMvc, @MockBean, or a configured test double.
@Test
void acceptedOperationHasMonitorUri() throws Exception {
    when(operations.submit(eq("export-once"), any()))
        .thenReturn(new AcceptedOperation("op-7f2", "QUEUED"));

    mvc.perform(post("/api/exports")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", "export-once")
            .content("""
                {"fromDate":"2026-11-01",
                 "toDate":"2026-11-17","format":"CSV"}
                """))
        .andExpect(status().isAccepted())
        .andExpect(header().string(
            "Location", "/api/operations/op-7f2"))
        .andExpect(jsonPath("$.operationId").value("op-7f2"))
        .andExpect(jsonPath("$.state").value("QUEUED"));
}
```

This example verifies the **HTTP contract**, but because it mocks the service it **does not prove** durability or atomicity. Add integration tests with a real database and outbox: verify operation + idempotency record + outbox commit together or roll back together; then test worker crash/retry per your implementation mechanism.

### The Most Important Test Case

```text
Given  client uses the same Idempotency-Key K to create export X.
When   server commits operation O but loses the response;
       client retries POST with K;
       worker receives the same job ID twice due to redelivery.
Then   there is only one logical operation O;
       state of O can advance to SUCCEEDED or FAILED;
       no duplicate authoritative results/side effects occur;
       GET O returns consistent final status with access control.
```

If this scenario has not been verified, the API has not proven its promise of “request accepted and trackable” with `202` alone.

## 11. Operational Observability: The SLO of “Accepted” Differs from “Completed”

Splitting into two phases also means having **two groups of measurement targets**:

| Metric | Question to answer |
| --- | --- |
| Acceptance latency p95 | Do clients receive `202` quickly and stably? |
| Accepted-to-start delay | How long does a job wait in the queue before a worker runs it? |
| Accepted-to-terminal latency p95/p99 | How long from acceptance to `SUCCEEDED/FAILED/CANCELLED`? |
| Queue depth / oldest job age | Is the queue growing unbounded or are jobs stuck? |
| Success/failed/cancelled ratio | Is business work actually completing, not just accepting jobs? |
| Worker attempts / redeliveries | Are retries/duplicate deliveries abnormal? |
| Stuck/expired leases | Are workers dying mid-run without job recovery? |
| Idempotency replays/conflicts | Are clients retrying properly or misusing keys/payloads? |

A service with **99.99% successful `202` responses** where **20% of jobs never leave QUEUED** is still failing its business objective. Set alerts on queue age, completion deadlines, and terminal failures, not solely on the HTTP `5xx` rate.

When logging and emitting metrics, use route templates and stable error codes; avoid high-cardinality metric labels like operation IDs, user IDs, or tokens. Attach a correlation/trace ID to link the acceptance request with the worker and final status per retention policy.

## 12. Short Exercise: Choosing the Right Split Point

Design an API that accepts requests to import a CSV file of up to 200,000 rows into a product management system. Requirements: users must know the upload was accepted, track the number of rows processed, view failed rows, and avoid duplicate records when retrying after a network disconnect.

Complete four parts:

1. **Sync/async decision:** explain why an HTTP request should not be held waiting for 200,000 rows to import, while identifying which checks—authorization, format/file-size/quota validation, and storing the input file—must finish at acceptance.
2. **HTTP contract:** define `POST /api/imports` returning `202` and `Location` to `/api/operations/{id}`; define representations for `QUEUED`, `RUNNING`, `SUCCEEDED`, and `FAILED`.
3. **Java/Spring:** describe the transaction recording operation/outbox and the worker processing in batches with checkpoints, leases, idempotency by import ID + row identity, and per-row data error capture.
4. **Testing:** design tests for lost response after commit, two POSTs with the same key, worker crash halfway through the file, row data errors, quota exceeded, another tenant's token, and downloading results upon completion.

### Acceptance Criteria Hints

A solution passes when it **does not** return `202` before durable job persistence is in place, does not treat `202` as final success, has clear operation states, bounds retries, and prevents duplicate logical imports. When the input file is valid but some rows are invalid, a **partial success** policy must be published: either record success/failure counts and an error file, or fail the whole import; never leave the client guessing.

## 13. Pre-Implementation Checklist

- [ ] There is a concrete reason to split: unstable latency, slow dependencies, long batches, or orchestration/retry needs.
- [ ] Clients are not misled into thinking `202` means business completion.
- [ ] Requests rejected before acceptance return proper 4xx/5xx codes; no half-baked jobs created.
- [ ] Operation + idempotency mapping + outbox/broker acceptance are durably recorded before `202`.
- [ ] `Location`/status URL and `QUEUED/RUNNING/SUCCEEDED/FAILED` representations are published.
- [ ] GET operation enforces authorization, exposes result metadata, errors, and clear retention limits.
- [ ] Worker has claim/lease, bounded retries, deadlines, and a dead-letter or permanent-failure workflow.
- [ ] Duplicate deliveries and client retries do not create multiple logical side effects.
- [ ] Queue has bounded capacity, rate limits/backpressure, and stuck-job alerts.
- [ ] Polling/webhooks have timeout, security, and load-shedding policies.
- [ ] Integration tests cover commit/rollback, retry after lost response, crash, redelivery, and tenant isolation.
- [ ] SLOs track **accepted-to-terminal**, not only `202` request latency.

**Conclusion:** Separate acceptance from completion when the system **cannot or should not promise a final outcome within a single HTTP request lifecycle**, yet can **reliably record and track the work**. `202 Accepted` is the protocol part; the operation resource, durable acceptance, idempotency, workers, and failure testing turn it into a production-usable REST API design.
