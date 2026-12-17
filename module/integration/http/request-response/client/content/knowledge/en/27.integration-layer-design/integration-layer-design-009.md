# Criteria for Moving to Background Processing When Calls Exceed Business Wait Budgets

## 1. Context: HTTP Clients Can Wait Longer Than Users and Business Rules Allow

This lesson belongs to the **Integration Layer Design** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module targets reliable HTTP client design, from URIs, headers, methods, responses, and authentication to timeouts, retries, connection pooling, observability, and testing network failures.

Suppose Order Service calls a Partner Fulfillment API to create a batch of shipping labels. Normally, the Partner replies in 700 ms. At end-of-day, however, a request can take 45–90 seconds as the partner checks inventory, calculates fees, and generates multiple documents. The sales UI can only ask staff to wait roughly 3 seconds.

There are two **distinct** questions:

1. **How long should the system keep the HTTP connection open waiting for a result?** This is a decision about UX, business wait budgets, SLOs, and resources.
2. **If we cannot wait, how do we ensure the work still executes, can be queried, retried, and never creates duplicate results?** This is an architectural decision about background processing, durability, and asynchronous contracts.

**Moving to background processing does not mean "raising the timeout" or "spawning a thread and returning 202."** You must define where job state is durably persisted, who owns the outcome, how duplicates are prevented, when work terminates, and how recovery works after crashes.

### Lesson Objectives

You will be able to:

- Distinguish **business timeout**, HTTP client timeout, overall deadline, reverse proxy timeout, and actual external processing time.
- Build a **latency budget** and use p95/p99 percentiles, tail latency, variance, and resource cost to choose synchronous vs. background execution.
- Recognize long-running operation types: large reads, uploads/exports, resource-creation commands, fan-out, manual steps, or event-waiting workflows.
- Design command-acceptance APIs using `202 Accepted`, `Location`, `Retry-After`, status resources, and final outcomes.
- Persist work durably via database/job tables plus queues/outboxes where needed; understand at-least-once delivery, deduplication, and state transitions.
- Handle retries, circuit breakers, timeouts, cancellation, and **unknown outcomes** without creating duplicate side effects.
- Integrate Spring RestClient/WebClient with background workers, polling, or callbacks.
- Protect tenants, credentials, idempotency keys, job payloads, and observability.
- Test accepted-but-not-durable crashes, crashes after side effects, queue overload, and client disconnects.

**Scope:** Java 17+, Spring Framework 6.x / Spring Boot 3.x; patterns are illustrative architectures rather than a complete production service. Queue library details, JDBC/JPA, OAuth, database isolation, and HTTP APIs must be implemented per each system's contract.

## 2. Five Clocks That Must Not Be Equated

An integration call can be governed by several distinct timers:

| Clock | Example | Who Decides? | When It Expires |
|---|---|---|---|
| **Business/UX wait budget** | UI can wait at most 3 seconds | Product/SLO/business flow | User needs a "processing" status or clear error |
| **End-to-end request deadline** | Ingress → dependencies → response ≤ 2.5 seconds | API service/gateway | Stop starting new work that cannot finish in time |
| **HTTP connect timeout** | 1 second to connect to Partner | HTTP client/transport | Connection error; uncertain whether server ever received |
| **Read/response timeout** | No response within 2 seconds | HTTP client/transport | Aborts/closes exchange per API; side effects may exist |
| **Async job deadline** | Complete within 10 minutes | Product/operations/workflow | Job times out/fails or enters reconciliation per policy |

Additional timers exist for connection-pool acquisition, proxies/load balancers, DNS/TLS, message brokers, database locks, and callback delivery. They do not necessarily start or end together.

**A timeout does not prove the partner stopped working.** The client may stop waiting while the server already accepted the command, is still running, or already created the shipping batch. This is central when deciding to move work into the background.

### 2.1. Transport Timeouts Differ from Business Completion Time

```mermaid
sequenceDiagram
    participant UI as Browser
    participant API as Order API
    participant Partner as Fulfillment API
    UI->>API: POST /shipments
    API->>Partner: POST /batches
    Note over UI,API: UX budget 3 seconds
    Note over API,Partner: HTTP read timeout 2 seconds
    Partner->>Partner: Processes for 40 seconds
    API-->>UI: 504 or application-layer timeout
    Partner->>Partner: Batch may already be created
    Note over API,Partner: Outcome cannot be inferred from timeout
```

If the UI retries POST on seeing 504, the Partner can create a second batch. Even after Order API moves execution to a background worker, **idempotency and reconciliation remain necessary** whenever the Partner operation has side effects.

### 2.2. Overall Deadline Differs from the Sum of Individual Timeouts

One request may traverse:

```text
queue wait        150 ms
pool acquisition   70 ms
DNS + connect     200 ms
TLS                80 ms
request write      30 ms
partner compute  1700 ms
body read         120 ms
business mapping   80 ms
response write     40 ms
-------------------------
total            2470 ms
```

With a 2.5-second API SLO, 2,470 ms consumes nearly the entire budget. Adding a retry with a 2-second timeout is unrealistic. **Propagate remaining deadlines across layers** and reserve time for mapping, database commits, and response writing.

Practical calculation:

```text
remaining = request_deadline - now
partner_attempt_budget =
    min(configured_partner_timeout, remaining - reserve_for_response)
```

Use a monotonic clock (such as `System.nanoTime()` in a single process) to measure elapsed time. Cross-service deadlines require clock-skew-tolerant durations rather than trusting timestamps from untrusted clients.

### 2.3. A Fast Response Does Not Equal Completed Work

An API can accept work in 100 ms and take minutes to finish. That improves **acceptance response latency**, not **business completion time**. Track two distinct SLOs:

- **Acceptance SLO:** time to authenticate, validate, and durably persist the job.
- **Completion SLO:** time from accepted to succeeded/failed/expired.

Measuring only the p99 of HTTP 202 responses can make dashboards look green while queues back up and customers wait hours. Always track completion latency and backlog age.

## 3. Practical Criteria for Moving to Background Processing

No single threshold like "anything over 5 seconds must be async" fits every domain. Decisions depend on latency distributions, SLOs, side effects, caller patience, upstream SLAs, durability, and work volume.

| Criterion | Keep Synchronous When… | Prefer Background Processing When… |
|---|---|---|
| **Business wait budget** | p95/p99 stays comfortably under deadline | Tail latency routinely breaches budgets or partner SLAs |
| **Latency variance** | Most requests are stable and bounded | Duration fluctuates wildly with batches/partners/human approvals |
| **Immediate result needed?** | UI cannot proceed without an instant result | UI can show pending state and notify later |
| **Max duration predictable?** | Clear upper bound exists | Cannot guarantee bounded completion inside a single request |
| **Operation type** | Short read-only queries, low fan-out | Large exports, imports, emails, batches, document generation, reconciliation |
| **Resource pressure** | Connections/threads stay well within budgets | Many long requests tie up pools, memory, worker threads, or sockets |
| **Fault & restart tolerance** | Caller can idempotently retry without surviving restarts | Work must survive pod restarts or browser disconnects |
| **Ordering/side effects** | Single atomic call with clear outcome | Multi-step side effects needing retries/compensation/status lookups |
| **Upstream capability** | Fast and stable synchronous API | Upstream itself uses async job APIs/polling/webhooks |
| **System capability** | No queue/persistence and short needs | Durable store, workers, capacity controls, and monitoring exist |
| **Caller contract** | Clients expect only 200 with full result | Clients handle 202, polling, callbacks, and idempotency |
| **Sensitivity/authorization** | Context stays live in-request | Scopes/credentials can be managed securely over time |

### 3.1. Decision Rules

1. **Measure**, never guess from one timeout: inspect p50/p95/p99, deadline misses, network errors, concurrent in-flight counts, queue times, and downstream limits.
2. **Clarify business boundaries:** does the user need an immediate answer, or is receiving a `jobId` to check later acceptable?
3. **Identify irreversible or dangerous-to-retry actions:** payments, shipments, emails, bookings.
4. **Check downstream contracts:** are operation IDs, status lookups, idempotency keys, webhooks, or export jobs offered?
5. **Ensure persistence and ownership:** if a pod dies right after returning accepted, does the work survive?
6. **Enforce capacity and deadlines:** never queue unboundedly; bound both wait time and execution time.
7. **Define unknown-outcome handling:** HTTP timeouts after sending commands must query status or reconcile, never blindly re-POST.
8. **Measure completion latency and reliability**, not just 202 acceptance speed.

