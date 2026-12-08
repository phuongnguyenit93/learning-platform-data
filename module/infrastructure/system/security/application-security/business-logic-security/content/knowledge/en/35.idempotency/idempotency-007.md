# Idempotency Failure Handling

## 1. Why Is Failure Handling Central to Idempotency?

A refund API may have committed a transaction successfully while the connection drops before the client receives the response. If the client interprets the timeout as a failure and retries with a new key, the system may issue the refund a second time. Conversely, the server might persist an "in-progress" state, crash before performing the work, and leave the request stuck forever without a recovery mechanism.

Idempotency ensures that resubmissions of the same intent do not create extra business effects within the designed guarantee boundary. When failures happen, the system must determine what already occurred, what remains uncertain, and which next action preserves invariants.

In business logic security, typical invariants include:

- One payment or refund intent does not create two transactions.
- Total refunded amount does not exceed the refundable limit.
- Retries do not bypass approvals, valid states, or object-level authorization.
- Same key with different content cannot turn into a new command.
- Replaying responses does not leak data to someone whose access was revoked.
- The system never reports success without corresponding business evidence.

Attackers can intentionally drop connections, send concurrent requests, alter payloads, or wait for records to expire to exploit recovery branches. Failure handling must therefore be treated as part of business-logic defense, not merely exception catching.

## 2. Three Questions to Separate When a Request Fails

Before deciding on a retry, answer three questions independently:

1. **What did the client receive?** Success response, HTTP error, timeout, or connection drop?
2. **Did the business effect occur?** Unexecuted, committed, or indeterminate?
3. **Who is authorized to proceed?** The current request, the worker holding ownership, a recovery worker, or reconciliation staff?

The three answers do not always align. A client may receive HTTP 500 while the transaction committed, or receive HTTP 202 while the command was only durably accepted and not yet completed.

### 2.1. Classifying by Evidence of Effect

| Category | Required Evidence | Handling Direction |
|---|---|---|
| Confirmed no effect | Transaction rolled back and no external effect; or equivalent guarantee | Safe to re-execute after claiming ownership and re-checking preconditions |
| Deterministic outcome exists | Transaction committed, or receiver confirmed outcome with a stable identifier | Replay or reconstruct outcome; never re-execute the command |
| Indeterminate | Uncertain whether commit succeeded, lost provider response, worker unreachable | Look up and reconcile; never assume failure to send a new command |

HTTP codes and exception names are only input signals. A `SocketTimeoutException` does not prove a provider did not charge the card. A database disconnect during commit is likewise insufficient to conclude the transaction rolled back.

### 2.2. "Retryable" Must Specify What to Retry

Retrying could mean resending the request with the same key, polling status, rerunning an internal transaction, redelivering a message, or dispatching a provider command. Each action carries different risk.

For instance, resending the same request to an API with proper claim mechanics may safely replay the old outcome. Sending a new payment command with a new provider identifier, however, can create an extra transaction. Both API contracts and handler code must specify exactly which actions may be retried.

## 3. Request Identity Must Stay Stable Across Recovery

For consistent failure handling, at minimum identify:

```text
scope               = tenant + subject or business boundary + operation
idempotency_key     = identifier retained by client for the same intent
request_fingerprint = digest of content affecting command semantics
operation_id        = stable internal business ID for lookup/reconciliation
```

Scope must derive from authenticated context and server rules. Never let clients declare a tenant to pick which record to access.

Within the same scope and key:

- Matching fingerprint: handle according to the known state of the prior attempt.
- Different fingerprint: reject as conflict and preserve the original request.
- No record: execute only after atomically claiming ownership and checking business constraints.

Never change keys merely because of a timeout. A new key normally represents a new request at the API layer, not a mechanism to resume an old request.

At the same time, request-level keys do not replace business constraints. If two staff members submit the same refund intent with two different keys, require a server-verified intent ID and an appropriate unique constraint, such as `UNIQUE(tenant_id, refund_intent_id)`. Where partial refunds are permitted multiple times, do not arbitrarily enforce "at most one refund per order".

If an entire transaction containing the claim record rolls back, the system may retain no fingerprint trace of that attempt. Detecting payload swaps relies on a persisted record; if identity must be enforced across rolled-back attempts, persist the intent separately rather than assuming rolled-back rows remain.

## 4. Distinguishing Two Models for Proper Failure Handling

### 4.1. Record and Internal Effects in One Transaction

When all protected effects live in one database, use the flow:

