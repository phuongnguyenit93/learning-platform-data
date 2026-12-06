# Identifying Retry-Induced Duplicate Requests and Controlling Them with Proper Identifiers

## 1. Why can a single request be executed multiple times?

In module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, you learn to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practice traffic shifting, health checks, release observability, data compatibility, and rollback on Kubernetes or cloud. During deployment and operations, requests traverse multiple clients, connection pools, proxies, load balancers, service meshes, and backends. When any component fails to receive a timely response, it may resend the request even though the backend already completed the original operation.

For example, a user clicks "Pay" once. The API receives the request, calls the payment provider, and the provider charges the card. However, the response is lost due to a connection reset. The client sees only a timeout and retries. If the backend fails to recognize this as the same operation, the transaction can be charged twice.

Retries are essential for recovering from transient errors, yet retries do not guarantee an operation executes only once. A request can be delivered multiple times because:

- Client times out before receiving a response.
- TCP connection resets after the server already received the request.
- Load balancer or service mesh retries upstream.
- SDK automatically retries on network errors or configured HTTP statuses.
- User clicks a button repeatedly or refreshes the page.
- Worker processes a message and crashes before ACK/commit.
- Job scheduler re-runs a task after failing to receive a completion status.

To control this, distinguish the identifier of a single transmission attempt from the identifier of a business operation. Request ID, trace ID, session ID, and connection ID are valuable for observability, but they do not prevent duplicates on their own. Operations with side effects typically require a stable **idempotency key** representing a single business intent alongside durable processing state storage.

After this lesson, you can identify retries across network/application layers, analyze timeout ambiguity, choose appropriate identifiers, design idempotency for APIs and workers, coordinate retries across layers, and test to prove no duplicate side effects occur.

## 2. How does a retry differ from a new request?

One business operation can have multiple transmissions. For instance, a user creates one order and the client sends the request three times due to two timeouts. Those three transmissions share one intent: create exactly one order.

Conversely, a user may intentionally place two identical orders. The payloads may match, yet those represent two distinct intents and must create two orders if business rules allow.

Therefore, you cannot detect duplicates merely by comparing request bodies or URLs. You need an identifier generated where the boundary of the business operation is known, and preserved unchanged across all retries.

| Scenario | Same operation or new operation? | Identifier to use |
|---|---|---|
| Client resends due to timeout | Same operation | Preserve the same idempotency key |
| Proxy retries the same request upstream | Same operation | Forward the same idempotency key |
| User double-clicks due to UI lag | Usually same intent if same confirmation | UI keeps one operation key for that submission |
| User intentionally places a second order | New operation | Generate a new key |
| Worker receives message again due to missing ACK | Same event/job | Use stable event ID or job ID |
| User logs back in after session expiration | Not automatically the same operation | Rely on durable operation keys, not session IDs |

An idempotency key must represent a logical operation, not a single socket connection or HTTP attempt.

## 3. Common identifiers and their purposes

Names vary across frameworks and systems, so clearly separate their roles.

| Identifier | Scope | What is it for? | Does it prevent duplicates? |
|---|---|---|---|
| Request ID | One request/attempt or tracked request | Locate logs and response of a request | No, unless explicitly designed as a stable idempotency key |
| Correlation ID / Operation ID | A workflow or operation across services | Group steps belonging to one business action | Not automatically; useful for tracing |
| Trace ID | One distributed trace | Link spans across multiple services | No |
| Span ID | One operation/span in a trace | Distinguish individual steps or attempts | No |
| Session ID | A user/application session | Maintain login or workflow state | No |
| Connection ID | A network connection/socket | Track connection lifecycle | No; connections can change across retries |
| Idempotency key | One operation with side effects | Identify retries of the same intent | Yes, when the server stores and enforces idempotency rules properly |
| Event ID / Job ID | One message or background task | Prevent duplicate message/job processing | Yes, if the consumer stores processing state durably |

A retried request can receive a fresh request ID and span ID per attempt while preserving the original operation ID and idempotency key. This lets you observe each individual transmission while recognizing they belong to one operation.