A simple litmus test: **If a pod restarts immediately after returning 202, can the user still look up the job and will the system complete or cleanly terminate it?** If "no," the background design is not durable enough.

### 3.2. Numerical Example: Decide by p99, Not Averages

Suppose weekly partner response times are:

| Metric | Fulfillment Create | Inventory Lookup |
|---|---:|---:|
| Median p50 | 850 ms | 60 ms |
| p95 | 4.8 s | 140 ms |
| p99 | 27 s | 350 ms |
| Timeout / unknown-outcome rate | 2.5% | 0.02% |
| UX wait budget | 3 s | 800 ms |
| Can caller proceed with pending? | Yes | No during checkout validation |

Fulfillment creation breaches the wait budget in the tail and creates side effects; prefer **command acceptance + durable job + idempotency + status lookup**. Inventory lookup fits synchronous execution with short timeouts, business-appropriate cache/fallbacks, and failing closed when stock cannot be verified.

**These figures are illustrative**, not universal thresholds. Decisions must reflect actual SLOs and downstream behavior.

## 4. Architectural Options: More Than Just Sync vs. "Spawn a Thread"

At least five models exist:

| Model | Idea | When to Use | Trade-Off |
|---|---|---|---|
| **Fully synchronous** | Wait for Partner, then return 200/201 | Short work, immediate result mandatory | Coupled to tail latency |
| **Bounded sync BFF** | Call Partner within budget, return controlled error/fallback | Short lookups/validations | Does not solve genuinely long tasks |
| **App-owned async job** | API persists durable job, returns 202, worker executes | Exports, imports, batches, multi-step workflows | Requires queues/persistence/status/recovery |
| **Partner-owned async job** | Backend triggers Partner job, saves `partnerJobId`, polls/receives webhooks | Partner exposes a real async API | Requires local↔remote mapping and reconciliation |
| **Event-driven workflow** | Persist events/outbox, consumers advance multi-step flow | Long multi-service processes needing decoupling | Eventual consistency, at-least-once, ordering, complex observability |

**Reactive `WebClient` does not turn a 60-second call into background processing.** It frees blocking threads while waiting on I/O, yet if the frontend HTTP response still waits 60 seconds, **the business wait budget is still violated**.

Similarly, `CompletableFuture` or `@Async` only switches execution threads. When jobs and state live only in RAM, a process crash loses work after returning accepted.

### 4.1. Synchronous Flow

```mermaid
sequenceDiagram
    participant UI as UI
    participant API as Order API
    participant P as Partner
    UI->>API: POST /batches
    API->>P: POST /batches
    P-->>API: 201 + batchId
    API-->>UI: 201 + batchId
```

Pros: simple and straightforward single-request consistency. Cons: response time is exposed to Partner and every intermediate hop.

### 4.2. Background Flow with Durable Jobs

```mermaid
sequenceDiagram
    participant UI as Browser / caller
    participant API as Order API
    participant DB as Job store + outbox
    participant Q as Queue
    participant W as Worker
    participant P as Partner API
    UI->>API: POST /batch-jobs + Idempotency-Key
    API->>API: Authenticate, authorize, validate
    API->>DB: Transaction: INSERT job + outbox
    DB-->>API: COMMIT
    API-->>UI: 202 + Location: /batch-jobs/J1
    DB->>Q: Outbox dispatcher publishes J1
    Q->>W: Job J1 (at-least-once)
    W->>DB: Claim J1 with lease/fencing token
    W->>P: POST /batches + provider idempotency key
    P-->>W: 201 + partnerBatchId
    W->>DB: Persist terminal result + status
    W->>Q: Ack message
    UI->>API: GET /batch-jobs/J1
    API->>DB: Read status
    DB-->>API: SUCCEEDED + result reference
    API-->>UI: 200 + status
```

Return 202 only after **acceptance** is durably persisted per contract. If the queue publisher fails temporarily, the outbox lets the dispatcher publish after the API response has returned. Eventual consistency must be explicit; 202 **does not guarantee business success**.

### 4.3. When the Partner Already Offers an Async API

If the Partner exposes:

```text
POST /exports -> 202 + remoteOperationId
GET /exports/{remoteOperationId} -> PENDING/SUCCEEDED/FAILED
GET /exports/{remoteOperationId}/file -> binary
```

Our backend can persist a local job mapped to `remoteOperationId` and poll or await webhooks instead of blocking a frontend request for the file. Still:

- Persist the remote operation ID before considering initiation finished.
- If the POST creating the remote job times out before replying, the outcome may still be **UNKNOWN**.
- Use a partner idempotency key and key-based status lookup if supported.
- If the remote job finishes while a callback is lost, polling/reconciliation must catch it.
- Never let the Partner's API dictate authorization/ownership of local jobs.

## 5. Designing an Asynchronous HTTP Contract

A standard approach creates a resource representing the operation.

### 5.1. Submitting a Command and Receiving 202 Accepted

```http
POST /api/v1/fulfillment-jobs HTTP/1.1
Host: order.example.com
Authorization: Bearer <access-token>
Idempotency-Key: 7cbac7d5-a0b1-4ba1-9553-688b4f364a10
Content-Type: application/json

{
  "orderIds": ["ord-100", "ord-101"],
  "shippingMethod": "STANDARD"
}
```

When valid and durably persisted:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/fulfillment-jobs/job-918
Retry-After: 3
Cache-Control: no-store

{
  "id": "job-918",
  "status": "QUEUED",
  "acceptedAt": "2026-12-11T04:20:00Z",
  "statusUrl": "/api/v1/fulfillment-jobs/job-918"
}
```

`202 Accepted` indicates **the request was accepted for processing and processing is not yet complete**. Never infer from 202 that the job will succeed, the queue processed it, or the Partner transaction committed.

`Location` provides the resource path to check status; `Retry-After` suggests when to poll next (per API contract), not a completion ETA guarantee. `Cache-Control: no-store` suits sensitive or frequently changing status payloads; choose caching policies per requirements.

If work completes immediately within the request and the contract allows it, the API may return `200 OK`/`201 Created` with the actual result, though **consistent rules** are essential so clients don't confuse 202 and 201 semantics. Another option is always creating a job resource and returning 202/201 for the *job*, cleanly separating job resources from domain resources.

### 5.2. Status Resources Are Official APIs, Not "In-RAM Variables"

```http
GET /api/v1/fulfillment-jobs/job-918 HTTP/1.1
Host: order.example.com
Authorization: Bearer <access-token>
```

In-progress response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Retry-After: 5
Cache-Control: no-store

{
  "id": "job-918",
  "status": "RUNNING",
  "progress": {
    "done": 20,
    "total": 100
  },
  "updatedAt": "2026-12-11T04:21:10Z"
}
```

Completed response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "job-918",
  "status": "SUCCEEDED",
  "result": {
    "batchId": "batch-333",
    "resourceUrl": "/api/v1/fulfillment-batches/batch-333"
  },
  "completedAt": "2026-12-11T04:22:45Z"
}
```

Failed response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "job-918",
  "status": "FAILED",
  "error": {
    "code": "PARTNER_REJECTED",
    "message": "One or more orders are not eligible"
  }
}
```

**Note:** The last payload is a *job status resource*, not an RFC 9457 problem document, hence `application/json`. Use `application/problem+json` only for bodies conforming to Problem Details; for HTTP errors on the status endpoint itself, design dedicated error responses with matching statuses and schemas.

### 5.3. Distinguish Status Endpoint HTTP Status from Job Business Status

- `GET /jobs/J1 -> 200` means **reading the job succeeded**, not that the job succeeded.
- A body with `status: FAILED` means **the job failed**.
- `GET -> 404` may mean the job does not exist or the caller is unauthorized to know it exists (per security policy).
- `GET -> 403` means the caller lacks permission to read the job per contract.
- `GET -> 410` can indicate the job/result passed retention and was purged, if defined by API.
- `GET -> 429/503` is a status-API error, not proof the job failed.

Clients must never treat HTTP 200 on a status poll as job success.

### 5.4. Most Progress Cannot Be Measured as an Exact Percentage

Many jobs are non-linear: a Partner might validate in 1 second and process for 50 seconds, or total steps may be unknown. Never fabricate `progress=95%` without reliable metrics. Expose `QUEUED`, `RUNNING`, `WAITING_FOR_PARTNER`, `SUCCEEDED`, or `FAILED` with timestamps, current stage, and estimated completion only when backed by real data.

### 5.5. A Useful State Machine

