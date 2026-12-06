# Verifying Duplicate Requests Do Not Cause Unintended Side Effects

> **Lesson Scope:** Deployment Strategy Testing in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. This lesson guides verifying that a business operation does not execute multiple times when requests are re-sent, clients/gateways retry, workers redeliver messages, or multiple application versions process traffic concurrently during Rolling Update, Blue-Green, and Canary rollouts. Core focus: idempotency, deduplication, concurrency, ambiguous timeouts, external side effects, observability, and fault drills.

## 1. Why Must Duplicate Requests Be Tested?

In distributed systems, the same request can reach an application multiple times even when a user clicks once. Common causes include:

- Client timeout after the server already finished processing; the client retries because it received no response.
- Load Balancer, API Gateway, SDK, or service mesh retrying requests.
- Users double-clicking buttons or opening two tabs performing the same action.
- Workers receiving redelivered messages due to lost ACKs or expired visibility timeouts.
- Pipelines retrying a step after losing connection to a target system.
- During rollouts, retried requests hitting a different application version.
- Traffic replays, webhook redeliveries, or event consumers recovering post-incident.

If each request arrival triggers a fresh side effect, the system may create duplicate orders, double-capture payments, send multiple emails, deduct inventory repeatedly, or provision duplicate resources for one intent.

Payment example:

~~~text
Client                  Checkout API             Payment provider
  |                          |                           |
  | POST /payments           |                           |
  | Idempotency-Key: K-123   |                           |
  |------------------------->|                           |
  |                          | Capture payment           |
  |                          |-------------------------->|
  |                          |           Success         |
  |                          |<--------------------------|
  |                     Commit result                    |
  |                          |                           |
  |          Response lost / network timeout             |
  X                          |                           |
  |                          |                           |
  | Retry same request       |                           |
  | Idempotency-Key: K-123   |                           |
  |------------------------->|                           |
  |                          | Return stored result      |
  |<-------------------------|                           |
  |                          |                           |
  |                 Only one capture                      |
~~~

The goal is not stopping duplicate requests from ever occurring. The goal is guaranteeing repeated receipts or retries produce zero unintended extra side effects while returning consistent outcomes to callers.

## 2. Distinguishing Duplicate Requests, Retries, and Duplicate Business Actions

Related but distinct concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| Duplicate request | Same request submitted multiple times | Two POSTs sharing an idempotency key |
| Retry | Resending after failure or timeout | SDK retrying after HTTP 503 |
| Redelivery | Broker delivering a message again | Consumer fails to ACK before visibility timeout |
| Replay | Intentionally re-sending stored requests/events | Replaying webhooks post-incident |
| Duplicate business action | Two distinct requests sharing one business intent | Two tabs creating the same order |
| Duplicate side effect | An effect executed more than once | Two captures on the same payment intent |

Two requests with identical payloads do not always share one intent—a user can legitimately purchase the same item twice in separate orders. Conversely, two different payloads might still represent the same business operation if they reference the same checkout/payment intent.

Therefore, systems need stable business operation identifiers rather than comparing raw payloads or timestamps alone.

## 3. What Is Idempotency?

An idempotent operation can run multiple times with the same identifier/inputs while leaving final state equivalent to running once.

Examples:

- Setting a subscription status to `ACTIVE` can be idempotent for the same target state.
- Setting replica count to 4 is a repeatable desired-state operation.
- Creating a new payment is typically non-idempotent if each call creates a charge.
- Adding 100 to a balance is non-idempotent if applied twice.
- Recording an event keyed by event ID can be idempotent if consumers deduplicate.

HTTP method semantics help but do not replace business-level idempotency:

| Method | Standard Semantics | Caveat |
| --- | --- | --- |
| `GET` | Safe and idempotent | Must never trigger business side effects |
| `PUT` | Idempotent per HTTP semantics | Repeating the same target state adds no extra effect |
| `DELETE` | Idempotent per HTTP semantics | Subsequent calls may return different status codes while final state remains equivalent |
| `POST` | Not inherently idempotent | Requires explicit contract or idempotency key for creates/charges |
| `PATCH` | Not inherently idempotent | Depends on patch content and application logic |