### 3.1. Do not use session ID as an idempotency key

One session can execute hundreds of operations. Using a session ID as the key could collapse all operations in the session into one request. Conversely, a session can change when a user re-authenticates or refreshes a token, causing a retry of the same operation to arrive with a new session ID.

Session IDs identify user sessions. Idempotency keys must be generated per specific operation, such as creating one payment intent or submitting one order.

### 3.2. Do not use connection ID as an idempotency key

TCP connections can close and reopen during retries. HTTP/2 or HTTP/3 can multiplex many requests onto one connection. One operation can traverse multiple connections or proxies. Hence, connection IDs do not stably represent business intent.

### 3.3. Request ID and trace ID remain essential

When investigating duplicates, you need to know which services each attempt touched, which attempt timed out, which returned a response, and whether the backend received the same idempotency key. Request IDs and trace IDs supply that evidence. They complement idempotency keys rather than replacing them.

## 4. Timeouts create ambiguous outcomes

A timeout does not mean the server failed to execute the operation. At least three situations exist:

1. The request never reached the server; the client timed out sending or connecting.
2. The server received it but had not finished; the client timed out mid-processing.
3. The server completed the side effect, but the response was lost or arrived too late.

Clients usually cannot distinguish these three cases from a timeout error alone. This is *ambiguous outcome*.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant P as Payment provider
    participant D as Database
    C->>A: POST /payments (idempotency key K)
    A->>P: Create/charge with key K
    P-->>A: Payment succeeded
    A->>D: Persist payment result
    D-->>A: Commit
    Note over A,C: Response lost or timed out
    C->>A: Retry POST with same key K
    A->>D: Lookup key K
    D-->>A: Completed, return saved result
    A-->>C: Replay old result, do not charge again
```

If the client generates a new key on retry, the server treats it as a new operation and executes the side effect again. Therefore, generate the key before the first attempt and retain it until the client learns the final outcome or queries operation status.

## 5. What is idempotency?

An operation is idempotent if executing it multiple times with the same identifier/context does not undesirably alter the business outcome after the first execution.

Examples:

- `PUT /users/123/profile` setting a profile to a fixed value is typically idempotent in final state.
- `DELETE /sessions/abc` can usually repeat with the final state remaining deleted.
- `POST /payments` is normally non-idempotent if each call creates a new transaction.
- `POST /orders` can become idempotent when the server accepts a stable key and creates at most one order for that key.

Idempotency does not mean every call returns a byte-identical response or emits zero logs/audit events. What matters is protecting business side effects and consistently resolving the outcome of a single operation.

Nor is HTTP method alone enough to declare an implementation safe. A `GET` endpoint must not create business side effects. A `PUT` endpoint might send an email on every call if implemented incorrectly. Always verify actual semantics.

## 6. Choosing idempotency keys properly

### 6.1. Where is the key generated?

Generate the key where the boundary of business intent is known:

- Mobile/web client generates a key for a single form submission or confirmation action.
- Backend generates an operation ID when initiating a workflow and returns it to the client.
- Producer generates an event ID when writing an event into an outbox.
- Scheduler generates a job ID per logical scheduled run, preserving it when retrying that job.
- Orchestrating service generates an idempotency key for calls to an external provider.

Never generate a new key inside a retry loop. Never generate keys in middleware that re-runs each time a request passes through a proxy if the goal is recognizing the same operation.

### 6.2. Key scope

Keys must be bound to an appropriate scope, such as:

- Tenant/account or authenticated principal.
- Operation/endpoint name or business type.
- Client-supplied idempotency key.

A storage identifier could be `(tenant_id, operation_type, idempotency_key)`. This prevents two tenants from accidentally colliding on the same key string and prevents an order-creation key from colliding with a refund operation.

Never use the key as an authorization mechanism. Every retry must still authenticate the caller and check authorization to access the stored result.

### 6.3. Randomness and uniqueness

Keys should have high entropy, be unpredictable, and contain no personal data or secrets. Random UUIDs or sufficiently long random tokens generally work well. Do not generate keys naively from timestamps or client-side sequential numbers if collisions or guessing are possible.

Do not use emails, card numbers, phone numbers, or sensitive payloads as keys. Keys may appear in logs, headers, and metadata, so treat them as controlled technical identifiers.

### 6.4. Same intent uses same key; new intent uses new key

Client rules:

- Generate the key before the first request.
- Persist the key alongside the pending operation state.
- On retrying the same payload/business action, resend the old key.
- When the user edits content changing intent or starts a new action, generate a new key per product rules.
- Once a final outcome is received, never reuse the key for a subsequent operation.

If the client reloads or the app closes, store the key durably enough for the operation lifecycle, such as form/draft state or a server-side operation record. Avoid logging sensitive keys or storing them in violation of device policy.

## 7. Designing APIs that support idempotency

Example payment creation request:

```http
POST /v1/payments HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 6c2c2e2e-3e6d-4d80-9f10-2f7a7e7f5c01