```text
BEGIN
  INSERT claim record via unique constraint
  Validate and update business state
  Save outcome for replay
COMMIT
Send response
```

Before commit, failures aborting the transaction roll back both the record and business mutations. After commit, losing the response only leaves the client uninformed; the transaction itself stays durable.

In this model, the in-progress state typically lives inside the uncommitted transaction. Other requests may block on the unique constraint instead of reading a durably committed in-progress record. Never attach leases allowing another worker to take over while the first transaction might still commit.

### 4.2. Durable Acceptance Followed by Asynchronous Worker Execution

For long-running jobs or external effects:

```text
Transaction 1: save intent, processing ownership, or outbox; commit
Worker:        execute steps
Transaction 2: save outcome or transition to reconciliation
```

Worker failures do not automatically erase the acceptance record. The system must know who holds processing ownership, what may have occurred, and who is permitted to recover next.

The acceptance response may be `202 Accepted` with `operation_id`. Here the API's idempotency record replays the acceptance response, while execution outcomes reside on the separate operation resource. Never overload one "completed" field to mean both "acceptance response returned" and "refund succeeded".

## 5. Failure Matrix by Execution Point

| Failure Point | What Is Known | Required Behavior |
|---|---|---|
| Before authentication or shape validation | Execution ownership not granted | Reject; typically create no durable idempotency record |
| Before atomic claim | Execution not authorized | No effects; may retry with same key per contract |
| After claim, before commit in shared transaction | Neither record nor business state committed | Roll back both if transaction aborts |
| Connection lost during commit | Commit outcome may be uncertain | Query state and treat as indeterminate until evidence arrives |
| After commit, before sending response | Effect already exists | Replay committed outcome |
| During response serialization before commit | Likely uncommitted if structured properly | Roll back when replayable result cannot be built; avoid off-transaction effects |
| While writing response after commit | Socket write failure cannot roll back transaction | Keep outcome; retries will look up/replay |
| After external system accepted command, before ack saved | Out-of-DB effect indeterminate | Use stable ID to look up or deduplicated retry, then reconcile |
| Worker stops after acceptance committed | Record may remain in progress | Controlled recovery; never infer no effect from lost worker contact |

Apply this matrix according to the application's actual transaction boundaries. A Java annotation alone does not roll back outbound HTTP calls inside a method alongside the database.

## 6. Handling Common Failure Categories

### 6.1. Malformed, Unauthenticated, or Unauthorized Requests

Validate payload size, key format, schema, and authentication before consuming durable storage. This limits flooding storage with garbage keys.

Object-level authorization and read permissions must be checked before replaying sensitive data. Knowing a key does not prove permission to view a transaction.

If a user was authorized to refund initially but later lost read permissions, retries must not replay the full stored response solely because the fingerprint matches. Rejection behavior should also avoid unnecessarily revealing that another user's key or transaction exists.

Authorization checks and mutation preconditions must also guard against races, such as re-checking inside the transaction or using conditional updates. Checking permissions at request ingress is not always sufficient for jobs executed much later by a worker; define clear rules for durable delegation or execution-time re-authorization.

### 6.2. Deterministic Business Rejections

Example: a refund intent lacks required approval or requested amount exceeds limits. If no effect was produced and the server considers this the final outcome of the current intent, it may save a rejection result so retries with the same key receive the same outcome.

Publish the policy clearly: which errors are persisted, when keys become bound, and what clients must do once conditions change. Never silently mutate an old record from rejected to succeeded merely because a user retried with the same key after obtaining approval.

A new request after conditions change may require a new key and must still satisfy all business rules. Never let key rotation bypass limits, permissions, or approval history.

### 6.3. Infrastructure Failures with Confirmed Rollback

If the database confirms the transaction aborted and all effects resided inside that transaction, the whole transaction may be retried with explicit bounds. Every attempt must claim properly and re-verify current business state.

Errors like deadlocks or serialization failures may suit transaction retries, provided you know which effects belong to the transaction and the framework cleanly closed the failed transaction. Never continue issuing statements on a broken transaction as if it were still valid.

Never retry a whole method containing both database updates and external payment calls without corresponding deduplication guarantees. Database rollback does not undo outbound commands already dispatched.

### 6.4. Connection Drop During Commit

This scenario is frequently mishandled:

```text
Application sends COMMIT
Database may have committed
Connection drops before application receives acknowledgment
```

The application must not conclude "commit failed, so no transaction occurred". Query the authoritative store using a stable identifier to locate the outcome record and related business data.