A `POST` endpoint can be made idempotent at the application layer. A `PUT` endpoint can still cause unwanted side effects if every call fires a fresh email or event without deduplication.

## 4. Idempotency Keys and Business Operation IDs

An idempotency key is an identifier generated by the client or caller for a single logical operation. Every retry of that operation must reuse the exact same key.

Example:

~~~http
POST /v1/payments
Idempotency-Key: pay-intent-7f9a
Content-Type: application/json

{
  "order_id": "order-842",
  "amount": 125000,
  "currency": "VND"
}
~~~

The server persists the key alongside scope, payload fingerprint, processing state, and outcome. When the same key arrives again, the server replays the stored outcome or reports in-progress status instead of re-executing side effects.

### 4.1. Keys Must Represent One Business Intent

Generate the key before the first attempt and reuse it across retries. Never generate a fresh UUID per attempt—if every retry carries a new key, the server treats them as separate operations.

For payments, tie keys to a payment intent or order payment operation. For order creation, tie keys to a checkout submission. For webhooks, the sender's event ID usually serves as the deduplication identifier.

### 4.2. Key Scoping

Avoid bare global keys without scope. A record usually combines:

- Tenant/account or principal.
- Operation/endpoint.
- Idempotency key.
- API/business operation version when semantics intentionally change.

Two tenants might independently pick identical key strings. Scoping prevents collisions and cross-tenant outcome leaks.

### 4.3. Never Substitute Request IDs or Trace IDs for Idempotency Keys

Request IDs identify individual transport attempts; each retry often generates a new request ID. Trace IDs serve observability and may regenerate per attempt. Idempotency keys identify a single business operation across attempts.

Link request IDs, trace IDs, and idempotency keys in logs, but never conflate their roles.

## 5. Server-Side Idempotency Handling Flow

A typical implementation follows these steps:

1. Authenticate caller and resolve tenant/principal.
2. Parse and validate the request.
3. Compute a canonical payload fingerprint.
4. Atomically claim the idempotency key within scope.
5. If key is `COMPLETED` and fingerprint matches, return the stored response.
6. If key is `IN_PROGRESS`, wait briefly or return in-progress status.
7. If key exists with a different payload, reject per contract.
8. If key is new, execute the business operation and side effects via transaction/workflow.
9. Persist final result against the key.
10. Return a response replayable on future retries.

~~~text
Request + Idempotency-Key
          |
          v
  Authenticate / validate
          |
          v
  Compute payload fingerprint
          |
          v
  Atomic key claim / lookup
          |
      +---+------------------+
      |                      |
  New key                Existing key
      |                      |
      v                +-----+----------+
  Mark IN_PROGRESS     |                |
      |             COMPLETED        IN_PROGRESS
      v                |                |
  Execute once         v                v
      |             Replay result    Wait / 202 /
      v             if fingerprint   bounded retry
  Commit result       matches
      |
      v
  Mark COMPLETED
      |
      v
  Return response
~~~

### 5.1. Claims Must Be Atomic

Two concurrent requests could both check "key does not exist" and both execute side effects if checking and writing are non-atomic.

Use unique constraints, transactions, atomic inserts, or locks so only one request claims a new key as `IN_PROGRESS`. Concurrent contenders must observe the claimed state.

### 5.2. Persisting Replayable Results

Store enough data to return consistent responses: status code, business resource ID, response body or safe reconstructible reference, and needed metadata. Avoid storing excess sensitive data unnecessarily.

If the initial order creation succeeds yet the response drops, retries must return the exact same order ID rather than creating a new order.

### 5.3. Payload Fingerprints

Same key with a different payload must be handled explicitly. For example, key `K-123` first arrives with amount 125000 and later with 150000. The server must neither silently return the old result nor execute a second charge.

Typically return a conflict error per API contract, write an audit log, and skip side effects. Canonicalization must be stable: JSON key ordering, defaults, units, and types must not cause identical requests to produce differing fingerprints.

## 6. IN_PROGRESS, COMPLETED, and UNKNOWN States

Not every request resolves instantaneously. Maintain an explicit state model:

| State | Meaning | Behavior on Duplicate Receipt |
| --- | --- | --- |
| `NEW` | No operation record exists | Claim and process |
| `IN_PROGRESS` | One attempt owns the operation | Bounded wait or return in-progress status |
| `COMPLETED` | Side effect and result recorded | Replay stored outcome |
| `FAILED_FINAL` | Permanent failure determined | Replay stored failure per contract |
| `RETRYABLE` | Safe to retry | Retry under same operation/key after reconciling |
| `UNKNOWN` | Uncertain whether external system executed | Reconcile before re-invoking |
| `EXPIRED` | Deduplication record retention elapsed | Handle only per policy and business identity |

### 6.1. Never Release Keys Immediately on Timeout

If the server times out calling a payment provider, never delete the key and let retries execute a fresh charge. The provider may have captured the payment while the response dropped.

Hold state as `UNKNOWN`, query the provider using an operation/provider reference, or retry with the exact same provider idempotency key if supported.

### 6.2. Leases and Worker Crashes

If a worker crashes holding a key in `IN_PROGRESS`, the record can stall indefinitely. Use leases/heartbeats and recovery policies:

- Track owner/attempt ID.
- Record start timestamp and lease expiry.
- Allow only valid owners to finalize.
- Require recovery workers to inspect side effects before reclaiming.
- Never treat an expired lease as proof that no side effect occurred.

### 6.3. Failure Outcomes Need Semantics Too

If the initial attempt fails validation, store and replay the permanent failure. If it fails due to a transient dependency outage prior to any side effect, allow retries per policy. Separate permanent failures, retryable failures, and unknown outcomes.

## 7. Preventing Race Conditions Under Concurrent Requests

Sequential tests alone are insufficient. Duplicate bugs frequently appear when two requests read key state almost simultaneously.

Broken implementation example:

~~~text
Request A: SELECT key -> not found
Request B: SELECT key -> not found
Request A: create payment
Request B: create payment
Request A: INSERT key
Request B: INSERT key fails (too late)
~~~

Unique constraints block the duplicate key insert but cannot un-capture the second payment created by Request B.

Safe design claims the key before triggering side effects:

~~~text
Request A: atomic INSERT key -> IN_PROGRESS (success)
Request B: atomic INSERT key -> conflict
Request A: execute business operation once
Request B: read IN_PROGRESS / wait
Request A: commit result -> COMPLETED
Request B: replay same result
~~~

### 7.1. Testing Concurrency

- Dispatch multiple concurrent requests sharing one key.
- Use synchronization barriers to maximize race windows.
- Send identical payloads and tenants.
- Verify only one business resource is created.
- Verify side-effect count equals exactly one.
- Verify all responses return identical resource/result semantics.
- Repeat across process restarts or database failovers.

### 7.2. Atomicity Between Idempotency Records and Business Writes

When idempotency records and business state share one database, wrap both in the same transaction. When side effects cross into external systems, use workflows, transactional outboxes, and provider idempotency—a single database transaction cannot span payment gateways, email providers, and message brokers.

## 8. External Side Effects: Payments, Emails, Webhooks, and Provisioning

One action can produce multiple distinct side effects:

- Inserting an order row in a database.
- Capturing payment at a provider.
- Publishing an `OrderCreated` event.
- Sending a confirmation email.
- Reserving inventory.
- Invoking partner webhooks.
- Provisioning cloud resources.

Deduplicating requests at the API boundary does not automatically deduplicate every downstream side effect. Enforce identity and idempotency at every boundary.

| Side Effect | Protection Mechanism |
| --- | --- |
| Database row | Unique business keys/transactions |
| Payment capture | Provider idempotency keys and reconciliation |
| Event publish | Transactional outbox + event ID |
| Event consume | Inbox/dedup store keyed by event ID |
| Email/notification | Notification operation ID and provider support where available |
| Inventory reservation | Reservation ID and conditional state transitions |
| Webhook | Delivery ID, receiver deduplication, and retry contract |
| Cloud resource | Stable resource names/operation IDs and desired-state reconciliation |

### 8.1. Transactional Outbox