```mermaid
stateDiagram-v2
    [*] --> QUEUED: accepted + persisted
    QUEUED --> RUNNING: worker claims
    RUNNING --> WAITING_RETRY: retryable failure
    WAITING_RETRY --> QUEUED: backoff elapsed
    RUNNING --> SUCCEEDED: committed result
    RUNNING --> FAILED: permanent error
    RUNNING --> UNKNOWN: ambiguous partner outcome
    UNKNOWN --> RUNNING: reconciliation confirms safe retry
    UNKNOWN --> SUCCEEDED: result found
    UNKNOWN --> FAILED: definitive failure
    QUEUED --> CANCELLED: cancel before execution
    WAITING_RETRY --> CANCELLED: cancel before attempt
    RUNNING --> CANCEL_REQUESTED: caller asks cancellation
    CANCEL_REQUESTED --> CANCELLED: safe stop confirmed
    CANCEL_REQUESTED --> SUCCEEDED: side effect already committed
    QUEUED --> EXPIRED: queue deadline elapsed
    WAITING_RETRY --> EXPIRED: job deadline elapsed
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

This is **one design**, not a mandatory HTTP standard. For every transition edge, define atomic updates, transition permissions, idempotency, and which actor/worker may perform it. Add `WAITING_CALLBACK`, `COMPENSATING`, or `PARTIAL_SUCCESS` when business rules require.

**Never turn every timeout into FAILED.** If a side-effectful POST could have been executed by the Partner, transition to `UNKNOWN` or `WAITING_RECONCILIATION`. Such states need a path to resolution rather than staying stuck forever without alerts or recovery.

## 6. Idempotency: The Core of Asynchronous Command Acceptance

Suppose a caller sends `POST /fulfillment-jobs`, the server creates job `J1`, and the 202 response drops. The caller retries. Without idempotency, the server creates `J2` and the Partner ultimately creates two batches.

### 6.1. Scope Idempotency Keys Properly

```text
idempotency_identity =
    (tenant_id, authenticated_principal_or_client,
     operation_type, idempotency_key)
```

Not every system needs principal in the key, yet you must ensure **keys cannot collide or be misused across tenants or operation types** and remain properly authenticated. Store a `request_fingerprint` over canonicalized business inputs to catch key reuse with altered payloads.

Rules:

1. **New key + valid payload:** create the job once and store the mapping.
2. **Same key + same payload within retention window:** return the same `jobId`/acceptance result per contract.
3. **Same key + different payload:** return `409 Conflict` or contract-defined error; **never modify the original job**.
4. **Key past retention:** explicitly define whether it counts as a new request; never mislead callers into assuming keys last forever.
5. **Same intent toward Partner:** use one stable partner idempotency key rather than generating a new UUID per retry attempt.

```mermaid
sequenceDiagram
    participant C as Caller
    participant A as Order API
    participant DB as Job database
    C->>A: POST + Idempotency-Key K
    A->>DB: INSERT (tenant, K, fingerprint, J1)
    DB-->>A: COMMIT
    Note over C,A: 202 response lost
    C->>A: Retry POST + same K + same payload
    A->>DB: Lookup (tenant, K)
    DB-->>A: J1 already exists
    A-->>C: 202 + Location /jobs/J1
```

### 6.2. Never Rely on Unlocked SELECT-then-INSERT

Two concurrent requests can both observe "key missing" and both insert jobs. Protect with a database **unique constraint** on the idempotency key, a transaction, and unique-conflict handling: read the winning record and compare fingerprints.

```sql
CREATE TABLE integration_jobs (
    job_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    operation_type TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    state TEXT NOT NULL,
    payload_ciphertext BYTEA,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    job_deadline_at TIMESTAMPTZ,
    lease_owner TEXT,
    lease_version BIGINT NOT NULL DEFAULT 0,
    lease_expires_at TIMESTAMPTZ,
    row_version BIGINT NOT NULL DEFAULT 0,
    result_reference TEXT,
    remote_operation_id TEXT,
    safe_error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (tenant_id, operation_type, idempotency_key)
);
```

`payload_ciphertext` illustrates storing protected requests. Never put raw credentials/PII into queue messages; store references to encrypted, access-controlled data. If keys are scoped per caller, add that column to the unique constraint and queries.

### 6.3. Ingress Job Idempotency Differs from Partner Idempotency

Sending the same key `K` returns `J1` at the API, yet `J1`'s worker can still run twice due to message redelivery or crashes. **Two layers** are required:

- **Ingress idempotency:** never create multiple local jobs for the same intent.
- **External side-effect idempotency:** never create multiple batches/payments/shipments at the Partner for the same local job.

If the Partner lacks idempotency keys, use operation lookups/reconciliation or a unique business reference enforced by the Partner. You cannot guarantee exactly-once remote side effects solely with a database lock inside Order Service.

## 7. Persist Jobs Durably Before Returning Accepted

### 7.1. Anti-Pattern: Fire-and-Forget Inside HTTP Controllers

```java
@PostMapping("/shipments")
ResponseEntity<Void> create(@RequestBody ShipmentInput input) {
    CompletableFuture.runAsync(() -> partnerClient.create(input));
    return ResponseEntity.accepted().build();
}
```

Problems:

- Request returned 202, yet the JVM may die immediately afterward; the job vanishes.
- No job ID, status, retry, or deduplication.
- Thread pool may saturate or reject tasks unbeknownst to the caller.
- Security context, tenant, and user tokens can drop or leak on another thread.
- Exceptions inside the future go unobserved.
- Caller never learns whether it failed or created a side effect at the Partner.

`@Async`, `CompletableFuture`, or manual `subscribe()` are not durable job systems. They can be used **inside worker execution** with proper lifecycles and persistent state, but never replace job tables/queues.

### 7.2. Two Common Durability Strategies

**A. Database table as a queue:** in one transaction, write a `QUEUED` job; workers claim via conditional leases. Fits moderate throughput, tight transactions, and simple ops, though you must avoid scan/lock contention and build retries, dead-lettering, and metrics.

**B. Database + transactional outbox + message broker:** in the same transaction, write the job and an outbox event; a dispatcher publishes to a broker; workers process. Fits multi-consumer events or high throughput, while requiring acceptance of at-least-once delivery, idempotent consumers, and outbox-lag monitoring.

**No automatic distributed transaction spans a database and a broker.** Running `database INSERT` followed by `broker.publish` without an outbox risks broker failure after DB commit, stranding the job. Publishing before DB commit lets workers receive messages before the job row exists.

### 7.3. Illustrative Transactional Outbox

```sql
CREATE TABLE job_outbox (
    event_id UUID PRIMARY KEY,
    job_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);

BEGIN;

INSERT INTO integration_jobs (
    job_id, tenant_id, operation_type, idempotency_key,
    request_fingerprint, state, payload_ciphertext,
    created_at, updated_at
) VALUES (
    :jobId, :tenantId, :operationType, :idempotencyKey,
    :fingerprint, 'QUEUED', :encryptedPayload,
    NOW(), NOW()
);

INSERT INTO job_outbox (
    event_id, job_id, event_type, payload, created_at
) VALUES (
    :eventId, :jobId, 'JOB_QUEUED',
    jsonb_build_object('jobId', :jobId), NOW()
);

COMMIT;
```

The outbox dispatcher reads unpublished rows, sends to the broker, and marks them published. If the dispatcher crashes between publish and marking published, the message emits **twice**. Workers must be idempotent, claim jobs conditionally, and never duplicate external side effects. Broker messages should carry only `jobId`/tenant references; fetch sensitive payloads from a protected store.

### 7.4. Return 202 Only After Commit

```text
Validate + authorize
    -> insert job and outbox in one transaction
    -> commit succeeds
    -> HTTP 202 Accepted

If commit fails:
    -> 5xx/503 or appropriate error status
    -> DO NOT say "accepted"