If unable to query or distinguish a running transaction from a finished one, return an indeterminate status or retryable error for the same key. When retried through the same atomic claim mechanism, the new transaction must wait for or resolve against the old transaction; never take a branch that skips idempotency.

Reading from a lagging replica and seeing no record is insufficient to grant new execution ownership. Final decisions must rely on proper claim primitives and data constraints, never cache misses.

### 6.5. Lost Response After Success

This is the most direct scenario idempotency solves. The server holds a durable outcome, so retries only need to authenticate, match the request, verify read authorization, and replay per contract.

Never re-check "not yet refunded" and reject a valid replay: the initial successful execution changed that state itself. Separate current result-read authorization from preconditions for executing a new command.

If the stored outcome is missing or corrupted while business data proves the transaction succeeded, reconstruct from authoritative business records or route to reconciliation. Never re-execute just to produce a new response.

## 7. Designing Meaningful Recovery States

For asynchronous execution models, logical execution states such as the following can be used. This is an illustrative design, not mandatory state names for every system.

| State | Meaning | Permitted to Create New Effect Immediately? |
|---|---|---|
| `PROCESSING` | An owner is assigned; job has no final outcome yet | Only the authorized owner under concurrency and deduplication rules |
| `SUCCEEDED` | Evidence confirms the effect completed | No; return outcome or status only |
| `REJECTED` | Final rejection decision reached for this intent | Never automatically flip back to running on client retry |
| `RECONCILING` | Uncertain whether effect occurred or conflicting data exists | Never issue new commands before resolving safety preconditions |
| `RETRYABLE` | Evidence and policy permit retrying execution | Must claim ownership anew, check permissions, and verify invariants before running |

```mermaid
stateDiagram-v2
    [*] --> PROCESSING: accept and claim
    PROCESSING --> SUCCEEDED: confirm outcome
    PROCESSING --> REJECTED: final rejection
    PROCESSING --> RECONCILING: outcome indeterminate
    PROCESSING --> RETRYABLE: confirm no effect, allow retry
    RECONCILING --> SUCCEEDED: reconciliation finds success
    RECONCILING --> REJECTED: confirm final rejection
    RECONCILING --> RETRYABLE: sufficient evidence to re-execute
    RETRYABLE --> PROCESSING: atomic claim
```

In a concrete design, rejections before acceptance might create no record at all. An external transaction still pending is also neither `SUCCEEDED` nor `REJECTED`; it requires continued monitoring or reconciliation.

Never collapse failures into one generic `FAILED` state and let workers retry whenever they see it. Failures can be business rejections, confirmed rollbacks, or indeterminate outcomes; the three do not share the same next action.

### 7.1. State Transitions Must Be Conditional

Result updates should check record identity, current state, and ownership. Conceptual example for a schema with leases and execution generations:

```sql
UPDATE operation_execution
SET state = 'SUCCEEDED',
    result_reference = :result_reference,
    completed_at = :completed_at
WHERE operation_id = :operation_id
  AND state = 'PROCESSING'
  AND owner_token = :owner_token
  AND generation = :generation;
```

Always check the affected row count. Zero updated rows may mean the worker lost ownership or the task already transitioned. Never overwrite terminal states with a late-arriving result without reconciliation.

For provider callbacks or webhooks, verify authenticity, match business identifiers, and deduplicate. A stale message must never move `SUCCEEDED` back to "in progress" merely because message arrival order differed from emission order.

## 8. Lease Expiration and Returning Old Workers

Suppose worker A claims a task, dispatches a payment command, and pauses. Its lease expires, so worker B claims the task. Later, A resumes.

Lease expiration only indicates the system no longer treats A as the active owner under the configured timeout. It neither proves A's command failed nor guarantees A's process stopped.

Recovery requires coordinating:

- Claim ownership atomically and increment the execution generation.
- Allow only workers presenting the current token/generation to update state in the coordination store.
- Guard effects at the destination with business constraints, enforced fencing, or stable deduplication keys.
- Reconcile before proceeding if the previous attempt might have produced an effect.

Fencing tokens work only when the component receiving the mutation actually checks the token. Blocking A from updating a status table does not automatically stop A from calling an external API again.

If a record is deleted and recreated with the same key, a stale worker might mistakenly update the new generation. Update conditions must therefore rely on stable record or operation identifiers and matching generations, not solely on client-sent key strings.

## 9. External Effects: Timeouts Require Reconciliation

### 9.1. Keeping Receiver Identifiers Stable