{
  "order_id": "ORD-1001",
  "amount": 125000,
  "currency": "VND"
}
```

A client resending the same operation must reuse `Idempotency-Key`. The server should return the result already recorded for that key rather than creating a new payment.

### 7.1. Behavior on first submission

1. Authenticate caller and verify authorization.
2. Validate the request and compute a fingerprint from business-meaningful fields.
3. Claim the key in storage via an atomic operation/unique constraint.
4. Record `IN_PROGRESS` or an equivalent status.
5. Execute side effects using appropriate transactions/outbox/provider idempotency.
6. Persist the final outcome and replayable response.
7. Return response to the client.

### 7.2. Behavior when the key already exists

- If the key completed and fingerprints match: return the saved result.
- If the key is `IN_PROGRESS`: return an in-progress status or retry-later response per contract.
- If the key exists with a different payload/fingerprint: reject with a clear conflict/validation error; do not execute new side effects.
- If the key is in a failed state: apply the defined retry policy; do not silently spawn a new operation.

### 7.3. Replayed responses

The API must specify the response on retry. It can replay the original final status code and body, or return the current operation resource. A header such as `Idempotency-Replayed: true` helps clients/observability distinguish replays, provided it is specified in the contract.

Never return saved data for a key to a different caller. Before replaying a response, re-verify identity and access permissions.

## 8. Storing idempotency records

Idempotency records must survive restarts, deployments, and multiple replicas. Storing them in one Pod's memory is insufficient because retries can land on another Pod or the old Pod may have been replaced.

Illustrative data schema:

```sql
CREATE TABLE idempotency_records (
    tenant_id           TEXT NOT NULL,
    operation_type      TEXT NOT NULL,
    idempotency_key     TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    status              TEXT NOT NULL,
    response_status     INTEGER,
    response_body       JSONB,
    resource_id         TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at          TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);
```

This schema is illustrative; pick data types, indexes, encryption, and retention based on your database engine and data policy. Do not store full responses if they contain sensitive data or vary by caller permissions. You can store a `resource_id` and reconstruct the response after authorizing.

### 8.1. Unique constraints to prevent race conditions

Two retried requests can arrive nearly simultaneously and both observe "key does not exist". Using a non-atomic `SELECT` followed by `INSERT` lets both execute the side effect.

Use a unique constraint/transaction/atomic insert so only one request claims the key. The other request must read the existing record state and handle it according to `IN_PROGRESS` or `COMPLETED` policy.

### 8.2. Fingerprints to detect differing payloads

Compute the fingerprint from normalized data and fields defining business intent, such as order ID, amount, currency, and operation type. Do not mechanically hash the raw body if it includes timestamps, unstable fields, or varying JSON key order.

If the same key arrives with a different fingerprint, return a conflict error and write a safe audit/log entry. Never treat it as a valid retry.

### 8.3. Persisting processing state

A simple state machine:

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: Claim key succeeds
    IN_PROGRESS --> COMPLETED: Side effect and result persisted
    IN_PROGRESS --> RETRYABLE_FAILURE: Recoverable error
    IN_PROGRESS --> TERMINAL_FAILURE: Non-retryable error
    RETRYABLE_FAILURE --> IN_PROGRESS: Controlled retry
    COMPLETED --> COMPLETED: Duplicate request, replay result
    TERMINAL_FAILURE --> TERMINAL_FAILURE: Return saved error per policy
```