```

If the 202 network response drops after commit, ingress idempotency lets the caller retry and retrieve the exact same job. That is why acceptance must be **durably stateful**, not a side effect outside the transaction.

## 8. Workers Receiving Work: Conditional Leases, Retries, and State Transitions

Queues normally provide **at-least-once** delivery: a message may be redelivered if a consumer crashes before ACK or if broker visibility timeouts expire. Even when a broker advertises "exactly-once" within its internal pipeline, an HTTP POST to a Partner remains outside that transactional scope.

Workers should implement:

1. **Claim** jobs with conditional state/lease checks rather than reading and running unlocked.
2. **Re-check** that the job is still `QUEUED`/`RETRYABLE`, within deadline, and not cancelled.
3. **Transition to `RUNNING`**, recording attempt number, lease owner, fencing token, and attempt deadline.
4. **Call the Partner** using the stable request ID/idempotency key persisted on the job.
5. **Classify responses**: success, business rejection, retryable transport error, or ambiguous outcome.
6. **Persist outcome** via compare-and-set on job version/lease token.
7. **Acknowledge message** after durable state is updated or retry is scheduled.
8. If a worker crashes, the lease expires; another worker reclaims and continues via **idempotency/reconciliation**, never blindly sending an uncontrolled new command.

### 8.1. Why Are Leases and Fencing Tokens Needed?

Suppose Worker `W1` claims job `J1`, makes a slow Partner call, and stalls on a stop-the-world GC pause or network partition. The lease expires, `W2` reclaims and processes `J1`. `W1` wakes up and tries to write status AFTER `W2`.

Without version/fencing checks, `W1` can overwrite newer state with a stale result.

```text
J1: state=RUNNING, leaseVersion=7, owner=W1
W1 stalls > lease TTL
W2 claims: state=RUNNING, leaseVersion=8, owner=W2
W1 wakes up, UPDATE ... WHERE leaseVersion=7 -> 0 rows
W1 must stop; never overwrite W2's result
```

Conditional update:

```sql
UPDATE integration_jobs
SET state = 'SUCCEEDED',
    result_reference = :resultRef,
    updated_at = NOW(),
    row_version = row_version + 1
WHERE job_id = :jobId
  AND state = 'RUNNING'
  AND lease_owner = :workerId
  AND lease_version = :expectedLeaseVersion;
```

If **0 rows** are affected, the worker lost write authority or the job changed state. It must never mark the job complete with another unconditional statement.

**Local database fencing does not stop side effects already running at the Partner.** You still need Partner idempotency keys, unique business references, or reconciliation to prevent duplicate Partner execution.

### 8.2. Queues Cannot Be Unbounded

Required limits:

- Max jobs **accepted per minute** per user/tenant/operation.
- Max `QUEUED` jobs and max storage GB for payloads.
- Max concurrent `RUNNING` workers/Partner calls.
- Max attempts, retry delays, total job age, and deadlines.
- Job priorities and cross-tenant starvation protections.
- Returning `429 Too Many Requests` or `503 Service Unavailable` per contract when overloaded instead of returning 202 for unserviceable work.
- Dead-letter/failed job retention duration and who is authorized to replay them.

A system returning 202 to every request while its queue grows without bound **is not a reliable async service**. Admission control is part of the contract.

### 8.3. When No External Broker Is Needed

With moderate throughput and a solid database, a job table + polling workers with conditional claims can suffice. A PostgreSQL pattern can use `FOR UPDATE SKIP LOCKED` in a short transaction to pick ready jobs, provided DB semantics and isolation levels are respected—never hold the DB transaction open across long HTTP calls.

After claiming, commit `RUNNING`/lease state **first**, then call the Partner outside any transaction. Never hold row locks for minutes waiting on remote HTTP responses.

## 9. HTTP Clients Inside Workers Still Need Timeouts and Deadlines

Moving work to the background does not permit an HTTP client to wait forever. Workers still require:

- Per-attempt connect/TLS/read timeouts.
- Per-attempt overall deadlines, whole-job deadlines, and retry budgets.
- Per-upstream connection pools, acquire timeouts, and concurrency caps.
- Rate limits and `Retry-After` respect.
- Circuit breakers/bulkheads when partners destabilize.
- Cancellation and graceful shutdown.
- Closing response bodies and releasing connections on every branch.
- Authentication renewal within proper credential scopes.

### 9.1. Illustrative RestClient Configuration

Spring `RestClient` should use an explicit transport request factory. With Spring Framework 6.x, an example using `JdkClientHttpRequestFactory` and JDK `HttpClient`:

```java
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory requestFactory =
        new JdkClientHttpRequestFactory(jdkClient);
requestFactory.setReadTimeout(Duration.ofSeconds(5));

RestClient partnerClient = RestClient.builder()
        .baseUrl("https://partner.example.net")
        .requestFactory(requestFactory)
        .build();
```

This is a **timeout illustration only**, omitting TLS, certificate trust, pool tuning, mTLS, token providers, observability, and schedulers. Verify transport, Spring version, and read-timeout semantics in your exact dependency versions.

**Do not assume `setReadTimeout(5s)` caps the entire job at 5 seconds.** Read timeout applies to read/wait phases per request factory; a chain of attempts, retries, and body processing can take longer. Enforce explicit overall deadlines and corresponding cancellation mechanisms.

### 9.2. Classifying Remote Command Outcomes

| Partner Call Outcome | Appropriate Local State | Action |
|---|---|---|
| `201` + `partnerBatchId` and valid body | `SUCCEEDED` | Persist result and finish |
| `202` + `remoteOperationId` | `WAITING_FOR_PARTNER` | Persist remote ID, poll or await callback |
| `400` definitive validation error | `FAILED` | Persist sanitized business error |
| `401` expired token | Do not conclude job failed yet | Refresh matching identity if supported; replay only per idempotency policy |
| `403` insufficient permission | `FAILED` or manual intervention | Never swap to another user/token to bypass permissions |
| `409` idempotent duplicate with result ref | Per contract | Look up result; may count as success if same intent |
| `429` rate limit | `WAITING_RETRY` | Backoff/`Retry-After`, respect deadline/budget |
| `503` from Partner | `WAITING_RETRY` or `UNKNOWN` | Evaluate whether side effect may have committed before retrying |
| Connect timeout before send | Often conditionally retryable | Still avoid blindly assuming responses never drop post-send |
| Read timeout/reset after sending POST | `UNKNOWN` | Look up/reconcile before re-sending create command |
| JSON decode error after HTTP 2xx | `UNKNOWN`/contract error | Server may have executed side effect; requires status lookup |
| Caller cancels while Partner processing | `CANCEL_REQUESTED` | Never equate local cancellation with Partner rollback |

These mappings are **decision guidelines**, not universal HTTP laws. A partner contract might define `409` as a true business rejection or emit `503` only prior to execution; rely on contracts and telemetry rather than guessing.

### 9.3. Never Blindly Retry Side-Effectful Commands

```mermaid
sequenceDiagram
    participant W as Worker
    participant P as Partner
    participant DB as Job store
    W->>P: POST /batches + Idempotency-Key K
    P->>P: Commit batch-333
    Note over W,P: 201 response lost
    W->>DB: Mark outcome UNKNOWN
    W->>P: GET /batches/by-request-key/K
    P-->>W: batch-333 already exists
    W->>DB: Mark SUCCEEDED + batch-333
```

If the Partner offers neither idempotency keys nor status lookups, workers **cannot safely guarantee exactly-once execution** via timeouts/retries alone. You need manual reconciliation, unique business references, or integration contract changes.

### 9.4. Bounded Backoff

Illustrative policy:

```text
maxAttempts = 5
baseDelay = 1 second
maxDelay = 30 seconds
fullJitter = random(0, min(maxDelay, baseDelay * 2^attempt))
jobDeadline = acceptedAt + 10 minutes
```

Before each attempt:

- If past `jobDeadline`: start no new calls; transition state per policy.
- If permanent error: do not retry.
- If circuit breaker is open or Partner returned 429: reschedule/wait boundedly without holding a thread sleeping.
- If side-effect outcome is ambiguous: reconcile before retrying.
- If retry is permitted: reuse the **exact same** Partner idempotency key and immutable payload/intent.

Jitter reduces synchronized retry storms yet never replaces a global retry budget. If API, SDK, queue, and gateway each retry 3 times, Partner load multiplies dramatically.

## 10. Spring Boot: Job Acceptance and Status APIs

The following illustrates controller-layer contracts. `JobService`, `AuthenticatedScope`, and persistence must be implemented per the transaction and authorization rules described earlier. Copying a controller does not give you a durable queue.

```java
package com.example.integration.jobs;

import java.net.URI;
import java.time.Instant;
import java.util.List;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record FulfillmentRequest(
        List<String> orderIds,
        String shippingMethod
) {}

record AcceptedJob(
        String id,
        String status,
        Instant acceptedAt
) {}

record JobStatusView(
        String id,
        String status,
        Instant acceptedAt,
        Instant updatedAt,
        String resultReference,
        String safeErrorCode
) {}

record AuthenticatedScope(String principalId, String tenantId) {}

interface JobService {
    AcceptedJob accept(
            AuthenticatedScope scope,
            String idempotencyKey,
            FulfillmentRequest input);

    JobStatusView getVisibleJob(
            AuthenticatedScope scope, String jobId);