If an order commits yet event publishing fails, retrying can double-publish unless outbox identity exists. Transactional outbox writes the business mutation and event record in one transaction; publishers may retry delivery, but the preserved event ID lets consumers deduplicate.

### 8.2. Consumer Inbox/Deduplication

Consumers persist processed event IDs. Claiming the event ID and updating business state should share one database transaction whenever possible. If an ACK drops, redelivery sees the completed inbox record and skips re-applying side effects.

### 8.3. Avoid Blanket "Exactly-Once" Claims

In distributed systems, messages can arrive at-least-once and responses can drop. Rather than claiming system-wide exactly-once delivery, engineer idempotency, deduplication, transactional state, and reconciliation at each boundary. Effectively once-applied side effects are achievable within explicit boundaries and failure assumptions.

## 9. Duplicate Requests During Rolling Update, Blue-Green, and Canary

Multi-version rollouts increase the likelihood of one business operation spanning different instances or versions.

### 9.1. Rolling Update

An initial attempt may hit Pod v1 while a retry lands on Pod v2. If versions maintain separate dedup stores or key formats, retries can duplicate side effects.

Requirements:

- Share one idempotency store with appropriate consistency.
- Keep key scopes/formats stable across v1 and v2.
- Maintain idempotency record schema compatibility.
- Ensure v1 and v2 interpret `IN_PROGRESS`/`COMPLETED` identically.
- Never retire old records while retry windows remain open.

### 9.2. Blue-Green

Blue and Green may both serve traffic during cutover/draining. If retries fall back from Green to Blue, both pools must recognize the exact same business operation. Never include version numbers inside idempotency keys if doing so creates distinct keys per pool.

If both environments run separate databases/dedup stores, prove replication or routing fencing works. Never assume traffic shifting transfers in-memory idempotency state.

### 9.3. Canary

An initial request may reach candidate while a retry lands on stable—or vice versa. Candidate must never isolate a separate dedup namespace that blinds it to operations already processed by stable.

Segment metrics by version to spot regressions, while keeping idempotency identities unified at the business operation level across versions.

### 9.4. Rollback and Mixed-Version Operation

Code rollbacks do not delete idempotency records or emitted events. Older versions must parse records written by newer versions. When record schemas evolve, apply expand–migrate–contract and verify compatibility prior to rollout.

## 10. Idempotency Keys, Retention, and TTL

Deduplication works only while records remain stored. TTLs must exceed real retry/replay windows.

Consider:

- Client retry policies.
- API Gateway/SDK retry windows.
- Queue retention and redelivery delays.
- Webhook sender retry schedules.
- Job retries and manual replay windows.
- Incident detection and recovery timelines.
- Batch/consumer delays.
- Business/audit policies.

If a payment key expires after 24 hours while webhooks redeliver up to 72 hours later, duplicate charges can occur once the store forgets the old key.

### 10.1. TTL Must Never Be Shorter Than Retry Windows

Set retention per operation class. Payments/orders require longer retention than cache invalidations or side-effect-free calls. For permanent business identities, unique constraints on business resources provide secondary protection after idempotency records expire.

### 10.2. Safe Record Cleanup

Cleanup jobs must:

- Delete only expired records per policy.
- Never delete `IN_PROGRESS` or unreconciled `UNKNOWN` records.
- Preserve required audit references.
- Avoid deleting records currently undergoing retries.
- Enforce batch sizes and rate limits.
- Emit metrics on deleted counts and cleanup failures.

### 10.3. Key Reuse

If a caller reuses an old key for a brand-new business intent, the server may replay the stale outcome. Contracts must mandate fresh keys per intent alongside strict key scoping. Order/payment creation can add business ID/intent ID constraints as extra guards.

## 11. Testing Post-Commit Timeouts and UNKNOWN Outcomes

This scenario belongs in every test suite because it models the most common failure:

~~~text
1. Server receives request K-123
2. Server claims idempotency key
3. Server commits order/payment operation
4. Response is lost before reaching client
5. Client times out
6. Client retries K-123
7. Server returns committed outcome
8. Side effect count stays 1
~~~