Stuck `IN_PROGRESS` records need a timeout/lease or reconciliation mechanism. Never blindly delete an in-progress record just because a few seconds passed; the external operation may have succeeded even if the service lost connectivity.

## 9. Handling side effects across multiple systems

An API may write to a database and then call a payment provider, send an email, or publish an event. An idempotency record in the API's database does not automatically guard side effects in external systems.

### 9.1. Use provider idempotency keys when supported

When calling payment/email/shipping providers, pass a stable key tied to the business operation. If the provider supports idempotency, retrying with the same key will not create extra transactions. Map the provider key to your internal operation ID for investigation.

Do not assume all providers share identical semantics. Verify key scope, retention window, behavior on mismatched payloads, and responses when the initial request is still processing.

### 9.2. Transactional outbox

When needing both DB writes and event publishing, a transactional outbox writes business state and an outbox record inside the same database transaction. A publisher can resend events after crashes; consumers use event IDs/inboxes to prevent duplicate processing.

Outbox does not deliver absolute exactly-once semantics. It prevents losing events between DB commit and publish, while duplicate deliveries still require handling.

### 9.3. Sagas and compensation

In multi-service workflows, a side effect may finish at one step before a later step fails. You cannot always roll back like a single DB transaction. Use sagas/compensation carrying operation IDs and step states so retries or compensating actions run safely.

For example: create order -> reserve inventory -> charge payment. If charging times out, do not initiate a new payment with a different key; look up status via operation/provider key. If the workflow must cancel, release inventory or issue a refund via dedicated compensation actions with their own idempotency keys.

## 10. Retries at client, proxy, and service mesh

Retries can run at multiple layers simultaneously. If the client retries 3 times, the proxy retries 3 times, and the service SDK retries 3 times, one operation can trigger far more attempts than expected.

### 10.1. Retry layers inventory

| Layer | Retry cause | Required controls |
|---|---|---|
| UI/client | Timeouts, user double-clicks | Keep operation key, disable submit while pending, display status |
| HTTP SDK | Connection errors, configured statuses | Retry policy, timeouts, backoff, idempotency key |
| Load balancer/proxy | Upstream resets, connect failures | Retry only safe methods/routes; forward the same key |
| Service mesh | Outlier/timeout/retry policies | Cap retry budgets, avoid multiplying client retries |
| Backend SDK | DB/network/provider transient errors | Per-dependency idempotency and retries |
| Queue consumer | Crash before ACK/commit | Event ID, inbox/dedup, retry/DLQ |
| Scheduler | Job timeout or lease expiration | Stable job ID, lease/fencing, and idempotent handlers |

### 10.2. Retry only recoverable errors

Typically consider retrying network resets, connect timeouts, rate limits with `Retry-After`, or transient 5xx errors. Never blindly retry validation errors, authentication, authorization, or business rejections. Some 5xx errors can also happen after a side effect succeeded, so idempotency remains mandatory.

### 10.3. Backoff and jitter

Use bounded exponential backoff with jitter so many clients retrying together do not cause a retry storm. Enforce maximum attempts, maximum elapsed time, and retry budgets. When a provider returns `Retry-After`, honor the wait time if compatible with contracts.

Never let every layer independently retry multiple times without a combined cap. Designate which layer owns retries and restrict other layers to safe, observable retries.

## 11. Retries in connection and session contexts

### 11.1. Connection reset after sending a request

If a connection resets before the server receives the full request, retrying may be safe from side effects because the server never processed it. However, clients rarely know for certain whether the server received the request. Once part or all of the body is transmitted, the server may have processed it. Use idempotency keys so you never have to guess from TCP state.

### 11.2. Connection pools and retries

A connection pool may hand out a socket already closed by the peer before the client noticed. The first request on that stale socket fails; the SDK may open a new connection and retry. If the request mutates state, keep the idempotency key stable across the resend.