    // Sets CANCEL_REQUESTED or CANCELLED per state machine.
    JobStatusView requestCancellation(
            AuthenticatedScope scope, String jobId);
}

interface CallerScopeProvider {
    // Must derive from authenticated identity and verified tenant permissions.
    AuthenticatedScope currentVerifiedScope();
}

@RestController
@RequestMapping("/api/v1/fulfillment-jobs")
public class FulfillmentJobController {

    private final JobService jobs;
    private final CallerScopeProvider scopes;

    public FulfillmentJobController(
            JobService jobs, CallerScopeProvider scopes) {
        this.jobs = jobs;
        this.scopes = scopes;
    }

    @PostMapping
    public ResponseEntity<AcceptedJob> submit(
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody FulfillmentRequest input) {

        AuthenticatedScope scope = scopes.currentVerifiedScope();
        AcceptedJob job = jobs.accept(scope, key, input);

        URI location = URI.create(
                "/api/v1/fulfillment-jobs/" + job.id());

        return ResponseEntity.accepted()
                .location(location)
                .header(HttpHeaders.RETRY_AFTER, "3")
                .contentType(MediaType.APPLICATION_JSON)
                .body(job);
    }

    @GetMapping("/{jobId}")
    public ResponseEntity<JobStatusView> get(
            @PathVariable String jobId) {

        AuthenticatedScope scope = scopes.currentVerifiedScope();
        JobStatusView job = jobs.getVisibleJob(scope, jobId);

        return ResponseEntity.ok()
                .cacheControl(org.springframework.http.CacheControl.noStore())
                .body(job);
    }

    @PostMapping("/{jobId}/cancellation")
    public ResponseEntity<JobStatusView> requestCancellation(
            @PathVariable String jobId) {

        AuthenticatedScope scope = scopes.currentVerifiedScope();
        JobStatusView result =
                jobs.requestCancellation(scope, jobId);

        return ResponseEntity.accepted().body(result);
    }
}
```

**Boundaries of this illustrative code:**

- `JobService.accept` must validate requests, read tenant solely from authenticated scope, compute idempotency fingerprints, and **commit job + outbox before returning**.
- Unique-key/idempotency transactions belong in repository/service layers, not the controller.
- DTOs need Bean Validation (e.g., non-empty `orderIds`, max count, ID format, allowlisted `shippingMethod`), rate limits, and request-body size caps.
- `CallerScopeProvider` must never trust unverified `X-Tenant-ID` or `X-User-ID` headers.
- `getVisibleJob` must verify owner/principal/tenant authorization; knowing `jobId` is insufficient.
- `Idempotency-Key` must be length/charset-bounded and retention-scoped; same key with different payload must return conflict.
- Error handling maps validation → 400/422, unauthorized → 401, forbidden → 403, idempotency conflict → 409, capacity exceeded → 429/503, persistence failure → 5xx. Never return 202 when insert fails.
- Status responses should include `Cache-Control: no-store` and redaction policies; consider adding `no-store` to POST acceptance too.
- Cancellation endpoints **only request cancellation**; they do not prove remote side effects rolled back.
- For created resources, `resultReference` should point to a permission-checked API resource rather than long-lived secret URLs or raw Partner responses.

### 10.1. Separating the Service Layer from Transport

`JobService` should own:

- Determining operation type and tenant scope.
- Creating/looking up idempotency mappings.
- Persisting validated immutable commands.
- Running the job/outbox transaction.
- Returning existing jobs on same-intent replays.
- Reading status per ownership checks.
- Transitioning cancellation per state machine.

HTTP controllers only translate requests/responses. Workers running on other threads/processes fetch immutable commands **from the job store** rather than relying on `HttpServletRequest`, an expired request's `SecurityContextHolder`, or a disposed Reactor Context.

### 10.2. Status Polling via RestClient

Another Java client can submit commands and poll statuses:

```java
public record JobStateResponse(
        String id, String status, String resultReference) {}

JobStateResponse readJob(RestClient client, String jobId) {
    return client.get()
            .uri("/api/v1/fulfillment-jobs/{id}", jobId)
            .retrieve()
            .body(JobStateResponse.class);
}
```

A production polling loop must:

1. Obtain the job URL from `Location` after POST acceptance.
2. Enforce the caller's overall deadline; never block infinitely.
3. Respect server `Retry-After` headers when policy permits.
4. Apply backoff/jitter or conditional GET/`ETag` if supported.
5. Inspect both HTTP status and **business job state**.
6. Stop on `SUCCEEDED`/`FAILED`/`CANCELLED`/`EXPIRED` or caller deadline expiry.
7. On poll 429/503, never conclude the job `FAILED`.
8. Never reuse another tenant's token or cursor.

A client library can expose both `submitJob()` returning an immediate operation handle and an optional `awaitResult(deadline)` for callers willing to wait, rather than forcing every caller to hold an HTTP request.

## 11. Workers Calling the Partner: Separating HTTP Outcomes from Job Outcomes

Pseudo-production skeleton processing a claimed job. Interfaces simulate state persistence and lookup while the code illustrates error classification; it **does not** replace durable claiming, transactions, or reconciliation discussed earlier.

```java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

record ClaimedJob(
        String id,
        String tenantId,
        String partnerIdempotencyKey,
        Object validatedCommand,
        long leaseVersion) {}

record PartnerResult(String batchId) {}

interface JobStateStore {
    void succeeded(ClaimedJob job, String batchId);
    void permanentlyFailed(ClaimedJob job, String reasonCode);
    void scheduleRetry(ClaimedJob job, String reasonCode);
    void needsReconciliation(ClaimedJob job, String reasonCode);
}

public final class FulfillmentWorker {

    private final RestClient partner;
    private final JobStateStore states;

    public FulfillmentWorker(
            RestClient partner, JobStateStore states) {
        this.partner = partner;
        this.states = states;
    }