Suppose an internal refund command has `operation_id = refund-op-42`. When calling the provider, the server can use a key stably derived from that operation per the receiver's contract:

```text
Client key:             client-request-91
Internal operation_id:  refund-op-42
Provider request key:   refund-op-42
```

Transport retries retain the same provider request key and meaningful payload. Never generate a fresh provider UUID per HTTP attempt.

Understand how the receiver scopes keys across accounts and operations, how long it retains keys, what it returns on same-key payload mismatches, and how to query after timeouts. The receiver's deduplication window may be shorter than internal retention.

### 9.2. Procedure When Confirmation Is Lost

1. Mark or retain the task in a durable monitoring/reconciliation state.
2. Query using an identifier supported by the receiver and correlate reliably with the internal operation.
3. If already succeeded, record that outcome; never send another command.
4. If still processing, continue polling under rate limits.
5. If finally rejected with no possibility of delayed effect, apply the appropriate terminal or retry policy.
6. If evidence remains insufficient, keep the indeterminate state and escalate to operations once thresholds are exceeded.

A "not found" response does not always prove the command never executed: lookup data may lag, the old request may still be in flight, or it may sit in a queue. Permit a fresh execution only when the receiver's contract and prior state justify a safe conclusion; if the receiver supports deduplication, resending with the same identifier is often safer than issuing a new command.

### 9.3. How Much Do Outbox and Inbox Solve?

A transactional outbox writes business changes and message-publishing intent in the same transaction. If the process dies after commit, a worker can still find and publish the message. However, the worker may publish and crash before marking it sent, causing message redelivery.

An inbox or deduplication table at the consumer helps recognize already-processed messages. If the consumer's effects reside in its own database, bind inbox marking and business changes in the same transaction. If the consumer calls yet another external system, deduplication must be solved again at that boundary.

An outbox does not automatically turn every effect in a service chain into exactly-once. Each boundary must know how to identify commands, persist outcomes, and recover when acknowledgments are lost.

## 10. Reconciliation Decision Pseudocode

The pseudocode below illustrates recovery decisions for an external task. State-writing functions must apply appropriate ownership or version conditions; this snippet does not replace transaction design.

```java
void reconcile(Operation operation, RecoveryClaim claim) {
    if (operation.isTerminal()) {
        return;
    }

    ProviderObservation observation = provider.lookup(
        operation.stableProviderReference()
    );

    switch (observation.kind()) {
        case SUCCEEDED -> operations.confirmSuccessIfOwned(
            operation.id(), claim, observation.result()
        );

        case FINAL_REJECTION -> operations.confirmRejectionIfOwned(
            operation.id(), claim, observation.reason()
        );

        case CONFIRMED_NOT_EXECUTED -> {
            // Must still account for prior requests/workers continuing.
            recoveryPolicy.requireSafeToResume(operation, observation);
            operations.makeRetryableIfOwned(operation.id(), claim);
        }

        case PENDING, NOT_FOUND, UNAVAILABLE ->
            operations.scheduleAnotherReconciliationIfOwned(
                operation.id(), claim
            );
    }
}
```

`CONFIRMED_NOT_EXECUTED` is a strong conclusion backed by contract and evidence, not a euphemism for "lookup returned 404". Without that level of proof, the system should not synthesize such a conclusion.

Recovery procedures must check authorization per defined policy, business limits, and whether prior processing might still resume. Never let a reconciliation worker bypass approval requirements merely because the work is labeled a "technical retry".

## 11. Client Error Contract

Clients need to know whether an error means changing the request, waiting, retrying with the same key, or reading status. Responses should carry machine-readable error codes and safe correlation IDs when callers are authorized to receive them.

| Scenario | Example API Behavior | Client Action |
|---|---|---|
| Same key, different fingerprint | `409 Conflict`, code `IDEMPOTENCY_KEY_REUSED` | Fix key usage bug; do not repeat mismatched payload |
| Final outcome exists | Replay outcome per contract | Use outcome; do not issue another command |
| In progress | `202 Accepted` with status resource, or `409` with specific code per contract | Wait/poll or retry same key with backoff |
| Claim store unavailable | `503 Service Unavailable` | Retry same key within published limits |
| External outcome indeterminate | Return operation status if accepted, or temporary error with specific code | Poll or retry same key; never infer transaction failure |
| Insufficient current permissions | Authorization error matching disclosure policy | Do not replay sensitive data |