Test multiple failure cut-points:

- Timeout before claiming the key.
- Crash after claiming key, before business transaction.
- Crash inside transaction prior to commit.
- Crash immediately post-commit before sending response.
- External provider succeeds while response drops.
- Server fails marking `COMPLETED` after provider succeeded.
- Client receives response while upper-tier caller loses ACK.

Define explicit recovery rules for every cut-point. Never downgrade `UNKNOWN` to `FAILED` merely to simplify retries.

### 11.1. Reconciliation

When outcomes are ambiguous:

1. Preserve the operation ID and idempotency key.
2. Query the business database.
3. Query providers or external systems using references.
4. Inspect outbox/inbox tables and event logs.
5. Reconcile final state.
6. Retry only when proven unexecuted or guaranteed idempotent downstream.
7. Log reconciliation outcome and actor.

## 12. Testing Duplicates Across Multiple Layers

Comprehensive tests locate where duplicates arise:

| Layer | Scenario | What to Verify |
| --- | --- | --- |
| UI/client | Double-clicks, retries post-timeout | Client retains identical operation key |
| SDK | Retrying 429/5xx/timeouts | Never mints a new key for the same operation |
| API Gateway/LB | Upstream retries or failovers | Backend deduplicates properly |
| Application | Two handlers accept same request | Atomic claim |
| Database | Concurrent inserts/updates | Unique constraints/transactions |
| Queue | Message redelivery | Consumer inbox/dedup |
| External provider | Timeout post-provider execution | Provider idempotency/reconciliation |
| Deployment | Retries spanning versions | Shared contract/store |
| Region failover | Retries across regions | Dedupe consistency/fencing |
| Manual replay | Operators replaying events/requests | Original event/operation ID preserved |

Never test merely by firing two sequential requests at a single Pod. Exercise production-realistic paths.

## 13. Designing Test Oracles: How to Prove Side Effects Occurred Only Once

An HTTP 200 response does not prove zero duplicates occurred. Inspect actual state and side effects wherever they persist.

Test oracles should verify:

- Business resources created per operation ID.
- Payment captures/authorizations in provider sandboxes.
- Emitted event ID counts.
- Consumer state transitions applied.
- Notifications generated/sent.
- Inventory reservations created.
- Provisioned cloud resources.
- Replayed responses returning identical resource IDs and outcomes.
- Audit logs recording multiple attempts but one successful effect.

Example expected result:

~~~json
{
  "operation_id": "checkout-submit-842",
  "request_attempts": 4,
  "idempotency_claims": 1,
  "orders_created": 1,
  "payment_captures": 1,
  "order_created_events": 1,
  "notifications": 1,
  "final_status": "COMPLETED"
}
~~~

Attempt counts may exceed one; business effect counts must match contract. Where notifications are at-least-once, verify deduplication at the notification provider/consumer rather than counting internal API calls alone.

## 14. Observability for Duplicates and Idempotency

Metrics and logs must distinguish normal retries, successfully deduplicated duplicates, and genuine duplicate side-effect bugs.

Suggested metrics:

| Metric | Meaning |
| --- | --- |
| `idempotency_requests_total` | Requests governed by idempotency contracts |
| `idempotency_replays_total` | Stored results replayed |
| `idempotency_in_progress_total` | Requests hitting in-flight operations |
| `idempotency_payload_conflicts_total` | Same key with differing payloads |
| `idempotency_claim_conflicts_total` | Requests losing atomic claim race |
| `idempotency_unknown_outcomes_total` | Operations in unknown state |
| `duplicate_business_effects_total` | Detected duplicate side effects |
| `webhook_redeliveries_total` | Webhook redeliveries |
| `message_redeliveries_total` | Queue message redeliveries |
| `reconciliation_required_total` | Operations requiring reconciliation |

Structured logs should include:

- operation ID;
- hashed/tokenized idempotency key per policy;
- non-sensitive tenant scope;
- request attempt number;
- service version/revision;
- result state;
- downstream reference ID;
- replay/dedup decision;
- trace/correlation ID.