### 11.3. HTTP/2, HTTP/3, and multiple requests per connection

One connection can multiplex many streams. Resetting one stream does not necessarily fail other streams; a connection ID cannot identify a single operation. Observe via request/trace/operation IDs and idempotency keys.

### 11.4. Sessions do not guarantee single execution

Session affinity may route a user's requests to the same backend, yet it does not stop clients from sending two identical requests. If a backend swaps Pods or uses a shared session store, retried requests can still reach another replica. Idempotency state must be shared/durable across replicas.

## 12. Designing an API retry policy

A policy must clearly specify:

- Connect timeout, total request timeout, and backend processing timeout.
- Which errors are retried and which layer retries them.
- Maximum attempts, backoff, jitter, and retry budgets.
- Whether an idempotency key is required and its retention lifetime.
- Behavior when the same key is `IN_PROGRESS`.
- Behavior when the same key arrives with a different payload.
- How clients query status when outcomes are ambiguous.
- Handling when an external provider completed but the backend failed to persist the result.

### 12.1. Illustrative HTTP behavior

| Scenario | Suggested response | Client action |
|---|---|---|
| First attempt completed | 201/200 per contract | Save result, end operation |
| Retry with completed key | Replay status/body or current resource | Do not generate a new key |
| Same key currently processing | 202/409 or contract-defined response | Poll operation status or retry same key after delay |
| Same key with different payload | 409 Conflict or clear validation error | Stop retrying same payload/key; create new operation only if intended |
| Transient failure before claiming key | 429/503 or network error | Retry per policy with same key |
| External provider outcome unknown | Pending/unknown status with operation ID | Query status; never re-charge with a new key |

Exact HTTP codes must be agreed upon in the API contract. Do not pick status codes casually; document exact semantics and client behavior.

## 13. Idempotency for queue consumers and background jobs

Message brokers commonly provide at-least-once delivery. Consumers can receive the same event multiple times after crashes, timeouts, or failed ACKs/commits.

### 13.1. Stable event IDs

Producers generate the event ID once when writing the event/outbox. When republishing on retry, reuse that event ID. If each retry creates a new event ID, consumers cannot recognize duplicates.

### 13.2. Inbox/deduplication records

Consumers store `(consumer_name, event_id)` with a unique constraint. Within the same transaction, if the event is unprocessed, update business state and insert into the inbox; if it already exists, skip the duplicate side effect and ACK the message per policy.

Conceptual SQL example:

```sql
BEGIN;

INSERT INTO consumer_inbox (consumer_name, event_id, processed_at)
VALUES ('invoice-worker', 'evt-1002', CURRENT_TIMESTAMP)
ON CONFLICT (consumer_name, event_id) DO NOTHING;

-- Update invoice only if the inbox insert created a new row.
-- Check row count/RETURNING with the appropriate driver.

COMMIT;
```

This is illustrative. Application logic must inspect the insert result inside the transaction; never execute the side effect first and check for duplicates afterward.

### 13.3. Job IDs and leases

For schedulers, assign a stable job ID per logical run. Leases grant temporary ownership to one worker; fencing tokens/versions prevent an old worker from overwriting results after its lease expires and a new worker takes over.

Never use a single generic job name for all runs if each scheduled execution is a separate intent. For instance, `daily-settlement:2026-11-30` identifies one settlement period; retries for that period preserve the ID, while tomorrow's period gets a new ID.

## 14. Idempotency key retention and expiration

Idempotency records must outlive the window during which the same operation can be retried or replayed. Too-short TTLs allow stale requests to re-execute after records are purged.

Choose retention based on:

- Client retry window and how long users might return to a pending screen.
- Proxy, SDK, and downstream timeout/retry windows.
- Queue retention, DLQ retention, and replay windows.
- Reconciliation SLAs and business dispute windows.
- Data retention regulations and storage cost.

For payments/orders, retention may be much longer than for ordinary web requests. No single default TTL fits every business domain.

When records expire:

- Never delete records while `IN_PROGRESS` or unreconciled.
- Optionally retain tombstones/key hashes longer than response payloads to prevent accidental reuse.
- Purge/redact sensitive responses per retention policy.
- Ensure clients never reuse old keys for new operations.
- If a key expired yet the client retries, the API must explicitly define whether to reject, look up the operation, or treat as new—avoid surprising behavior.

## 15. Security and access control

Idempotency keys are not credentials and must never grant access to results without authentication. Anyone guessing a key must not be able to retrieve another user's response.

Controls:

- Authenticate and authorize before returning replayed results.
- Scope keys by tenant/account and operation type.
- Use high-entropy keys free of PII or secrets.
- Enforce header length and format limits to prevent storage abuse.
- Rate-limit requests generating new keys.
- Avoid logging sensitive payloads or responses alongside keys in unprotected systems.
- Encrypt idempotency records and enforce proper retention.
- Restrict admin tool replays and audit all manual interventions.

Fingerprints should avoid storing raw secrets. Hash normalized fields appropriately while considering low-entropy fields and brute-force risks.

## 16. Observing retries and duplicates in production

To detect retries, logs/metrics/traces must capture consistent attributes:

| Attribute | Meaning |
|---|---|
| `operation_id` | Cross-service logical operation identifier |
| `request_id` | Current attempt identifier |
| `trace_id` / `span_id` | Links distributed traces and individual steps |
| `idempotency_key_hash` | Safe fingerprint to count/correlate keys without logging raw keys |
| `attempt` | Attempt number when determinable |
| `retry_reason` | Timeout, reset, 429, 5xx, redelivery, etc. |
| `result_state` | New, in-progress, replayed, completed, conflict |
| `provider_reference` | External transaction ID if permitted for storage |

Metrics to track:

- Retry rate by client, route, and dependency.
- Replayed requests served from the idempotency store.
- Conflicts from same key with differing payloads.
- Keys stuck `IN_PROGRESS` and oldest record age.
- Duplicate events/jobs deduplicated.
- Duplicate payments/orders or invariant violations.
- Connection resets, timeouts, upstream retries, and retry budget exhaustion.

Never put raw idempotency keys in metric labels due to high cardinality and identifier exposure. Use counters by state/route and protected hashes in controlled logs.

## 17. Testing retries and idempotency

Tests must reproduce real failure windows, not just send the same request sequentially twice.

### 17.1. Minimum test suite

1. Send first request and confirm exactly one resource is created.
2. Resend same key, same payload; confirm same result returned with zero extra side effects.
3. Send concurrent requests with the same key; confirm only one claims it and only one side effect occurs.
4. Send same key with a different payload; confirm conflict error and no second operation.
5. Crash after provider succeeds but before saving response; retry must look up provider key and not create a new transaction.
6. Crash after DB commit but before HTTP response; retry replays saved result.
7. Send requests across different replicas; confirm shared idempotency state.
8. Expired TTL or key in pending state; confirm policy-compliant behavior.
9. Retry through proxy/service mesh; confirm key forwards intact.
10. Consumer receives redelivered event after pre-ACK crash; confirm inbox/dedup blocks duplicate side effects.

### 17.2. Fault injection

Actively inject scenarios:

- Drop response after backend commit.
- Reset connection after request body is sent.
- Delay provider response past client timeout.
- Kill Pod mid-processing before ACK/commit.
- Trigger DB failover after writing an idempotency record.
- Send two requests with the same key to two different replicas.
- Let provider succeed while backend misses the response.

After every test, reconcile resource counts, transactions, events, and external side effects. Checking HTTP responses alone is insufficient.

## 18. Lab exercise: preventing double charges on client retry

A checkout app sends `POST /payments`. The client times out after 8 seconds. The payment provider may finish in 12 seconds. The API gateway retries once on upstream connection reset. The client also auto-retries up to twice. Currently, the backend creates a new payment record on every POST.

Design the solution:

1. Identify which layers can retry and total possible attempts.
2. Choose where the idempotency key is generated and how it persists across client, gateway, and backend/provider retries.
3. Distinguish request ID, trace ID, session ID, and idempotency key in logs.
4. Design unique scope and fingerprint for the payment operation.
5. Define behavior while the same key is `IN_PROGRESS`.
6. Handle the case where the provider charged the user but the API timed out before saving the result.
7. Handle two concurrent requests with the same key hitting two different replicas.
8. Choose TTL and status lookup flow after the client closes the app.
9. Write tests proving no two payments occur for one intent.

### Reference solution approach

The client creates the key once when the user confirms payment and keeps it unchanged across all retries. The gateway forwards the exact key; the backend scopes `(tenant_id, create_payment, key)` with a unique constraint and a fingerprint of order ID, amount, and currency. Of two concurrent requests, only one claims the key; the other reads `IN_PROGRESS` or replays the result.

The backend passes a corresponding stable key to the payment provider if supported. On provider timeout, the backend does not generate a new key; it queries the transaction via provider key/reference or retries with the same key per provider contract. After confirming the outcome, persist payment state and response/resource ID durably. If a crash happens after provider success and before DB commit, reconciliation locates the created transaction to complete the internal record.

Request IDs are fresh per attempt; trace IDs vary depending on trace initiation; operation ID and idempotency key stay constant for the same intent. Session ID ties only to the user session. TTL must cover client retries, provider processing, and pending-lookup windows; for payments, factor in reconciliation and retention policies.

Test concurrently across two replicas, drop responses after provider success, restart the API before saving results, and resend the same key. Pass criteria require exactly one business payment, every attempt with the key resolving to the same outcome, and zero duplicate side effects.

## 19. Retry and idempotency design checklist

### Identifiers

- [ ] Defined the boundary of a single business intent.
- [ ] Idempotency key is created before the first send and kept constant across retries.
- [ ] Request ID/trace ID can change per attempt; operation ID/key remain stable.
- [ ] Session IDs and connection IDs are never used as idempotency keys.
- [ ] Keys have entropy, are scoped by tenant/operation, and contain no sensitive data.

### Server-side handling

- [ ] Unique constraints or atomic claims prevent races across replicas.
- [ ] Fingerprints detect same key with mismatched payloads.
- [ ] `IN_PROGRESS`/`COMPLETED`/failure states exist along with reconciliation for stuck states.
- [ ] Responses/results are persisted durably or safely reconstructible.
- [ ] Callers are authorized before replaying results.
- [ ] TTL covers retry/replay windows with explicit expiration policies.

### Retries and side effects

- [ ] Retries apply only to appropriate errors, with backoff/jitter and retry budgets.
- [ ] Retries do not multiply unboundedly across client, proxy, mesh, and SDK.
- [ ] External providers receive idempotency keys where supported.
- [ ] Outbox/inbox/saga patterns are used appropriately for multi-system workflows.
- [ ] Consumers/jobs use stable event IDs/job IDs and idempotent handlers.
- [ ] ACKs/commits happen only after results are durably persisted per broker semantics.

### Observability and testing

- [ ] Logs/traces link operation ID, request ID, attempt, and replay status.
- [ ] Metrics cover retries, replays, conflicts, stuck `IN_PROGRESS`, and duplicates suppressed.
- [ ] Concurrency tests span multiple replicas.
- [ ] Fault injection covers timeouts, connection resets, and crashes at critical points.
- [ ] Side effects are reconciled in databases and external providers, not just HTTP responses.

## 20. Operational principles to remember

Retries help systems recover from transient network or dependency faults, but a timeout never tells you for certain whether the server executed the operation. Create an idempotency key per business intent and preserve it across every resend. Use request IDs and trace IDs to observe individual attempts, session IDs for user sessions, and connection IDs for network diagnostics—never conflate these roles.

Server-side, persist idempotency state durably, claim keys atomically, verify fingerprints, and guard side effects across databases, external providers, queues, and workers. Coordinate retries across layers using backoff, jitter, attempt limits, and retry budgets. Only after testing timeout ambiguity, concurrency, crashes, and redelivery can a team trust that retries will not turn one intent into multiple transactions.