    public void process(ClaimedJob job) {
        try {
            PartnerResult result = partner.post()
                    .uri("/api/v1/batches")
                    .header("Idempotency-Key",
                            job.partnerIdempotencyKey())
                    .body(job.validatedCommand())
                    .retrieve()
                    .body(PartnerResult.class);

            if (result == null || result.batchId() == null
                    || result.batchId().isBlank()) {
                states.needsReconciliation(
                        job, "INVALID_SUCCESS_RESPONSE");
                return;
            }

            states.succeeded(job, result.batchId());

        } catch (RestClientResponseException error) {
            HttpStatusCode status = error.getStatusCode();

            if (status.value() == 429) {
                states.scheduleRetry(job, "RATE_LIMITED");
            } else if (status.is4xxClientError()) {
                // 409/401/403 may need distinct handling per partner contract.
                states.permanentlyFailed(job, "PARTNER_4XX");
            } else {
                // 5xx after a side-effectful POST may be ambiguous.
                states.needsReconciliation(
                        job, "REMOTE_OUTCOME_UNCERTAIN");
            }

        } catch (ResourceAccessException error) {
            // Transport timeout/reset may occur after POST was processed.
            states.needsReconciliation(
                    job, "TRANSPORT_OUTCOME_UNCERTAIN");
        }
    }
}
```

**Mandatory production additions before deployment:**

- `JobStateStore` must update inside transactions using state/`leaseVersion` compare-and-set. The snippet omits implementation.
- `ClaimedJob` is constructed only after the worker claims an in-deadline, authorized job; never blindly trust a queue message's self-claimed command validity.
- Mint access tokens for the exact service principal/tenant/registration at call time. Never store raw refresh tokens or stale user tokens in job payloads.
- Consider Partner HTTP 202: this sample handles only `PartnerResult`; if the Partner returns a `remoteOperationId`, transition to `WAITING_FOR_PARTNER` and poll/callback rather than marking `succeeded`.
- HTTP 429 must honor `Retry-After`, retry budgets, and deadlines; 401/403/409 need protocol-specific handling and security/credential policies.
- Distinguish different HTTP 2xx codes and validate response shapes and result identity/audience per domain; 2xx with an invalid body may be an ambiguous outcome.
- Timeouts, server errors, and 409 may or may not have side effects depending on the Partner; use reconciliation/partner idempotency to decide.
- Close/release response bodies on every branch; configure connect/read/acquire timeouts, TLS, redirects, and log redaction.
- Never swallow unexpected runtime exceptions and ACK the message; let the worker supervisor retry/park/dead-letter per policy.
- Never stack auto-retries across Spring client + worker + gateway without a unified budget.
- Never log exceptions containing raw HTTP bodies or `Authorization`; log sanitized reason codes and correlation IDs.

### 11.1. Never Hold Database Transactions Across HTTP Calls

A worker transaction like:

```text
BEGIN;
SELECT job FOR UPDATE;
POST remote Partner (may take 60 seconds);
UPDATE job;
COMMIT;
```

holds row locks, DB connections, and transaction contexts across network waits. If the partner times out or the pod dies, the DB suffers load and contention.

Instead:

```text
Transaction A: claim job + lease/fencing, COMMIT
HTTP call outside any database transaction
Transaction B: CAS update job result or UNKNOWN/RETRY, COMMIT
```

This is why external idempotency and stale-worker protection are essential instead of pretending a DB transaction can span distributed operations.

## 12. Reactive WebClient Improves Thread Utilization, Not Durability

A Java WebFlux gateway might write:

```java
Mono<PartnerResult> callPartner(
        WebClient client, Object command, String idempotencyKey) {
    return client.post()
            .uri("/api/v1/batches")
            .header("Idempotency-Key", idempotencyKey)
            .bodyValue(command)
            .retrieve()
            .bodyToMono(PartnerResult.class);
}
```

`Mono` models an asynchronous execution pipeline, yet an HTTP handler returning `Mono<PartnerResult>` still keeps the caller waiting for the result. If the Partner takes 90 seconds, the browser waits 90 seconds unless the HTTP layer responds earlier.

Never "fix" this with:

```java
// DO NOT treat this as a durable async job.
callPartner(webClient, command, key).subscribe();
return Mono.just(ResponseEntity.accepted().build());
```

Once the controller finishes, that manually spawned subscriber has no durable job ID, checkpoint, broker ownership, or crash recovery. Exceptions and cancellation go unhandled, and results cannot be queried. **Reactive does not mean background business workflow.**

In a proper background design, a worker may use `WebClient` to execute jobs, yet the job already lives in a durable store, the worker manages subscription/awaiting within its lifecycle, bounds concurrency, and persists state updates.

### 12.1. Thread Pools and Schedulers Still Require Capacity Planning

If an async worker uses blocking `RestClient`, each concurrent HTTP call occupies a thread and a pool connection; size bounded executors/connection pools and caps. Non-blocking `WebClient` saves threads during network waits, yet still requires limits on in-flight operations, memory, response buffers, queue age, and Partner rate limits.

Never throw unlimited tasks via `CompletableFuture.supplyAsync` onto the common pool or `Schedulers.boundedElastic()` ignoring queue sizes. "Not blocking the event loop" is necessary, **not sufficient for admission control**.

## 13. Cancellation: Requesting Cancel Does Not Mean Rollback Occurred

Users may click "Cancel" after submitting a job. Define behavior by current state:

| State When Cancel Arrives | Handling Capability |
|---|---|
| `QUEUED`, unclaimed by any worker | Can transition straight to `CANCELLED` if CAS succeeds |
| `WAITING_RETRY`, no new attempt sent | Can prevent the next attempt |
| `RUNNING` before sending remote command | Can ask worker to stop; handle races |
| `RUNNING` after POST sent | Closing client connection **does not** guarantee Partner stops |
| `WAITING_FOR_PARTNER` | Requires remote cancellation API and confirmation, if offered |
| `SUCCEEDED` | Cannot "cancel" committed side effects; may require a separate **compensating operation** |
| `UNKNOWN` | Commit state unclear; reconcile before deciding rollback |

A cancel endpoint can accept the request and return 202/200 per contract, yet **return `CANCELLED` only with solid proof** that the job will never produce side effects requiring remediation.

If cancelled after the Partner already created a shipment, business workflows must trigger a separate idempotent reverse/cancel shipment operation—that is **compensation**, not "cancelling an HTTP request."

### 13.1. Job Deadlines Are Not Necessarily Rollbacks Either

When a job exceeds its deadline:

- If not yet sent and preventable: mark `EXPIRED`/`FAILED` per policy.
- If the remote operation is in flight: mark `UNKNOWN`/`WAITING_RECONCILIATION` or timeout-pending rather than claiming zero side effects.
- If business has a hard SLA deadline: call remote cancel API if available, await confirmation, or compensate.
- If unconfirmed: report honest status so operators/users know reconciliation is running instead of falsely reporting "safely failed."

## 14. Result Delivery: Polling, SSE, Webhooks, and Callbacks

Returning 202 raises the question: **How do consumers learn the job finished?**

| Mechanism | Strengths | Limitations |
|---|---|---|
| **Polling status resource** | Simple, easy retries, traverses most networks | Generates load if polled too aggressively |
| **SSE (Server-Sent Events)** | One-way streaming updates to frontends | Disconnects need reconnect/replay; still back with authoritative GET status |
| **WebSockets** | Bidirectional, fast updates | More complex infra/callback lifecycles |
| **Service-to-service webhooks** | Pushes completion to external consumers | Signature verification, replay protection, retries, firewalls |
| **Internal message/event bus** | Fits services sharing infrastructure | Requires consumer idempotency, retention, ordering |
| **Email/push notifications** | Suits user-initiated tasks | Does not replace an authoritative status source |

### 14.1. Polling Properly

A polling client can use `Retry-After` as a pacing hint, add jitter, stop when the caller leaves or hits its deadline, and back off on long jobs. Meanwhile, the job itself continues per policy even after the UI disconnects.

- Never poll every 50 ms for a 10-minute job.
- Never treat one GET poll timeout as job `FAILED`.
- Use `ETag`/`If-None-Match` or long-polling if supported to avoid re-downloading unchanged payloads.
- Avoid leaving signed result URLs and tokens in browser local storage longer than necessary.
- If the UI reloads, recover the job via user/tenant history or idempotency per policy.

### 14.2. Webhooks Require Authentication and Idempotency

For Partner webhooks reporting remote job completion:

1. Verify HMAC signatures or mTLS/identity mechanisms per contract.
2. Check timestamps/nonces to prevent replay if supported.
3. Map events to the exact local job, remote operation ID, and tenant.
4. Validate event ID/version so events are never processed twice.
5. Commit state transitions before returning ACK.
6. If callbacks drop, periodic polling/reconciliation still discovers the outcome.
7. Never treat a webhook payload as authentic merely because it carries `jobId` or came from an expected IP.

**The status resource in the database remains the source of truth** for the local workflow. SSE and notifications are merely update channels that can drop events and require read-after-reconnect.

## 15. Security and Tenant Isolation for Long-Running Jobs

A synchronous HTTP request carries a short-lived `SecurityContext`. Background jobs may execute minutes later or after process restarts, so never serialize raw Servlet requests, `ThreadLocal`s, Reactor Contexts, or short-lived user access tokens into messages assuming they remain valid.

### 15.1. What Should Be Stored in a Job?

```text
job_id
tenant_id
initiating_principal_reference
operation_type
validated_command_reference
idempotency_key + request_fingerprint
state + timestamps + deadline
attempt_count + next_attempt_at
lease_owner + lease_version
partner_operation_id (if any)
result_reference / safe_error_code
credential_grant_reference (if genuinely needed)
audit correlation reference
```

Never put **raw bearer access tokens, refresh tokens, session cookies, client secrets, or full PII payloads** into queue messages, logs, metric labels, or unencrypted job tables. Enforce strict access control on references and encrypt sensitive data at rest with KMS where required.

### 15.2. User Delegation vs. Service Identity

Two distinct cases:

**A. Service integration identity:** Order Service calls the Partner with a service token. At acceptance, verify the user is authorized to create fulfillments in that tenant. Workers later mint a service-principal token with exact audience/scope, restricted to the authorized tenant and operation. Never use a broad service token to execute requests for an unauthorized user.

**B. Delegated user identity:** Partner requires a user-delegated token. Long jobs can outlive access-token TTLs or user logouts. Use a secure OAuth authorized-client/refresh policy with a token store partitioned by principal/tenant/session, defining whether to reauthorize or halt—never store raw short-lived tokens in queues.

Never "borrow" another user/session's token if the original token expired. If user permissions are revoked while a job sits queued, policy must specify whether **permissions are locked at acceptance or re-checked at execution**. Sensitive actions generally require re-checking before side effects.

### 15.3. GET Job Status Is a Protected Endpoint

An unguessable `jobId` is not authorization. `GET /jobs/{jobId}` must verify the subject/service is authorized to read that job and tenant; cancellation/retry endpoints require dedicated authorization too. When responses carry sensitive results, enforce row/tenant controls and strict cache policies.

Caller-supplied webhook/callback URLs risk SSRF and data exfiltration. Allow only registered/allowlisted targets with callback authentication, or use an application-controlled notification system. Never send Partner credentials to arbitrary redirect URLs.

### 15.4. Retention and Data Deletion Rights

Retaining job payloads/results long term can violate retention/data-minimization rules. Separate:

- Idempotency key retention.
- Job metadata/status retention.
- Result file or report retention.
- Log/audit/trace retention.
- Per-tenant/user deletion workflows and access controls.
- Investigating unknown outcomes after business data is deleted.

Never purge idempotency mappings too early while callers might still retry the same request, risking executing a duplicate operation after the old result already happened.

## 16. Sizing Queues and Capacity: Returning 202 Does Not Create Resources

Suppose the system accepts **3 jobs/second** on average, each occupying an execution slot for **20 seconds** on average. By Little's Law in steady state:

```text
expected running concurrency ≈ arrival_rate * average_execution_time
                             = 3 jobs/s * 20 s
                             = 60 concurrent jobs