Never log raw secrets, payment credentials, or unnecessary PII. Avoid arbitrary idempotency keys as high-cardinality metric labels; store detailed keys in logs/traces and keep metric labels bounded.

### 14.1. Alert on Side Effects, Not Just Duplicate Counts

Successfully deduplicated retries are normal traffic. Alert when:

- Duplicate business effects > 0.
- Payload conflicts spike sharply.
- `UNKNOWN` states linger unresolved.
- `IN_PROGRESS` durations exceed leases abnormally.
- Provider idempotency conflicts/errors climb.
- Event consumers apply the same event ID repeatedly without deduplicating.
- Side-effect counts diverge from business operation counts.

## 15. Mandatory Pre-Release Test Suite

| Test Case | Input | Expected Outcome |
| --- | --- | --- |
| Sequential duplicate | Same key, same payload, sent twice | One side effect, replayed response |
| Concurrent duplicate | N concurrent requests sharing key | One owner, one side effect |
| Same key, different payload | Same key with differing amount/order | Conflict error, zero new side effects |
| Different keys | Two distinct business intents | Two independent operations |
| Timeout after commit | Server commits then loses response | Retry with same key returns original result |
| Crash after claim | Process dies while `IN_PROGRESS` | Recovery creates zero second side effects |
| Provider timeout | Provider may have processed | `UNKNOWN` state and reconciliation |
| Message redelivery | Same event ID delivered repeatedly | Consumer applies once |
| Cross-version retry | Attempt 1 on v1, retry on v2 | Single business operation |
| Cross-region retry | Attempt in region A, retry in region B | Dedupe per consistency contract |
| TTL boundary | Retries before/after expiry | Correct retention policy behavior |
| Tenant isolation | Two tenants send identical key strings | Zero cross-reading/writing of results |
| Key reuse | Old key reused for new intent | Rejected or handled per explicit contract |
| Replay after rollback | Event replayed post-version switch | Zero repeated side effects |
| Partial multi-effect | Order commits, notification fails | Resumes notification without creating new order |

## 16. Integrating Tests with Deployment Strategies

### 16.1. Rolling Update

- Run duplicate tests while v1 and v2 coexist.
- Send initial attempt to v1 and retry to v2.
- Verify shared idempotency stores and schema compatibility.
- Verify Pod draining never loses `IN_PROGRESS` operations.
- Advance rollout only with zero duplicate side effects.

### 16.2. Blue-Green

- Send initial request to Green, retry to Blue after route rollback.
- Verify Blue reads operation records created by Green.
- If dedup stores are separate, prove replication/fencing works.
- Ensure queue/event consumers do not run concurrently across pools violating policy.
- Keep Blue alive long enough to cover valid retry/replay windows.

### 16.3. Canary

- Route identical operations across stable and candidate.
- Intentionally trigger retries shifting attempts across versions.
- Compare duplicate rates, side-effect counts, and business success.
- Never promote based solely on HTTP 2xx responses.
- Abort immediately on duplicate charges/orders/reservations.

### 16.4. Recreate

- Stop and restart the service while operations sit `IN_PROGRESS`.
- Verify operation records persist durably.
- Verify worker leases and recovery.
- Retry requests post-restart with the same key.
- Confirm zero new side effects occur.

## 17. Runbook When Duplicate Side Effects Are Detected

1. Halt or restrict the side-effect-creating path if faults persist.
2. Identify operation IDs, idempotency keys, tenants, and release versions.
3. Gather request attempts, traces, and downstream references.
4. Inspect databases, outbox/inbox tables, queues, and provider state.
5. Determine which side effects actually executed.
6. Never retry using a new key.
7. Reconcile against external systems.
8. Issue business compensation if required.
9. Fix idempotency, transaction, or race-condition defects.
10. Re-run duplicate, concurrency, and timeout test suites.
11. Deploy fixes via Canary/Blue-Green with guardrails.
12. Monitor duplicate side effects and close the incident only once reconciliation finishes.

### 17.1. Setting Recovery Objectives

