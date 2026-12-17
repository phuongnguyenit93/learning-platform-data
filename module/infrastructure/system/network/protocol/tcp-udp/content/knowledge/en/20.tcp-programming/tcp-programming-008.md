# Request IDs, Business Responses, and Limits of Retries

TCP provides a reliable, ordered byte stream between two TCP stacks, yet a TCP ACK does not prove the server application has read a request or completed a transaction. If a client sends an order-creation command and the connection times out, the client cannot tell from the timeout alone that the server never processed the command. The request may have reached the server and committed while the response was lost on the return path.

To handle this scenario, the application protocol must define a stable **Request ID** or **Idempotency Key** for a logical operation, explicit business response statuses, and a bounded retry policy. The server uses the ID to recognize retried requests and return the stored result instead of executing the operation again. Retries must follow deadlines, backoff, jitter, and retry budgets to avoid creating traffic spikes when a system is degraded.

## 1. TCP ACK Is Not a Business Response

When a client calls `send()` or `write()` on a TCP socket, success usually means only that some bytes were accepted into the local OS send buffer. It does not prove those bytes reached the server.

Subsequently, the TCP receiver may send an ACK confirming bytes received by its TCP stack according to sequence numbers. This ACK confirms transport-layer progress; it does **not** prove that:

- The server process called `recv()` and read the data.
- The application parsed and validated the request.
- Business logic executed successfully.
- The database committed the change.
- External side effects such as sending emails, processing payments, or calling downstream services completed.

A business response is an application-defined message sent after the server reaches a specific processing milestone. The protocol must specify what each response confirms: received, queued/accepted, in progress, or completed.

| Signal | What it proves | What it does not prove |
|---|---|---|
| `send()` returns positive bytes | Local OS accepted those bytes for sending | Server received or processed the request |
| TCP ACK | Receiving TCP stack received the ACKed bytes | Application read or committed business logic |
| Application sends `RECEIVED` | Server received/parsed the request per protocol definition | Task has completed |
| Application sends `ACCEPTED` | Server accepted or queued the request for processing | Asynchronous task has completed |
| Application sends `COMPLETED` | Server confirms the operation completed per API contract | External systems are synchronized, unless included in the contract |

```mermaid
sequenceDiagram
    participant C as Client
    participant CT as TCP stack
    participant ST as Server TCP stack
    participant A as Server application
    participant DB as Database
    C->>CT: send(request bytes)
    CT->>ST: TCP segments
    ST-->>CT: TCP ACK
    Note over C,ST: Bytes received by TCP stack
    ST->>A: Data via socket
    A->>DB: Execute transaction
    DB-->>A: Commit succeeds
    A-->>ST: Business response COMPLETED
    ST-->>CT: Response TCP segments
    CT-->>C: Application reads response
```

If the connection drops after the database commits but before the client reads the business response, the client enters an **unknown outcome** state. This is why retries require operation identifiers and deduplication mechanisms.

## 2. Distinguishing Request ID, Idempotency Key, Attempt ID, and Trace ID

Different IDs serve distinct purposes. A system may share one value for multiple purposes, but the lifecycle of each must be clearly defined.

| Identifier | Lifecycle | Purpose |
|---|---|---|
| Request ID / Operation ID | One logical operation, preserved across retries | Identify the same business request |
| Idempotency Key | One operation safe to resend | Instruct the server to deduplicate and return consistent results |
| Attempt ID | One specific transmission attempt | Distinguish the initial attempt and each retry in logs |
| Trace ID | One distributed observation/trace flow | Correlate logs, spans, and work across services |

Crucial rule: when a client retries the same operation due to an unknown outcome, the **Operation ID/Idempotency Key must remain unchanged**. Attempt ID may change on each send to measure retry counts. Generating a new Request ID for each retry causes the server to treat them as independent operations and execute them multiple times.

Example:

```text
operation_id = "op-7f3a..."     # stays constant across all retries

attempt 1: attempt_id = "try-01"
attempt 2: attempt_id = "try-02"
attempt 3: attempt_id = "try-03"
```

IDs should be sufficiently unique within system scope, unpredictable if crossing trust boundaries, and scoped to user/tenant and operation type. Never use an ID as an authentication secret; knowing a Request ID must never grant permission to read or execute a transaction.

## 3. Request ID Must Be Bound to Operation Content

The server must verify whether two requests carrying the same ID actually represent the same operation. If the same Idempotency Key arrives with a different payload, the server must not silently return the old result for the new payload.

An idempotency record may store:

| Field | Meaning |
|---|---|
| Scope | Tenant, user/service principal, and operation type |
| Idempotency Key | Stable ID supplied by client or issued by gateway |
| Request Fingerprint | Hash/canonical representation of relevant business fields |
| State | `IN_PROGRESS`, `COMPLETED`, or defined error state |
| Result Reference | ID of created resource or outcome |
| Response | Status code and response body to replay |
| Created/Updated At | Start timestamp and last update timestamp |
| Expiry | Key retention expiration timestamp per policy |

When a key arrives again:

- If the key does not exist, the server creates a record and starts processing.
- If the key exists with a different fingerprint, the server returns a conflict error because the client reused the key for different content.
- If the state is `IN_PROGRESS`, the server waits, returns an in-progress status, or directs the client to query later per contract.
- If the state is `COMPLETED`, the server returns the stored result without executing the operation again.
- If an error state is recorded, the server applies defined policy: permanent errors are stored and replayed; transient errors may permit retries under safe rules.

Do not simply store a "seen ID" flag and drop duplicate requests without storing the result. The client needs to know how the prior operation finished; replaying the stored response enables recovery after a lost response.

## 4. Handling Concurrent Requests with the Same Key

Two retries can arrive almost simultaneously—for instance, the client timed out while the first request was still processing and the second retry arrived at the server. If two workers both check "key does not exist" and then execute concurrently, the operation can run twice.

The server must protect ownership of execution using unique constraints, transactions, compare-and-set, or appropriate locking. For example, a database unique key on `(tenant_id, operation_type, idempotency_key)` ensures only one worker inserts the initial record.

```mermaid
flowchart TD
    A[Receive request with Idempotency Key] --> B[Check scope and fingerprint]
    B --> C{Key exists?}
    C -->|No| D[Atomically create IN_PROGRESS record]
    D --> E[Execute business logic]
    E --> F{Commit succeeded?}
    F -->|Yes| G[Store result and COMPLETED]
    F -->|No| H[Store error or allow recovery per policy]
    C -->|Yes| I{Fingerprint matches?}
    I -->|No| J[Return error: key reused with different payload]
    I -->|Yes| K{Current state?}
    K -->|IN_PROGRESS| L[Return in-progress status or wait]
    K -->|COMPLETED| M[Replay stored response]
    K -->|Stored error| N[Return error or defined handling]
```

Unique constraints resolve the race on record creation; transactions and processing workflows protect the business side effects. Having only a unique key without proper transaction boundaries can still leave orphaned state if a process crashes mid-step.

## 5. Idempotency Recording and Business Updates Must Be Consistent

For work inside a single database, the safest pattern is recording the idempotency outcome and business changes in the same transaction:

1. Begin transaction.
2. Insert/lock the idempotency record for the key.
3. Verify fingerprint and state.
4. Apply business state changes.
5. Save the result or response to replay.
6. Mark `COMPLETED`.
7. Commit transaction.

If the transaction rolls back, both business changes and the idempotency record roll back together. If commit succeeds but the response is lost, the next retry reads the `COMPLETED` record and returns the previous result.

### When Operations Call External Services

A database transaction cannot automatically wrap an external payment service, email provider, or third-party system. For instance, the server might successfully charge a payment and crash before saving `COMPLETED`. On retry, the server does not know whether the external call already took effect.

Common patterns:

- Pass the same idempotency key downstream to the external service if it supports it.
- Use a transactional outbox to record the intent to emit an event in the same transaction as business data; a worker dispatches it and handles duplicate delivery via event ID.
- Use explicit workflow states and reconcile with the external service before retrying operations with side effects.
- Design operations whose outcomes can be queried via a transaction/reference ID.

Never claim "exactly once" just because a Request ID was added. Networks can deliver multiple times or fail to deliver; the realistic goal is **a single business effect or idempotent equivalent** within the system's control boundaries, backed by recovery and reconciliation for external systems.

## 6. Business Responses Must Have Clear States

A request-response protocol should define response structures independent of TCP ACKs. A minimal response may include:

```json
{
  "operation_id": "op-7f3a",
  "status": "COMPLETED",
  "result_id": "order-5821",
  "error": null
}
```

Common states:

| Status | Meaning | Client action |
|---|---|---|
| `RECEIVED` | Server received the request | Wait for next status if processing is not done |
| `ACCEPTED` | Server accepted or queued work | Poll/query or await callback per protocol |
| `IN_PROGRESS` | Operation is running | Do not create a new operation ID; wait or query |
| `COMPLETED` | Task finished per contract | Save result, stop retrying |
| `REJECTED` | Request rejected due to validation/policy | Fix request or report error; do not retry verbatim |
| `FAILED_RETRYABLE` | Transient failure eligible for retry per policy | Retry with same key within limits |
| `FAILED_FINAL` | Unrecoverable failure with identical retry | Stop retrying |

These status names are examples; the system needs a consistent state machine. An HTTP `202 Accepted` typically indicates processing was accepted, not that the asynchronous task finished. Clients must use the operation ID to query status or receive callbacks per protocol.