```

If the Partner permits only 20 concurrent calls, ideal max throughput is roughly `20 / 20s = 1 job/second` under those assumptions. Arriving at 3 jobs/second against 1 job/second capacity means the backlog grows by **2 jobs/second** on average while load persists. Returning 202 fast does not make capacity magically appear.

**This is an approximation**, not a substitute for load tests. Account for latency distributions, retries, rate limits, fairness, DB write capacity, queue delivery, and mixed job types.

### 16.1. Admission Control by Backlog and Deadline

An acceptance policy can:

- Cap concurrent jobs per tenant.
- Cap queue depth, total job bytes, and job age.
- Reject new jobs if current backlog makes finishing before deadline unlikely.
- Return `429` for over-quota tenants or `503` when the system is overloaded per contract.
- Use `Retry-After` to tell callers when to retry acceptance.
- Apply job priorities/weights and fair scheduling across tenants.
- Tune worker concurrency against Partner limits and measured queue wait.

**Never treat an infinite queue as backpressure.** Queues must be bounded with observable overload states.

### 16.2. Breaking Down Job Latency

```text
total completion latency =
    acceptance latency
    + queued wait
    + retries/backoff delay
    + actual processing time
    + remote polling/callback wait
    + final persistence/notification delay
```

When completion SLOs slip, identify which segment grew. Observing only `partner_http_duration` hides queue backlogs and late callbacks.

## 17. Observability and Operations

| Metric / Event | Meaning |
|---|---|
| `job_accept_duration_seconds` | Time to authenticate/validate/commit job |
| `job_accept_total` by outcome | Accepted, rejected, idempotency hit, overload |
| `job_queue_depth` | `QUEUED`/`WAITING_RETRY` job count |
| `job_queue_age_seconds` | Oldest job age / percentiles |
| `job_running_count` | Current worker concurrency |
| `job_completion_duration_seconds` | Accepted → terminal state |
| `job_attempt_duration_seconds` | Single outbound attempt latency |
| `job_retry_total` | Retries by cause |
| `job_unknown_outcome_total` | Unconfirmed side-effect results |
| `job_reconciliation_duration_seconds` | Time from `UNKNOWN` to confirmation |
| `job_lease_expired_total` | Times workers lost leases |
| `job_dead_letter_total` | Jobs moved to dead-letter/manual intervention |
| `job_cancellation_requested_total` | Cancellation requests and confirmed outcomes |
| `outbox_unpublished_age_seconds` | Outbox dispatcher lag |
| `partner_http_429_total` and `5xx_total` | Partner overload/instability |
| `partner_pool_pending` | Connection pool queue wait |
| `job_terminal_state_total` | `SUCCEEDED`, `FAILED`, `CANCELLED`, `EXPIRED` |

Log `jobId`, operation type, controlled tenant reference, stage, attempt number, lease generation, correlation/trace ID, safe result reference, and error category. Never log raw payloads, tokens, client secrets, PII, or full Partner responses.

Metric labels must have **low cardinality** (service, operation type, state, coarse error category). Never put raw `jobId`, `userId`, request fingerprint, access token, or arbitrary URLs into metric tags.

### 17.1. Alerts Should Reflect Business Outcomes

Actionable alerts:

- API keeps returning 202 while `outbox_unpublished_age` climbs.
- `job_queue_age` approaches the deadline.
- p99 completion latency breaches SLO even while acceptance p99 stays low.
- `UNKNOWN` rate climbs and reconciliation lag widens.
- Lease expirations spike: workers crashing, freezing, or Partner calls running too long.
- Partner 429/503s and retries climb together.
- Dead-letter items sit unaddressed past SLA.
- Job reaches `SUCCEEDED` without a valid result reference.
- One tenant hogs worker slots, starving other tenants.

Never judge system health solely by HTTP 202 rates or broker ACKs.

## 18. Fault Testing: Not Just "Worker Runs on the Happy Path"

### 18.1. Test Accepted-But-Process-Crashed

1. Send POST with idempotency key `K`.
2. Server commits job/outbox and returns 202 with `J1`.
3. Kill the API process immediately after response, before queue publish.
4. Restart API/dispatcher.
5. Verify the outbox event survived and the worker processes `J1`.
6. Poll `J1` to `SUCCEEDED`/`FAILED` per real outcome.
7. Retry POST with `K` and assert it returns `J1` without creating `J2`.

If the job vanishes after step 3, acceptance is not durable.

### 18.2. Test Timeout After Partner Side Effect

1. Mock Partner accepts POST `K` and commits batch `B1`.
2. Fault injector drops connection before returning `201`.
3. Worker marks `UNKNOWN` or triggers lookup by `K`.
4. Mock status lookup returns `B1`.
5. Job transitions to `SUCCEEDED` with `B1`.
6. Verify **only one batch was created**, despite the lost network response.

If the Partner lacks lookup/idempotency, tests must verify the job moves to `NEEDS_INTERVENTION`/`UNKNOWN` rather than looping POSTs forever. Never claim fake retry logic proves exactly-once side effects if the Partner contract lacks support.

### 18.3. Test Duplicate Queue Delivery

- Publish the same `jobId` twice.
- Two workers race to claim it.
- Only one lease/version is valid at any moment.
- The losing worker never calls the Partner.
- If the lease holder crashes after the side effect, the next worker uses idempotency/reconciliation.
- A CAS update from the old `leaseVersion` must affect 0 rows.
- Final state is never overwritten and produces no duplicate result.

### 18.4. Test Lost 202 Response

- API commits `J1`.
- Drop the HTTP response before the caller receives `Location`.
- Caller retries same `K` and **same fingerprint**.
- API returns `J1`.
- Caller retries same `K` with a different payload and receives conflict.
- Two concurrent POSTs with the same `K` create exactly one job record via unique constraint.

### 18.5. Test Cancelling an In-Progress Job

- When `QUEUED`: cancel succeeds and workers never send the Partner POST.
- After Partner POST was sent: cancel returns `CANCEL_REQUESTED` without claiming rollback.
- Partner returns success after cancel: job moves to `SUCCEEDED` or triggers compensation per policy.
- Cancel during worker retry/backoff: no new attempt starts once state transitions.
- Caller disconnects mid-POST commit: idempotency still lets the caller look up the job.

### 18.6. Integration Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Partner p99 exceeds UX budget | API returns 202 after durable acceptance instead of blocking caller |
| Job store write fails | Never falsely returns 202 |
| Broker outage after commit | Outbox retains event and publishes upon recovery |
| Publisher crashes after publish, before mark | Duplicate message handled idempotently by worker |
| Worker crashes before remote call | Lease expires, new worker claims and proceeds |
| Worker crashes after remote side effect | Reconciles via provider key, no duplicate |
| Two workers claim same job | CAS/lease/fencing prevents unauthorized concurrent execution |
| Partner returns 429 | Schedules bounded retry honoring `Retry-After` |
| Partner returns 503 after POST | Evaluates ambiguous outcome before retrying |
| Partner returns 400 invalid payload | Permanent failure, no retry spam |
| Partner returns 401 expired token | Proper refresh flow; never borrows another user's token |
| Partner returns 202 remote operation | Saves `remoteOperationId`, polls/awaits callback to terminal state |
| 200 response with invalid JSON | Never assumes succeeded; reconciles |
| `GET` job returns HTTP 200 with `status: RUNNING` | UI does not treat as finished |
| Caller retries POST with same key/payload | Returns same job, no duplicate |
| Caller retries with same key, different payload | `409 Conflict` or specified error |
| Payload specifies another tenant | Rejected by authorization, no job created |
| `GET` job of another tenant | 403/404 per policy, never exposes result |
| Browser tab closes | Job persists and completes per policy |
| Caller cancels after side effect | Never pretends rollback happened |
| Job exceeds deadline before starting | `EXPIRED`, Partner not called |
| Queue full | 429/503 admission rejection, never unbounded 202 |
| Job result past retention | API returns 404/410 per contract, never stale data |
| Replayed or forged webhook | Rejected/deduped, never overwrites terminal result |
| Retry budget exhausted | Parked/dead-lettered/reconciled, never infinite loop |
| HTTP response body open after error | Connection released, pool does not exhaust |
| Partner circuit open | Backoff/reschedule without blocking all workers |

### 18.7. Load Tests Must Measure Both Acceptance and Completion

A meaningful load test measures:

- p50/p95/p99 of acceptance responses.
- End-to-end completion percentiles, including failed/expired/unknown jobs.
- Queue depth, oldest job age, and actual throughput.
- Partner calls per job and retry amplification.
- RAM, CPU, DB locks/connections, broker lag, and HTTP client pool pending counts.
- Proper rejections when backlog and capacity exceed limits.
- Fairness across tenants and differing job priorities.

**A 100 ms acceptance p99 chart does not mean jobs meet their completion SLA.** If jobs pile up in `QUEUED`, the UI is only "faster" at saying it's still processing.

## 19. Practice Exercise: Fulfillment Batch Exceeding a 3-Second Budget

**Context:** Order Service lets staff create shipments for 20–500 orders. The Partner API has p50 1 second, p95 8 seconds, p99 40 seconds, and occasional HTTP read timeouts after the Partner persisted the batch. The UI has a 3-second UX wait budget. The system runs three pods, must survive pod restarts, and must handle Partner 429/503 responses.

Tasks:

1. Build a latency budget (ingress, validation, DB commit, response) and show why synchronous Partner waiting fails the 3-second budget at p95/p99.
2. Implement `POST /fulfillment-jobs` accepting an idempotency key, verifying JWT/user/tenant, validating order IDs, and bounding request size.
3. Persist `QUEUED` job + outbox event **in the same transaction**; return `202 + Location` only after commit.
4. Implement `GET /fulfillment-jobs/{id}` for polling with owner/tenant checks, separating HTTP 200 from business status `SUCCEEDED`/`FAILED`.
5. Design a job state machine with `QUEUED`, `RUNNING`, `WAITING_RETRY`, `WAITING_FOR_PARTNER`, `UNKNOWN`, `SUCCEEDED`, `FAILED`, and `CANCEL_REQUESTED`/`CANCELLED`.
6. Add an idempotency unique constraint: same key/same payload returns the same job; different payload returns conflict.
7. Have workers claim via leases/versions, call the Partner with proper token scopes, and never hold DB transactions across remote HTTP.
8. Use a stable Partner idempotency key and key-based status lookup; handle post-commit timeouts via `UNKNOWN` → reconciliation.
9. Configure connect/read/attempt timeouts, job deadlines, `maxAttempts`, and exponential backoff with jitter respecting Partner rate limits.
10. Bound queue depth, worker concurrency, and tenant quotas; reject overloads at acceptance instead of queuing indefinitely.
11. Expose `POST /jobs/{id}/cancellation` with "request cancellation" semantics, never claiming remote transaction rollback.
12. Have the UI poll with backoff or SSE, preserving status views across page reloads.
13. Protect payloads and credentials in job stores, logs, and metrics; never store refresh tokens in queues.
14. Write integration tests for lost 202 responses, DB/broker crashes, duplicate messages, post-side-effect timeouts, lease expirations, 429/503, cancellation, and cross-tenant access.
15. Monitor completion SLOs and queue age, not merely acceptance latency.

**Success criteria:** UI stays responsive within budget via durable acceptance; no jobs vanish on pod restarts; retries produce no duplicate side effects when backed by Partner idempotency; unclear outcomes reconcile; queues stay bounded and statuses trustworthy; tenant/job authorization and credential security hold throughout.

## 20. Common Mistakes

- **"Slow requests just need a few-minute read timeout."** Breaches UX/proxy budgets and ties up resources.
- **"Spring WebClient is reactive so users don't wait."** Reactive does not change when the HTTP response returns.
- **"`@Async` and `CompletableFuture` suffice to return 202."** In-RAM work disappears on pod crashes.
- **"202 means the Partner succeeded."** 202 indicates only accepted for processing; terminal state lives on the job.
- **"`GET` job returning HTTP 200 means job `SUCCEEDED`."** Status-lookup HTTP success differs from business state.
- **"We have a queue, so we don't need concurrency limits."** Unbounded queues merely shift overload to storage and backlog age.
- **"Publishing to the broker after DB `INSERT` is atomic."** No automatic distributed transaction exists; use an outbox or equivalent.
- **"Outbox guarantees exactly-once publishing."** Dispatchers can re-emit; consumers must be idempotent.
- **"Idempotency on job-acceptance POST stops all duplicates."** Worker redeliveries and remote side effects need separate idempotency/reconciliation.
- **"`SELECT` checking the key before `INSERT` avoids two jobs."** Concurrent requests race; use unique constraints and transactions.
- **"Timeout means the Partner never processed it."** The server may have committed before the response dropped.
- **"HTTP 503 can always retry POST immediately."** Side effects may have occurred depending on Partner contract.
- **"Generate a fresh `Idempotency-Key` per retry."** Breaks deduplication for the same intent.
- **"Worker holds DB row lock across remote call."** Exhausts DB connections/locks whenever the Partner slows down.
- **"Leases only need `expiresAt`."** Stale workers can overwrite newer writes; use CAS/fencing/versions.
- **"Cancelling the HTTP exchange rolls back the business operation."** Never guarantees remote side effects aborted.
- **"Job deadline expiry proves nothing was created."** Deadline expiry can coincide with an ambiguous remote outcome.
- **"Storing raw user access tokens on the job lasts a few hours."** Tokens expire, get revoked, and are sensitive; use proper credential lifecycles.
- **"Job IDs are secret, so anyone with the ID may view it."** Always enforce tenant/principal authorization.
- **"Webhooks are configured, so status lookups aren't needed."** Webhooks can drop or replay; reconciliation remains necessary.
- **"Low HTTP 202 p99 proves business processing is fast."** Completion latency and backlog age show true time-to-result.
- **"On client timeout after POST, immediately retry from UI."** Can spawn multiple jobs/side effects; use idempotency and status lookups.
- **"Closing the browser tab cancels the job."** Durable jobs must live independently of frontend connections.

## 21. Summary and Self-Check Questions

**Key Takeaway:** Moving from synchronous HTTP calls to background processing is a decision driven by **business wait budgets, tail latency, latency variance, side-effect nature, and recoverability**. Real background processing requires durable acceptance, job identities, idempotency, status resources, state machines, worker claims/leases, bounded retries, deadlines, completion observability, and explicit handling of unknown outcomes. It cannot be faked by raising timeouts or calling `subscribe()`/`@Async` and returning 202.

A fast 202 API is valuable only if the system reliably executes or reconciles work afterward, accurately tells users where each job stands, and avoids duplicating side effects. Once a caller stops waiting, **business operations may still be running**—which is why idempotency, cancellation semantics, and reconciliation must be designed upfront.

**Self-Check:**

1. Why do a 2-second HTTP read timeout and 3-second UX wait budget not prove the Partner stopped after 3 seconds?
2. When is keeping calls synchronous justified even with non-blocking `WebClient` available?
3. Why do p95/p99 matter more than averages when choosing sync vs. async?
4. How does `202 Accepted` differ from `201 Created` in a job-resource contract?
5. Why can `GET /jobs/J1` return HTTP 200 with body `status: FAILED`?
6. If an API returns 202 and the pod crashes before the job persists, what failed in the design?
7. How does a transactional outbox bridge the DB ↔ broker gap, and why must workers still be idempotent?
8. Why is idempotency needed at both ingress POST and Partner side effects?
9. A Partner POST times out after sending its body; when can you retry and when must you reconcile?
10. Why don't DB leases/row versions alone stop duplicate remote side effects?
11. If a user clicks cancel after the Partner committed a shipment, may the server immediately report `CANCELLED`?
12. How do `WebClient` `Mono` and `@Async` differ from durable background jobs?
13. A system receives 3 jobs/s averaging 20 seconds each: roughly how many execution slots are needed in steady state? With only 20 slots, what happens to the backlog?
14. Why shouldn't raw OAuth tokens, session cookies, and full PII live inside queue messages?
15. What must be measured beyond HTTP acceptance p99 to know whether work meets completion SLAs?