- **RTO:** measures elapsed time from detecting duplicate side effects until stopping the fault source, resolving `UNKNOWN` operations, reconciling external systems, and confirming new requests are safe. RTO is not merely image rollback or traffic-shift duration.
- **RPO:** defines acceptable business data loss. For committed payments/orders/events, preserve operation IDs, provider references, and audit trails; never delete records just to make duplicate metrics read zero.
- Record counts of operations reconciled, resolution durations, confirmed side effects, and issued compensations. Close incidents only once data and external state reconcile completely.

Compensation never erases prior action history. A refund is a new transaction offsetting a capture; a cancellation is a new business state. Audit and enforce idempotency on compensation actions too.

## 18. Lab Exercise: Proving Checkout Never Double-Orders or Double-Charges

### Objectives

- Build an order/payment creation endpoint accepting idempotency keys.
- Test sequential and concurrent duplicate requests.
- Simulate post-commit timeouts.
- Test message redelivery and consumer deduplication.
- Route retry attempts across two versions mid-rollout.
- Reconcile side effects in the database and payment sandbox.

### Lab Conditions

- Checkout API running in a sandbox namespace.
- Database holding business operations and idempotency records.
- Payment provider sandbox or mock supporting idempotency.
- Test queue/event broker.
- Stable v1 and candidate v2.
- Load/test tool capable of parallel requests.
- Dashboards/logs filtered by operation ID and service version.
- Zero production payment credentials or customer data.

### Lab A — Sequential Duplicates

1. Create a test payment intent.
2. Send `POST` with key `K-100` and a fixed payload.
3. Save the response/resource ID.
4. Re-send the identical key and payload.
5. Verify the server returns the identical payment/order outcome.
6. Count provider captures and business records; both must equal exactly one per contract.

### Lab B — Concurrent Race

1. Use a barrier to fire 20 concurrent requests sharing the same key.
2. Keep payload and tenant identical.
3. Confirm atomic claim grants ownership to exactly one request.
4. Confirm remaining requests receive `IN_PROGRESS` or replayed results.
5. Confirm only one order/payment side effect occurred.
6. Repeat while resetting database connections and restarting processes.

### Lab C — Post-Commit Timeout

1. Have the server commit an order/payment in sandbox.
2. Block the response or drop the connection before client receipt.
3. Have the client time out and retry using the identical key.
4. Confirm the operation record is `COMPLETED` or reconciled to `COMPLETED`.
5. Confirm retry responses reference the identical resource ID.
6. Confirm provider capture count did not increment.

### Lab D — Cross-Version Retry

1. Run stable v1 and candidate v2 concurrently.
2. Send initial request to v1.
3. Drop the response to trigger a retry.
4. Route the retry to v2.
5. Confirm both versions share key scoping and dedup contracts.
6. Verify v2 reads records created by v1 and vice versa.
7. Execute route rollback and replay the identical request.
8. Verify side-effect count stays at one.

### Lab E — Queue Redelivery

1. Publish an `OrderCreated` event with a fixed event ID.
2. Let the consumer execute side effects and commit its inbox record.
3. Simulate a lost ACK.
4. Broker redelivers the same event.
5. Consumer recognizes the processed event.
6. Verify inventory/notifications are not applied twice.
7. Test consumer v1/v2 handling the same event schema mid-rollout.

### Lab F — Payload Conflict and TTL

1. Send key `K-200` with amount 100000.
2. Re-send `K-200` with amount 120000.
3. Confirm API returns conflict per contract with zero extra charges.
4. Send a new operation with key `K-201`; confirm it executes as an independent intent.
5. Test retries before and after TTL expiry.
6. Verify cleanup never deletes unreconciled `UNKNOWN` or `IN_PROGRESS` records.

### Lab Log

| Scenario | Attempts | Expected Business Effects | Version Path | Outcome |
| --- | ---: | ---: | --- | --- |
| Sequential duplicate | 2 | 1 | v1 → v1 | Replay |
| Concurrent duplicate | 20 | 1 | v1 | Single owner |
| Timeout after commit | 2 | 1 | v1 → v1 | Same resource ID |
| Cross-version retry | 2+ | 1 | v1 → v2 | Shared dedupe |
| Queue redelivery | 2 | 1 | worker v1/v2 | Inbox dedupe |
| Same key, new payload | 2 | 1 or 0 new | v2 | Conflict |
| New key, new intent | 1 | 1 new intent | v2 | Independent operation |