These are design options, not a single universal HTTP mapping for every API. Keep semantics consistent with any existing client contract.

Example interim response for an operation the caller is authorized to view:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /operations/refund-op-42
Retry-After: 3

{
  "operation_id": "refund-op-42",
  "state": "RECONCILING",
  "code": "RESULT_NOT_YET_CONFIRMED"
}
```

`Retry-After` guides when to retry, not a promise that the job will finish within that many seconds. Never return `202` as if durably accepted when the server failed to persist the intent and lacks guaranteed continuation.

Errors at gateways, proxies, or browsers can occur outside handlers. Clients must therefore not rely solely on whether a response carries an application error body to conclude whether an effect occurred.

## 12. Backoff, Retry Limits, and Storm Prevention

Retrying immediately upon timeouts amplifies lock waits, exhausts connection pools, and slows recovery of degraded systems.

A common strategy is capped exponential backoff with jitter:

```text
upper_bound(n) = min(max_delay, base_delay * 2^n)
delay(n)       = random(0, upper_bound(n))
```

Here `n` is the retry attempt count, and arithmetic must guard against overflow. Clients should respect server timing hints per contract while enforcing an overall timeout or deadline.

Limits should cap automatic retry counts, total elapsed time, concurrent requests per tenant/operation, and reconciliation budgets. An expired deadline does not mean the transaction failed; the job may still require tracking after the client stops waiting.

Avoid unintentional nested retries: a provider SDK retrying multiple times, a worker retrying multiple times, and an endpoint retrying the entire method can multiply outbound calls. Clarify which layer handles which failures and ensure all layers preserve deduplication identifiers.

Never sleep with an open database transaction while waiting for the next retry. Close the failed transaction, release resources, and schedule the next attempt per the chosen model.

## 13. TTL, Record Deletion, and Operational Support Actions

### 13.1. Never Delete Keys to "Unstick" Unknown Outcomes

Deleting a record undergoing reconciliation makes the next request look new. If the first attempt actually succeeded, this support action reopens the door to duplicate effects.

Operational tooling should provide meaningful, bounded actions: trigger reconciliation, record evidence-backed outcomes, resume per policy, or create a compensating command. Each action needs authorization checks, state preconditions, audit logging, and its own deduplication.

Never let operators flip `SUCCEEDED` directly back to `PROCESSING` to re-run without checking business data and external systems.

### 13.2. TTL Expiration Does Not Mean Intent Expiration

Once a record is deleted, the API may no longer recognize the old request. Critical intents need constraints in business data that outlive the key to protect essential rules.

Never auto-purge records with indeterminate outcomes solely because a fixed interval elapsed. To minimize sensitive data, retain minimal markers and reconciliation links per policy instead of erasing operation identity.

When a response body was purged while proof of success remains, replay from a valid snapshot, return authorized resource views, or report inability to replay in full. Never rerun business logic to regenerate the body.

### 13.3. Backups and Restores

Restoring a database to an earlier point can drop idempotency records while external provider transactions still exist. Reconcile using stable business identifiers before reopening retries for affected intents.

If idempotency records and business data live in separate stores with differing restore points, verify cross-store consistency. Never infer unexecuted solely from missing keys after a restore.

## 14. Compensating Commands Are Separate Business Operations

Suppose payment succeeded but fulfillment failed. Deciding to refund is a compensating command with its own permissions, approvals, limits, and identifier—not erasing the payment's succeeded state.

Compensating commands must reference the original transaction, prevent duplicate compensation, and store separate outcomes. If a compensation command also times out, apply the same effect-determination and reconciliation workflow to it.

A saga may have completed steps, indeterminate steps, and pending compensations. Never collapse everything into one "failed" flag and rerun the entire chain, or completed steps may execute twice.

## 15. Exploitable Failure Branches

| Behavior or Weakness | How Business Logic Is Subverted | Direct Mitigation |
|---|---|---|
| Client disconnects after sending command | Exploits server treating disconnect as cancellation | Tie decisions to commits/real effects, not sockets |
| Concurrent requests with same key | Exploits check-then-write race | Claim ownership via unique constraints or conditional writes |
| Change amount while keeping key | Exploits stale record to bypass content checks | Compare fingerprints and reject mismatches |
| Rotate keys for the same refund intent | Bypasses request-layer deduplication | Bind business intent and atomically verify total refunded limits |
| Wait for lease expiration to activate multiple workers | Causes old and new workers to both produce effects | Versioned ownership combined with effect-boundary deduplication |
| Submit someone else's key | Probes or reads unauthorized responses | Trusted scope and current authorization checks |
| Induce errors to leave stuck records | Fills storage and reconciliation queues | Quotas, input validation, concurrency caps, and backlog monitoring |
| Abuse key-deletion support tools | Turns old task into a fresh request | Conditional operational actions backed by evidence and audit |

These mitigations reinforce each other. A unique constraint on keys does not verify refund permissions, and proper permission checks do not by themselves stop race-induced double refunds.

## 16. Invariant-Driven Failure Testing

### 16.1. Concurrency Testing

Send multiple requests with the same scope, key, and fingerprint across independent connections. Depending on the contract, callers receive the final outcome or an in-progress status, yet committed business effects must remain exact.

Follow up with same key / different payload and different keys / same business intent. These two scenarios verify two separate protection layers: request identity and business rules.

### 16.2. Testing Transaction Failure Points

| Fault Injection Point | Assertion |
|---|---|
| After claim, before business update | No unintended effects exist; recovery follows model |
| After update, before saving response | In shared transactions, no partial commit occurs |
| After saving response, before commit | Rollback leaves no false success outcome |
| During commit, ack lost | Does not assume rollback; safely queries and re-claims |
| After commit, before sending response | Retry replays without executing again |

For indeterminate commit errors, build a scenario simulating genuinely lost commit acknowledgments or a contractually faithful mock. Throwing an exception before sending `COMMIT` only tests pre-commit rollback, not lost acknowledgments.

### 16.3. Testing Providers and Workers

Simulate provider acceptance with lost response, delayed lookups, transient "not found" lookups, same-key retries, and expired provider deduplication windows. Verify the system never invents a new key merely because lookup came back empty.

Pause worker A until its lease expires, let B take over, then resume A. Assert both coordination-store write guards and destination effect counts; merely showing A failed to update the coordination table does not prove safety.

### 16.4. Testing Authorization and Operations

Revoke read access between initial call and retry; change execution permissions while a task waits; try keys across tenants; run cleanup concurrently with retries; restore data from an older snapshot; trigger manual reconciliation twice.

Tests must confirm zero data leaks, no approval bypasses, and no extra effects even when support tools or workers fail.

### 16.5. Measuring Outcomes Where Effects Occur

Do not count only HTTP responses or idempotency records. Inspect ledger transaction counts, total refunded amounts, approval states, actual provider transaction counts, and reconciliation links.

A system may hold a single idempotency record yet have dispatched two external commands. Tests must catch that divergence.

## 17. Observability and Incident Runbooks

Useful signals include replay rates, fingerprint conflicts, claim-wait timeouts, indeterminate commit errors, operations in reconciliation, and age of unresolved operations. Combine with provider call counts, retry volumes, and completion latencies to pinpoint bottlenecks.

Never use keys, operation IDs, or user IDs as unbounded metric labels. In logs and traces, prefer internal IDs or protected digests; never log tokens, sensitive payment data, or full response bodies by default.

An incident runbook for stuck operations should proceed in order:

1. Identify scope, operation, and related attempts.
2. Check whether old transactions or workers could still be running.
3. Gather evidence from business records, outbox/inbox, and providers.
4. Decide to replay, confirm outcome, continue reconciliation, or grant conditional retry.
5. If committed business effects must be reversed, issue an authorized compensating command with its own identifier.
6. Audit the decision, supporting evidence, and actor or process.

When indeterminate operations surge, protect reconciliation capacity and throttle retry pressure. Reporting a temporary pending status while gathering evidence is acceptable; blindly reopening execution permissions can break financial invariants.

## 18. Self-Check Questions

1. For each error type, what evidence indicates no effect, finalized outcome, or indeterminate state?
2. If commit acknowledgment is lost, where does the system look up outcomes and how does it re-claim safely?
3. Which identifiers stay constant across a retry on the client, server, and provider?
4. When a stale worker resumes after losing its lease, what stops it from creating extra effects?
5. Which business rejections are persisted, and what must clients do to send a new intent?
6. If permissions change, under what rules may a retry view outcomes or continue execution?
7. After TTL expiration or backup restores, which business constraints still block duplicate effects?
8. Can operational tools inadvertently turn an indeterminate state into fresh execution permission?

Idempotency failure handling must preserve the distinction among unexecuted, completed, and indeterminate states. Decisions to retry, replay, reconcile, or compensate must rest on evidence of effects and execution ownership while continuously protecting business invariants across every recovery branch.