Error responses should also carry machine-readable codes, appropriate messages, operation IDs, and retry metadata if applicable. Never rely on free-form error text to decide whether to retry.

## 7. Timeouts Create Indeterminate Outcomes

Clients can time out at multiple points:

| Timeout moment | What may have occurred |
|---|---|
| Before request leaves machine | Server likely did not receive request |
| While sending request | Part or all of request may have reached server |
| After server receives request | Server may not have started, may be running, or may have finished |
| After server commits | Response may have been lost or arrived past deadline |
| While client reads response | Server may have finished, but client did not read the full response |

Therefore, a timeout never means "the server did not do it." For operations with side effects, the client should preserve the operation ID and:

1. Query the operation status if the API supports it.
2. If retries are allowed, resend with the same key and same logical payload.
3. If the server reports `IN_PROGRESS`, wait or poll per `Retry-After`.
4. If the server returns `COMPLETED`, use the stored result.
5. If status cannot be determined, route the operation to reconciliation rather than generating a new key and blindly executing again.

## 8. Retry Only Recoverable Errors

Not every error should be retried. Classify errors before resending:

| Outcome type | Examples | Policy |
|---|---|---|
| Transient network error | Connection reset, timeout, temporary route loss | Retry with same key if idempotent or server deduplicates |
| Temporary overload | Server returns `503`, `429`, or retryable status | Honor `Retry-After`, backoff, and retry budget |
| In progress | `IN_PROGRESS` or `202 Accepted` | Wait/poll; do not create new operation ID |
| Validation error | Missing fields, bad format | Do not retry verbatim; fix input |
| AuthN/AuthZ error | Expired credentials, insufficient permissions | Do not retry continuously; fix auth or stop |
| Business conflict | Resource already in disallowed state | Read state and make business decision; do not retry blindly |
| Permanent error | Unsupported operation or policy rejection | Stop retrying |

If the client does not know whether a request reached the server, safe retrying depends on idempotency. For non-idempotent operations without server-side key support, query/reconcile before resending.

## 9. Exponential Backoff, Jitter, and Retry Limits

Retrying immediately on timeout can trigger a **retry storm**. When a server is overloaded, many clients retrying together amplify load and prolong the outage.

Exponential backoff progressively increases wait intervals between attempts. Jitter adds randomness so clients do not wake up and retry in lockstep.

Full-jitter example:

```text
cap = min(max_delay, base_delay * (2 ^ attempt))
wait = random(0, cap)
```

Example with 200 ms base delay and 5-second max delay:

| Retry attempt | Cap before jitter | Random wait range |
|---:|---:|---:|
| 1 | 400 ms | 0–400 ms |
| 2 | 800 ms | 0–800 ms |
| 3 | 1600 ms | 0–1600 ms |
| 4 | 3200 ms | 0–3200 ms |
| 5 onward | 5000 ms | 0–5000 ms |

This is an illustrative example, not a universal configuration. Production policies should combine:

- **Max attempts:** maximum retry count, clearly specifying whether the initial call counts toward the total.
- **Absolute deadline:** maximum total time during which the operation remains valuable.
- **Per-attempt timeout:** time limit for each send/response wait.
- **Backoff cap:** upper bound on wait delay.
- **Retry budget:** cap on retry ratio or count across total requests to protect the service.
- **Jitter:** spreads retry timing across clients.
- **Retry-After:** honors server-requested wait intervals if the protocol provides this field.

Never retry infinitely. When the deadline or retry budget is exhausted, return an explicit error or move the operation to a queue/reconciliation workflow.

## 10. Avoid Retrying at Multiple Layers Simultaneously

A request may traverse a mobile client, SDK, API gateway, service A, and service B. If each layer independently retries three times, one operation can multiply into far more downstream calls than intended. Independent retries across layers compound multiplicatively.

Designate which layer owns retries for each operation. Other layers should propagate errors upward or retry only genuinely safe operations. Propagate deadlines end-to-end so downstream stops processing once the caller's budget expires. For overloaded services, circuit breakers or load shedding prevent clients from sending requests unlikely to succeed.

## 11. Example: Creating an Order Over TCP When the Response Is Lost

Client sends request:

```json
{
  "operation_id": "create-order-2026-0042",
  "attempt_id": "attempt-1",
  "operation": "CREATE_ORDER",
  "items": [
    {"sku": "BOOK-01", "quantity": 1}
  ]
}
```

The server receives the request, validates it, creates order `order-5821`, records the result, and marks the operation `COMPLETED`. However, the TCP connection resets before the client reads the response.

The client does not know whether the order was created. It resends with the same operation ID and same logical content, but a new attempt ID:

```json
{
  "operation_id": "create-order-2026-0042",
  "attempt_id": "attempt-2",
  "operation": "CREATE_ORDER",
  "items": [
    {"sku": "BOOK-01", "quantity": 1}
  ]
}
```

The server finds the operation already `COMPLETED`, verifies the fingerprint matches, and returns the stored result `order-5821`. The server does not create a second order. If the client had used a new operation ID, the server would interpret it as a new order request and create a duplicate order.

## 12. Idempotency Key Retention Period

The server must retain keys long enough to cover the window during which clients can retry as well as processing/reconciliation delays. Purging keys too early allows a late retry to be treated as a new operation.

When choosing TTL:

- Account for maximum retry windows, queue delays, and client reconnect delays.
- For financial operations or critical resource creation, retain business audit trails longer than typical cache TTLs.
- If pruning large response bodies, keep a tombstone holding the key, fingerprint, status, and result reference.
- Define behavior on key expiration; clients should not continue retrying stale operations beyond the guaranteed window.
- Scope keys by tenant/principal and operation to avoid collisions across different users or endpoints.

Keys are not authentication credentials. The server must still verify the caller's permissions before returning stored results so others cannot guess or obtain an operation ID to read another principal's data.

## 13. Observability: Tracking an Operation Across Sends

Logs and metrics should separate operations from attempts:

| Log/metric field | Purpose |
|---|---|
| `operation_id` | Link all retries of the same logical operation |
| `attempt_id` / `attempt_number` | Identify the specific transmission attempt |
| `trace_id` | Track across services and spans |
| `idempotency_state` | `NEW`, `IN_PROGRESS`, `COMPLETED`, or error state |
| `response_status` | Business outcome |
| `elapsed_ms` | Processing or wait duration |
| `retry_reason` | Timeout, reset, 429, 503, or other cause |
| `dedupe_hit` | Indicates the request returned a stored result |

Useful metrics include timeout rate, average retry count, consumed retry budget, operations stuck in `IN_PROGRESS`, dedupe hit rate, completion latency, and operations requiring reconciliation. Never log tokens, passwords, or sensitive payloads solely to debug retries.

## 14. Testing Failure Cases

A request-response implementation with retries should be tested against at least these scenarios:

1. Request lost before reaching server.
2. Server receives request, but client times out before server finishes.
3. Server commits successfully, but response is lost.
4. Client retries while the first request is still `IN_PROGRESS`.
5. Two retries with the same key arrive concurrently.
6. Same key with differing payload/fingerprint.
7. Server crashes before commit, mid-transaction, or after commit before sending response.
8. External service performs action, but server crashes before saving result.
9. Retry budget or absolute deadline expires.
10. Client retries after key TTL expires.

Tests must verify business side-effect counts, not just response counts. For example, when a client retries three times with the same operation ID, the database contains only one order and every valid response references the same result ID.

## 15. Misconceptions to Avoid

**"TCP ACK means the server processed the request."** False. TCP ACK only confirms bytes at the TCP layer; the application needs a business response to confirm business state.

**"Timeout proves the request was lost."** False. The request may have been processed while the response was lost or delayed.

**"Every retry needs a new Request ID."** False. The same logical operation must keep its Operation ID/Idempotency Key; only the Attempt ID changes.

**"Having an Idempotency Key guarantees exactly-once."** False. Keys must be checked and persisted consistently with business effects; external systems and crash windows still require recovery/reconciliation.

**"More retries mean higher success probability."** False. Unbounded retries can trigger retry storms and worsen overload.

**"HTTP 202 means the task is finished."** False. 202 normally means accepted for processing; the client must query status or receive completion notifications.

**"Request ID is an authentication token."** False. IDs are for correlation/deduplication, not a replacement for authentication or authorization.

## 16. Design and Timeout-Handling Workflow

When building an API over TCP:

1. Define a stable operation ID and idempotency key scope.
2. Define a fingerprint to detect key reuse with different payloads.
3. Design a state machine for `IN_PROGRESS`, `COMPLETED`, and retryable/final errors.
4. Persist idempotency records and business updates in the same transaction whenever possible.
5. Use outbox, downstream idempotency, or reconciliation for out-of-transaction work.
6. Define business responses for received, accepted, in-progress, and completed states.
7. Retry only transient errors, preserve the operation ID, and bound retries via attempts, deadlines, backoff, jitter, and retry budget.
8. Log/instrument by operation ID and attempt ID; test lost responses, concurrent retries, and crashes.

TCP delivers bytes reliably and in order, but it cannot replace the business contract between client and server. Stable request IDs, explicit response statuses, consistently persisted idempotency, and bounded retries allow clients to recover from indeterminate outcomes without inadvertently repeating side effects. Sound design treats timeouts as "outcome unknown," then uses IDs and server state to determine the next step.