Log operation IDs, key references, attempt counts, release versions, database rows, provider references, event IDs, and timestamps. Never store credentials or raw payment data in logs.

## 19. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Minting a new idempotency key per retry | Server treats each attempt as new work | Generate key once per business intent |
| Using trace IDs as idempotency keys | Retries mint new traces and bypass dedupe | Separate correlation IDs from operation keys |
| Testing only sequential requests | Misses race conditions | Test concurrently with barriers |
| Non-atomic check-then-insert | Two requests both run side effects | Atomic claims, unique constraints, and transactions |
| Deduplicating only at API layer | Workers/providers still double-execute | Enforce idempotency at every boundary |
| Deleting keys on timeout | Retries create duplicate charges/orders | Hold `UNKNOWN` and reconcile |
| TTL shorter than retry/replay windows | Duplicates occur after record expiry | Match retention to retry policies |
| Separate dedup stores per version | Cross-version retries bypass idempotency | Share store or consistency contracts |
| Embedding version in idempotency key | Same operation hashes differently during rollout | Keep keys version-stable |
| Processing same key with differing payload | One intent executes two semantics | Fingerprint and reject conflicts |
| ACKing messages before committing state | Messages lost on consumer crash | Commit state/inbox before ACK |
| Publishing events without outbox IDs | Retries publish duplicate events | Transactional outbox and event IDs |
| Assuming HTTP 200 proves no duplicates | Downstream side effects may have repeated | Place test oracles at DB/provider/consumer |
| Skipping external provider reconciliation | Unknown whether charge ran | Store provider references and reconcile |
| Non-idempotent compensation | Refunds/cancellations duplicate too | Assign dedicated operation IDs to compensations |

## 20. Self-Check Questions

1. Why can duplicate requests occur even when a user submits only once?
2. Distinguish request ID, trace ID, and idempotency key.
3. Why is `POST` not inherently idempotent?
4. What dimensions should an idempotency key be scoped by?
5. Why must key claims be atomic prior to side effects?
6. When the same key arrives with a different payload, how should the system respond?
7. Why must post-commit timeouts be treated as `UNKNOWN` rather than `FAILED`?
8. How do you handle worker crashes while an operation is `IN_PROGRESS`?
9. Why is API-layer deduplication insufficient for payments, emails, and events?
10. Which parts of duplication do transactional outboxes and consumer inboxes solve?
11. Why should version numbers be excluded from idempotency keys?
12. How must dedup record TTL relate to retry/replay windows?
13. How do you verify only one side effect happened under 20 concurrent requests?
14. Which scenarios must be tested during multi-version rollouts?
15. Why should you avoid claiming system-wide "exactly-once" guarantees in distributed systems?

**Answer guide:** (1) timeouts, retries, redeliveries, double-clicks, or failovers; (2) request/trace identify transport attempts, idempotency keys identify business operations; (3) `POST` typically creates new resources or side effects on each call; (4) tenant/principal, operation scope, and key; (5) prevents two concurrent owners executing before side effects occur; (6) return conflict and execute zero new side effects; (7) external systems may have committed even though the response dropped; (8) leases/heartbeats and reconciliation before reclaiming; (9) every external boundary can retry independently; (10) outbox binds events to transactions, inbox deduplicates consumers; (11) cross-version retries must recognize the identical operation; (12) longer than every supported retry, redelivery, and manual replay window; (13) count business resources and provider side effects, not just responses; (14) v1→v2 retries, rollbacks, queue redeliveries, shared stores, and schema compatibility; (15) deliveries/replies can repeat, requiring idempotency and reconciliation at each boundary.

---

**Operational principle:** duplicate requests are normal in systems with retries and message redeliveries. Protect side effects using stable business operation IDs, atomic idempotency claims, replayable outcomes, and deduplication at every external boundary. Test concurrent requests, post-commit timeouts, redeliveries, and cross-version retries; declare safety only after business side-effect counts are verified where effects truly happen.
