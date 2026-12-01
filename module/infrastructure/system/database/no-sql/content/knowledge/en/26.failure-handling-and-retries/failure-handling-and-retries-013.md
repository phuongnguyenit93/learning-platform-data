# State Reconciliation When Outcomes Cannot Be Concluded Immediately

A write request to a NoSQL store may have **already committed**, **been rejected**, or **still be in progress** even when the client only sees a `TIMEOUT` error. If the server's response is lost on the network, concluding “the command failed” and sending a new request can cause duplicate orders, double inventory deductions, or double payment charges.

This is a core topic of **NoSQL Databases -> Distributed Failures and Retries**: **state reconciliation when outcomes cannot be concluded immediately** (*reconciliation of uncertain outcomes*).

Consider an example:

```text
10:00:00  Client sends command to reserve 1 item.
10:00:01  Database commits reservation.
10:00:02  Connection resets before response reaches client.
10:00:03  Client gets timeout and does not know the outcome.
```

At `10:00:03`, the system must not assume the command **was never executed**. All we know for certain is: **the client has not received a verifiable outcome**.

Proper handling typically requires:

1. **A stable identifier for the business intent** via an `operationId` or idempotency key.
2. **An authoritative source of record** showing whether the command committed, was rejected, or is pending.
3. **Explicitly modeled uncertain states** instead of forcing everything into success or failure.
4. **Bounded, crash-recoverable lookup, replay, or reconciliation workflows.**
5. **APIs and UIs that reflect actual confirmation levels**, never nudging users to issue a new command while the old outcome remains unresolved.
6. **Monitoring and fault-injection tests** proving zero duplicated business effects.

This lesson focuses on *how to verify the outcome of a business intent after a failure*, not merely how to reopen a database connection.

> Examples reference NoSQL products like MongoDB, DynamoDB, Cassandra/ScyllaDB, and Redis to illustrate semantic differences. Always verify exact capabilities, versions, drivers, topologies, read/write concerns, and consistency levels before implementing.

## 1. Why doesn't a timeout mean the operation failed?

Suppose a write operation executes across several steps:

```text
Client                      Database
  |                             |
  |------ Request op-42 ------> |
  |                             |  Validate
  |                             |  Write/commit
  |                             |  Replicate per policy
  |<----- Response success -----|
  |                             |
```

When the network is healthy, the client receives a success response. When no response arrives, several different scenarios produce the exact same symptom:

```text
Scenario A:
    Request never left the client.
    Server has no knowledge of the command.

Scenario B:
    Request reached the server.
    Validation or precondition failed.
    Response was lost.

Scenario C:
    Server committed successfully.
    Response was lost.

Scenario D:
    Server accepted command and enqueued it.
    Not yet business-committed when client timed out.

Scenario E:
    Leader/coordinator is changing roles.
    Commit decision requires recovery or lookup.
```

The client may only observe:

```text
java.net.SocketTimeoutException
```

That exception describes **I/O wait time**, not **the business outcome**.

### Distinguish two kinds of information

- **Actual state at the authoritative system:** whether data was applied, rejected, or still undecided.
- **Caller's state of knowledge:** does the caller hold enough evidence to conclude?

An operation can be **actually committed** while the caller remains in `UNKNOWN`. There is no contradiction between the two.

## 2. States that must be separated

A minimal model:

| State | Meaning | Safe to report success? |
| --- | --- | --- |
| `NEW` | Fresh intent, not yet sent or recorded | No |
| `PENDING` | Command accepted under a defined mechanism, business work unfinished | No |
| `APPLIED` | Evidence confirms the operation committed per contract | Yes |
| `REJECTED` | Evidence confirms the operation was rejected and not applied | No |
| `UNKNOWN` | Caller cannot conclude `APPLIED` or `REJECTED` | No |
| `NEEDS_REVIEW` | Automated reconciliation could not reach a safe conclusion | No |

**`UNKNOWN` is an epistemic state**, not necessarily a physical state stored inside the database. For example, the server may have stored `APPLIED`, while the client timed out and temporarily marks `UNKNOWN`.

### Do not confuse `PENDING` and `UNKNOWN`

`PENDING` means the server **recorded the command in a durable inbox/queue** and intends to process it.

`UNKNOWN` means **there is insufficient evidence** on whether the command was accepted or committed.

From a bare socket timeout alone, you cannot claim `PENDING` without evidence the system actually received and persisted the command.

## 3. Source state vs. observed state

A clearer model uses two axes:

```text
Source state (actual):
    NOT_SEEN | ACCEPTED | COMMITTED | REJECTED

Caller knowledge:
    CONFIRMED_APPLIED | CONFIRMED_REJECTED | UNKNOWN
```

Examples:

| Actual source state | What client observed | What client should represent |
| --- | --- | --- |
| `COMMITTED` | Received success ACK | `APPLIED` |
| `COMMITTED` | Response lost | `UNKNOWN`, then look up |
| `REJECTED` | Received explicit rejection | `REJECTED` |
| `REJECTED` | Response lost | `UNKNOWN`, then look up |
| `NOT_SEEN` | Connect failed provably prior to dispatch | May conclude unsent within proof scope |
| `ACCEPTED` | Received durable pending receipt | `PENDING` |
| Unclear | Deadline expired | `UNKNOWN` |

Client state must never flip to `REJECTED` solely because wait time ran out. **A deadline is the caller's wait bound, not proof the server rolled back.**

## 4. Business state diagram and reconciliation paths

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> PENDING: Durably accepted
    NEW --> APPLIED: Committed directly
    NEW --> REJECTED: Definitely rejected
    PENDING --> APPLIED: Processing succeeded
    PENDING --> REJECTED: Definitely failed
    NEW --> UNKNOWN: Result lost
    PENDING --> UNKNOWN: Lost contact / unverified
    UNKNOWN --> APPLIED: Found commit receipt
    UNKNOWN --> REJECTED: Evidence of rejection
    UNKNOWN --> PENDING: Found command still pending
    UNKNOWN --> NEEDS_REVIEW: Exhausted automated verification
    NEEDS_REVIEW --> APPLIED: Reconciled
    NEEDS_REVIEW --> REJECTED: Reconciled
```

This diagram **does not mean** a database-committed transaction can automatically flip backward to rejected. It describes **the workflow's observations and conclusions**.

A system may also include business states such as `REFUNDED`, `CANCELLED`, or `COMPENSATED`. Those are **new actions with their own history**, not erasures of the original committed transaction.

## 5. Classic scenario: order reservation times out after commit

Suppose only one unit remains:

```json
{
  "sku": "SKU-42",
  "available": 1,
  "version": 16
}
```

Client sends:

```json
{
  "operationId": "reserve-O-501-line-1",
  "orderId": "O-501",
  "sku": "SKU-42",
  "quantity": 1
}
```

Database executes:

```text
Check available >= 1.
Decrease available from 1 to 0.
Record operationId = reserve-O-501-line-1.
Commit.
```

Yet the HTTP response is lost:

```text
Client:
    TIMEOUT
```

If the client sends a new request:

```json
{
  "operationId": "reserve-O-501-line-1-retry-new-id",
  "orderId": "O-501",
  "sku": "SKU-42",
  "quantity": 1
}
```

The system may treat it as **a brand-new intent**, causing a duplicate reservation or a confusing rejection (“out of stock” even though this customer's own order already reserved the item).

The right approach is to **keep the same `operationId`** and query the committed result.

## 6. Why are idempotent operations essential?

An operation is **idempotent in business effect** if executing it multiple times with the same intent identity produces the exact same effect as executing it once.

Example:

```text
SET status = PAID
```

looks idempotent for that **field value**. Yet if each update also sends an email, increments revenue, or charges a card, the workflow as a whole is not idempotent.

Conversely:

```text
INCREMENT stock_reserved by 1
```

is not idempotent without deduplication.

A proper contract:

```text
operationId = "reserve-O-501-line-1"

First attempt:
    Apply effect, save receipt.

Subsequent attempts with same operationId:
    Return saved receipt.
    Never apply effect again.
```

**Idempotency protects business intent**, not just a single isolated database statement.

## 7. Operation identifiers must be stable and properly scoped

An `operationId` should be:

- Generated **before any side effect begins**.
- Stable across timeouts, UI refreshes, worker restarts, and retries.
- Unique within the protected business scope.
- Bound to the appropriate tenant, account, or aggregate.
- Free of unnecessary sensitive data.
- Propagated across APIs, queues, outboxes, payment gateways, and ledgers wherever possible.
- Retained long enough to cover the full replay lifecycle.
- Queryable even while backends reshard or fail over across regions.

Example:

```text
tenantId: T1
businessOperation: RESERVE_INVENTORY
operationId: 7df5c8d5-29d9-4d1f-bde2-7b9670ea0101
```

Never reuse a non-unique identifier like `orderId` if one order can legitimately undergo independent intents (reserve, release, amend quantity) without disambiguation.

### Payload fingerprinting

With the same `operationId`, what if the client sends a different payload?

```text
Attempt 1: reserve SKU-A quantity=1
Attempt 2: reserve SKU-B quantity=3
```

You must neither blindly return the old receipt nor apply the new payload. Compare a **normalized request fingerprint**:

```text
same operationId + same semantic payload
    -> return prior outcome

same operationId + different payload
    -> IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST
```

Normalize fields and schema versions so fingerprints remain consistent; avoid hashing raw JSON strings if field order or formatting can vary.

## 8. A minimal operation ledger record

Example:

```json
{
  "tenantId": "T1",
  "operationId": "reserve-O-501-line-1",
  "operationType": "RESERVE_INVENTORY",
  "requestFingerprint": "sha256:...",
  "businessId": "O-501",
  "status": "APPLIED",
  "result": {
    "reservationId": "RSV-901",
    "sku": "SKU-42",
    "quantity": 1
  },
  "committedRevision": 17,
  "createdAt": "2026-11-14T08:00:00Z",
  "updatedAt": "2026-11-14T08:00:01Z"
}
```

`createdAt`/`updatedAt` aid observability, **not global total ordering** across nodes with clock skew.

A production ledger often also tracks:

```text
ownerEpoch
attemptCount
leaseUntil
lastObservedError
nextReconcileAt
terminalReason
schemaVersion
sourceCommitToken
externalProviderReference
```

However, **do not turn the ledger into a hot collection** where every operation writes to one key. Choose partition keys by operation identity/tenant and real workload; if global uniqueness is needed, back it with an appropriate authority.

## 9. Atomicity between the ledger and the business effect

A classic bug:

```text
Step 1: decrement stock -> SUCCESS
Step 2: insert operation ledger -> TIMEOUT
```

If step 1 committed while step 2 was never recorded, the client cannot find `operationId` and may resend, deducting stock twice.

A critical invariant:

> **Whenever a business effect commits, there must be a reliable way to correlate that effect with its operation identifier.**

Options depending on the NoSQL store:

- Store **business state + operation marker inside one atomic document/item** when scope allows.
- Use **multi-item database transactions** where supported for that scope.
- Use a **conditional insert / unique operation record** as authority, paired with explicit state recovery/compensation.
- Use an **append-only ledger** as source of truth and derive projections from it.
- Use an **outbox/inbox** within the source transaction to coordinate external steps.

Two separate writes never become atomic simply because the same Java method invokes them back to back.

## 10. A single-aggregate reservation protocol

Suppose the inventory authority supports an atomic conditional operation on an aggregate holding stock and a bounded set of processed operation IDs:

```text
atomic reserve(operationId, sku, quantity):
    if ledger has operationId:
        if fingerprint same:
            return storedOutcome
        else:
            return KEY_REUSE_CONFLICT

    if available < quantity:
        record REJECTED outcome according to contract
        return OUT_OF_STOCK

    decrement available
    record operationId -> APPLIED receipt
    commit atomically
    return APPLIED receipt
```

Watch out for:

- `record REJECTED` can be terminal once the business condition was evaluated at the authority.
- If the business lets the user try again after restocking, a **new intent** must get a new `operationId`; never reuse the old ID to “wait until stock returns.”
- Aggregates must not grow without bound by keeping every operation marker inline forever.
- Moving markers to a different partition changes the atomicity boundary.
- External emails or payments still need outbox/idempotency outside the transaction.

This is a conceptual protocol, not a drop-in script for every engine.

## 11. “`GET operationId` returned nothing” does not prove non-commit

A reconciler queries the ledger and receives:

```text
NOT_FOUND
```

Possible causes:

1. The operation was never received.
2. The operation committed, yet the ledger has not replicated to the read replica.
3. The reader hit a stale cache or secondary.
4. The ledger record was skipped due to a non-atomic dual-write crash.
5. Lookup used the wrong tenant, generation, or partition key.
6. The marker expired due to TTL.
7. CDC streams or consumers are lagging.
8. A storage lookup error was mis-mapped to `NOT_FOUND`.
9. Shard/routing migration hit the wrong owner.

**Absence on an arbitrary read is not proof of non-commit.**

Only when an authority and protocol guarantee the operation **could not have committed and cannot commit later** is it safe to treat the same `operationId` as unexecuted.

## 12. Distinguish “not seen” from “undecided”

A status query should return semantically rich results:

```text
FOUND_APPLIED(receipt)
FOUND_REJECTED(reason)
FOUND_PENDING(jobId)
NOT_FOUND_AUTHORITATIVELY
UNKNOWN_QUERY_FAILED
UNKNOWN_STALE_READ
UNKNOWN_INFLIGHT
```

Even `NOT_FOUND_AUTHORITATIVELY` requires care: an attempt sent to a stale worker **might commit after the lookup** unless fencing or a single coordinating protocol prevents it.

Before retrying after an absent read, ensure one of:

- **Same-operation atomic deduplication:** retrying the same `operationId` guarantees at most one effect even if an old attempt commits earlier or later.
- **Fencing/cancellation protocol:** prove the earlier attempt can no longer commit past the check point before issuing a fresh write.

Never rely on “sleep 2 seconds then `GET` again” as mathematical proof against late commits.

## 13. Designing a status-aware API

Interaction example:

```http
POST /reservations
Idempotency-Key: reserve-O-501-line-1
Content-Type: application/json

{
  "orderId": "O-501",
  "sku": "SKU-42",
  "quantity": 1
}
```

If committed immediately:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "operationId": "reserve-O-501-line-1",
  "status": "APPLIED",
  "reservationId": "RSV-901"
}
```

If durably persisted without committing yet:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "operationId": "reserve-O-501-line-1",
  "status": "PENDING",
  "statusUrl": "/operations/reserve-O-501-line-1"
}
```

If the server cannot prove the outcome before the deadline:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{
  "operationId": "reserve-O-501-line-1",
  "status": "UNKNOWN",
  "code": "COMMIT_OUTCOME_UNKNOWN",
  "nextAction": "CHECK_OPERATION_STATUS"
}
```

**Illustrative HTTP example:** exact status codes must match your API contract. Never return `202` unless durable acceptance actually happened; never equate `503` with “definitely uncommitted.”

## 14. What should the lookup endpoint return?

```http
GET /operations/reserve-O-501-line-1
```

Response:

```json
{
  "operationId": "reserve-O-501-line-1",
  "status": "APPLIED",
  "result": {
    "reservationId": "RSV-901"
  },
  "final": true
}
```

Or:

```json
{
  "operationId": "reserve-O-501-line-1",
  "status": "PENDING",
  "final": false,
  "nextCheckAfterMs": 1000
}
```

Or:

```json
{
  "operationId": "reserve-O-501-line-1",
  "status": "UNKNOWN",
  "final": false,
  "message": "Unable to confirm outcome yet",
  "nextCheckAfterMs": 2000
}
```

When the lookup endpoint cannot reach the authority, it must return **lookup unavailable** rather than a fake `NOT_FOUND` or `REJECTED`.

### Minimum requirements

- Authorize tenant ownership; never leak another user's operations.
- Include version, commit token, or appropriate proof.
- Avoid stale HTTP caching when current status is needed.
- `APPLIED` must never regress to `UNKNOWN` or `PENDING` on subsequent authoritative reads.
- Define clear TTL, retention, and archival policies for operation history.
- Read with proper consistency rather than relying on eventual indexes to establish commit state.

## 15. A state machine for the reconciler

```mermaid
flowchart TD
    A[Operation needs reconciliation] --> B[Query operationId at authority]
    B --> C{What evidence exists?}
    C -->|Committed| D[Mark APPLIED + receipt]
    C -->|Rejected| E[Mark REJECTED + reason]
    C -->|Accepted, not terminal| F[Keep PENDING and monitor]
    C -->|Uncertain / read failure| G[Keep UNKNOWN]
    C -->|Authoritative absence| H{Atomic dedup or fencing?}
    H -->|No| G
    H -->|Yes| I[Retry same operationId per protocol]
    G --> J{Deadline/budget left?}
    J -->|Yes| K[Backoff + enqueue next reconcile]
    J -->|No| L[NEEDS_REVIEW / escalate]
    K --> B
    F --> K
    I --> B
```

Core rule: **the reconciler verifies existing state before creating new business effects**. It only retries a write when idempotency or a safe recovery protocol guarantees no duplication.

## 16. Never conflate retrying a request with reconciling an outcome

**Retrying a request** attempts to execute an action again (or resend the same command).

**Reconciling an outcome** determines whether the prior attempt already succeeded.

They work together yet must stay distinct:

| Action | Core question | Risk |
| --- | --- | --- |
| Retry write | “Can we safely attempt again?” | Duplicate effects, stale payloads |
| Query operation status | “Where did the prior intent land?” | Stale reads, false `NOT_FOUND` |
| Replay outbox event | “Can missing projections/side effects catch up?” | Duplicate delivery |
| Retry transaction commit | “What happened to this exact commit?” | Must obey DB/SDK commit protocol |
| Rebuild projection | “Does derived view match source?” | Overwriting newer versions, resurrecting deletes |
| Manual review | “Do evidence sources contradict?” | Slow human process, requires audit |

When databases/SDKs offer **retryable writes or commit retry semantics**, prefer built-in protocols instead of rolling ad-hoc retry loops that drop session or transaction identity.

## 17. Bounded reconciliation cadence

A stable reconciler must never tight-loop poll:

```text
UNKNOWN
 -> query status
 -> still unknown
 -> query status immediately
 -> query status immediately...
```

That hammers the database or network right when it is degraded.

A structured policy:

```yaml
reconcile:
  initialDelayMs: 250
  maxDelayMs: 30000
  maxAutomatedAgeMinutes: 60
  exponentialBackoff: true
  jitter: full
  maxConcurrentPerTenant: 20
  maxConcurrentGlobal: 200
  manualReviewOnConflictingEvidence: true
```

Numbers are illustrative only, not universal defaults.

**Max automated age** differs from **operation retention**. Reaching 60 minutes of automated polling does not prove failure; the case moves to `NEEDS_REVIEW` with retained evidence for follow-up.

## 18. Backoff and deadlines must not alter the conclusion

If an operation lingers unresolved:

```text
T0: attempt commit.
T1: timeout.
T2..Tn: status lookups stay unavailable.
Tn: reconcile budget exhausted.
```

The right transition is:

```text
UNKNOWN -> NEEDS_REVIEW
```

not:

```text
UNKNOWN -> REJECTED
```

unless authoritative evidence proves rejection or non-application.

In domains with hard-to-reverse side effects (payments, ticketing, access grants), **preserving an unresolved status** is inconvenient yet far more honest and safer than returning a false negative.

## 19. Asynchronous reconciliation via queues

Conceptual architecture:

```text
[API service]
    |
    | write with operationId
    v
[Authoritative NoSQL]
    |
    | timeout / unknown at caller
    v
[Reconciliation queue]
    |
    v
[Reconciler worker]
    |
    | lookup operationId / ledger
    v
[Decision + status]
    |
    +--> [Notify UI / webhook]
    +--> [Needs-review queue]
```

Crucial question: **when the API times out, was enqueueing reconciliation itself persisted durably?**

If enqueueing can also fail, operations may vanish unverified. Robust designs pair:

- A durable inbox/queue, or **a scannable job record**.
- At-least-once yet idempotent workers.
- Leases/fencing across concurrent workers.
- Recovery sweeps scanning overdue `UNKNOWN` records.
- Dead-letter / manual review queues when proof is missing.
- Metrics on unresolved operations.

**A queue does not turn `UNKNOWN` into `PENDING`** if there is still no evidence the authority ever accepted the business intent; the queue merely tracks **the reconciliation task**.

## 20. Reconcilers must tolerate duplicate execution

Multiple workers may pick up:

```text
reconcile(operationId=op-42)
```

Or one worker finishes and crashes right before ACKing the queue:

```text
Worker A:
    looks up result, writes APPLIED.
    crashes before queue ACK.

Queue:
    redelivers to Worker B.
```

If reconciliation only **updates status from authoritative evidence**, re-running it is naturally idempotent.

If the reconciler is allowed to **re-invoke a side effect**, it must reuse the exact same `operationId` with authority-level deduplication. Never treat queue redelivery as license to mint a new `operationId`.

### Conditional state transitions

```text
UPDATE operation
SET status = APPLIED
WHERE operationId = op-42
  AND status IN (UNKNOWN, PENDING, NEEDS_REVIEW)
  AND sourceReceipt = verifiedReceipt
```

This is pseudo-SQL, not valid syntax for every NoSQL engine. Add version/epoch checks and rules for conflicting observations across workers. Never overwrite terminal `APPLIED` with `REJECTED` due to a stale read.

## 21. Leases and fencing when a worker stalls

Worker A acquires the task:

```text
leaseOwner = A
leaseEpoch = 21
leaseUntil = T
```

Worker A pauses for GC or network stall. Its lease expires; Worker B takes over at `leaseEpoch=22`. If A wakes up and writes unconditionally, it overwrites B's newer decision.

Enforce:

- Leases to reduce redundant work.
- Monotonic **fencing tokens/epochs** at the authority to reject stale workers.
- Atomic compare-and-set on status and version.
- Every side effect tagged with an idempotent `operationId`.
- Checkpoints persisted after protocol steps complete.
- Never trust A's local clock to decide whether it still owns the lease.

Leases alone fail to protect data unless the destination store validates the token/condition on write.

## 22. The boundary between committed and acknowledged

Common lifecycle markers:

```text
RECEIVED:
    Server read bytes / parsed request.

ACCEPTED:
    Server recorded command into workflow per contract.

APPLIED_LOCAL:
    One node wrote the state.

REPLICATED:
    Replicas ACKed per policy.

COMMITTED:
    Transaction/consensus/authority finalized it.

CLIENT_ACKNOWLEDGED:
    Caller actually received the response.
```

Exact ordering and names vary by engine.

In distributed NoSQL, a write **ACKed by one node** does not share the durability or visibility guarantees of a **quorum-committed** write. Reconcile against the **exact durability level promised by the API**:

- `APPLIED_LOCAL` does not substitute for `BUSINESS_CONFIRMED`.
- Persisting an outbox event does not prove a payment provider charged the card.
- Whether a primary write survives failover depends on replication policy.
- Transactions with unknown commit outcomes require engine-specific commit recovery protocols.

## 23. Evidence sources ordered by trustworthiness

No single hierarchy fits every stack, yet a typical authority ranking looks like:

1. **Commit record or receipt in the authoritative transaction store or ledger.**
2. **Authority `operationId` lookup API** at appropriate consistency.
3. **Business state + unique idempotency marker** committed in the same atomic scope.
4. **Verified logs, CDC, or outboxes** within confirmed retention bounds.
5. **Replicas, read models, or search indexes** once proven caught up.
6. **Application logs, metrics, and traces** for correlation and investigation.
7. **UI caches, emails, and push notifications**—usually insufficient proof of commit.

The key is not “source #1 always wins,” but **defining which source owns truth for each operation domain**.

For instance, the payment gateway owns truth for `chargeId`, while the order DB owns order workflow state. A confirmation email might have been sent erroneously and is not an authoritative ledger.

## 24. Receipts must bind to the exact operation

Sample receipt:

```json
{
  "operationId": "pay-O-501-1",
  "providerChargeId": "CH-781",
  "merchantId": "M-22",
  "orderId": "O-501",
  "amountMinor": 149900,
  "currency": "VND",
  "status": "SUCCEEDED"
}
```

When reconciling, verify:

- Does `operationId` match, or only `orderId`?
- Do merchant, tenant, and account match?
- Do amount and currency match the original request?
- Is the provider status final success or merely accepted/authorized?
- Did a refund, reversal, or chargeback occur afterward?
- Was the latest status read from a lagging replica?
- Are there two provider charge IDs tied to one intent?

Matching solely on **amount** or **nearby timestamp** does not prove identity.

## 25. Payment example: preventing a second charge

Timeline:

```text
T0: Client calls Pay(order O-501, operationId=pay-O-501-1).
T1: Payment provider processes and charges successfully.
T2: Provider response is lost.
T3: Application times out.
T4: UI does not know whether customer was charged.
```

Mistake:

```text
UI:
    "Payment failed. Please click Pay again."

Client:
    generates operationId=pay-O-501-2.
```

If the provider treats that as a fresh charge, the customer gets billed twice.

Better flow:

1. API returns `UNKNOWN` or `VERIFYING`.
2. UI shows “Verifying payment result.”
3. Backend queries gateway by idempotency key / provider reference.
4. If `SUCCEEDED`, store the receipt and advance the order state.
5. If provably `FAILED`, show a definitive failure notice.
6. If the gateway is temporarily unreachable, stay `UNKNOWN` with bounded reconciliation retries.
7. If two charges are ever detected, initiate audited financial refund workflows—never delete history.

**Reconciliation must rely on proof of the charge itself**, not merely the local order record.

## 26. Inventory example: never blindly “re-reserve”

Initially:

```text
available(SKU-42) = 1
```

A reservation applies, yet the response drops. Subsequent lookup fails.

To uphold:

```text
available >= 0
one effective reservation per order line
```

never do:

```text
if timeout:
    decrement stock again
```

Instead:

- Conditional reservation keyed by stable `operationId`.
- Unique reservation record bound to business identity.
- Ledger storing source revision/receipt.
- Authoritative operation lookup.
- Show `PENDING`/`VERIFYING` while unresolved.
- If the customer cancels during reconciliation, issue an **explicit idempotent release/cancel workflow**.
- If stock now reads zero, never assume the prior operation was `REJECTED`—it may have been the very reservation that claimed the last unit.

## 27. Money transfer example: never infer from one balance

Command:

```text
Transfer T-101:
    A -= 100000
    B += 100000
```

Client times out, then reads:

```text
A.balance dropped by 100000.
B.balance has not increased yet.
```

That observation alone is inconclusive:

- B's read path might be stale.
- The source might write to a ledger and update B asynchronously via projections.
- The workflow might be an intermediate saga step.
- The transaction might have committed while one view lags.
- Or the application genuinely lacked atomicity.

Inspect:

```text
transactionId/operationId
ledger entries
commit receipt
projection lag
external bank/provider state if applicable
```

Never “self-heal” a supposedly incomplete transfer by speculatively crediting B—if the original transaction actually completed, you create money out of thin air.

## 28. Distinguish transaction retry vs. business operation retry

**Transaction retry** re-runs an internal database transaction body per SDK/DB support to resolve transient conflicts.

**Business operation retry** repeats a whole intent that may include:

```text
Database update
Payment provider call
Email
Kafka publish
HTTP callback
```

Never assume transaction retries protect **emails, payments, or webhooks**. Any external side effect inside a transaction callback can execute twice if the SDK retries the transaction.

Separate cleanly:

```text
DB transaction:
    update domain state
    append outbox event

After commit:
    outbox processor
    -> idempotent external side effect
```

Reconciling transaction outcome and reconciling external side effects are **two separate steps**.

## 29. Outbox recovers post-commit publish failures

Race condition:

```text
T1: Order commits.
T2: Service crashes before publishing OrderPaid event.
```

Without publishing, search, notifications, and analytics miss the paid order.

With a **transactional outbox**:

```text
Atomic source transaction:
    order.status = PAID
    outbox += OrderPaid(eventId, orderId, revision)

Outbox worker:
    publish event
    mark/advance progress after confirm
```

Because order and outbox commit atomically, crashes after commit never lose the event.

However, the outbox worker can still double-publish if a crash occurs between broker confirm and checkpoint advance. Consumers need idempotency/dedup by `eventId` and revision.

**Outboxes solve post-commit event emission**, not confirmation that a payment gateway charged or an email delivered.

## 30. Inboxes let the system durably accept commands before execution

An **inbox** records:

```text
operationId
payloadFingerprint
receivedAt
status = ACCEPTED
```

and workers process asynchronously.

Once the **inbox receipt commits**, the API can return `202 PENDING`. Clients can poll by ID knowing the command will not evaporate under the durability contract.

Keep clear boundaries:

- Inbox `ACCEPTED` does not mean business `APPLIED`.
- Workers may reject the command later on business rules.
- Commands may expire into `EXPIRED/REJECTED`.
- Workers can duplicate delivery and need idempotency.
- Queues/inboxes can saturate and require admission control.
- Without durable persistence, never claim durable acceptance.

Reconciliation shifts from “hunting whether an ephemeral write ever ran” to “tracking durable command state,” cutting uncertainty once acceptance is proven.

## 31. Sagas and intermediate uncertainty

Cross-service workflow:

```text
Order service:
    create order.

Inventory service:
    reserve stock.

Payment service:
    charge.

Shipping service:
    create shipment.
```

Never model a saga strictly as:

```text
SUCCESS / FAILURE
```

Because each step can enter an **unknown outcome**:

```text
RESERVE_REQUESTED
RESERVE_UNKNOWN
RESERVED
PAYMENT_REQUESTED
PAYMENT_UNKNOWN
PAID
SHIPMENT_PENDING
```

If payment is `PAYMENT_UNKNOWN`, prematurely running compensation like **release stock** can give away inventory before knowing whether the customer was already charged. Order and policy for compensation must reflect domain risk.

### Reconcile vs. compensate

- **Reconcile:** verify what actually happened.
- **Compensate:** perform a new business action to offset confirmed effects.

Compensation is not a physical transaction rollback. A refund is a **brand-new transaction** with its own ID and audit trail.

## 32. State transitions must be conditional

Real state machine transitions:

```text
NEW
  -> ACCEPTED
  -> APPLIED
        \-> REFUND_REQUESTED
             \-> REFUNDED
```

Or:

```text
NEW
  -> ACCEPTED
  -> REJECTED
```

A reconciler must never perform:

```text
APPLIED -> REJECTED
```

merely because a stale replica read returned `NOT_FOUND`. Reversing a committed operation requires an explicit new state/command like `CANCELLED` or `REFUNDED` per policy.

Use CAS / conditional writes:

```text
compare currentVersion
compare currentStatus
compare leaseEpoch
apply transition if legal
increment version
```

**Transition functions** must enforce invariants, not merely accept arbitrary enum values.

## 33. What if two evidence sources contradict each other?

Example:

```text
Payment gateway:
    charge CH-781 = SUCCEEDED.

Application ledger:
    operation pay-O-501-1 = REJECTED.
```

Never resolve this with `max(timestamp)` or blindly letting the latest message win.

Possible causes:

- `REJECTED` was recorded prematurely before learning the gateway committed.
- Gateway returned data for a different payment.
- Duplicate `operationId`.
- Ledger read hit a stale replica.
- Provider is `AUTHORIZED`, not `CAPTURED`.
- Events/webhooks arrived out of order.
- Application DB transaction aborted while provider charge succeeded.

Procedure:

1. Preserve all receipts and evidence.
2. Verify identity, amount, currency, and tenant/provider.
3. Query the authoritative source for each domain.
4. Distinguish source state from projection lag.
5. Without an unambiguous resolution rule, route to `NEEDS_REVIEW`.
6. Never erase history or overwrite terminal state blindly.
7. Execute approved compensation/adjustments if required.

**Conflicting evidence is a data or workflow incident**, not a routine transient exception.

## 34. Reconciliation does not replace transactional consistency

Suppose an app keeps two collections/tables:

```text
stock_by_sku
reservation_by_order
```

If the service updates both without a transaction or coordination protocol:

```text
T1: Decrement stock succeeds.
T2: Crash before inserting reservation.
```

Reconciliation can spot drift and repair it later, yet **cannot turn past non-atomic writes into an atomic transaction**.

Two choices exist:

- Place the atomic invariant inside a single authoritative boundary.
- Or, if eventual workflows are accepted, expose intermediate states and compensations while never emitting false confirmations.

Treat reconciliation as an operational safety net—**never an excuse for a broken commit protocol on strict invariants**.

## 35. MongoDB: retryable writes and unknown transaction commits

Depending on topology, driver, and version, MongoDB provides **retryable writes** and **multi-document transactions**. Distinguish:

- Pre-dispatch errors.
- Errors inside a transaction body that drivers label transient.
- Errors at commit leaving commit outcome unknown to the client.
- Differences across read concerns, write concerns, and read preferences.

Two common error labels:

```text
TransientTransactionError
UnknownTransactionCommitResult
```

Conceptual meaning:

- **`TransientTransactionError`:** certain errors warrant re-executing the transaction per driver protocol (depending on failure point and driver).
- **`UnknownTransactionCommitResult`:** the caller does not know whether commit succeeded; use MongoDB driver commit-retry/recovery semantics—never start a brand-new business transaction blindly on exception.

### Separate transaction callbacks from external side effects

Anti-pattern:

```javascript
await session.withTransaction(async () => {
  await orders.updateOne(..., { session });
  await paymentGateway.charge(...); // External side effect outside DB
});
```

Drivers may re-run the transaction callback automatically. Calling an external provider inside it without idempotency can double-charge.

Prefer:

```text
Inside transaction:
    update orders
    insert outbox event

Outside transaction:
    outbox processor calls provider with stable operationId
    reconcile provider outcome
```

Follow exact version docs for transaction APIs, error labels, and commit semantics; never assume MongoDB retryable writes cover full application workflows.

## 36. MongoDB: operation receipt pattern inside a transaction

Node.js pseudocode:

```javascript
async function reserveWithReceipt(session, command) {
  const existing = await db.collection("operations").findOne(
    {
      tenantId: command.tenantId,
      operationId: command.operationId
    },
    { session }
  );

  if (existing) {
    assertSameFingerprint(existing, command);
    return existing.result;
  }

  // Must have properly scoped unique index and isolation protocol.
  const updated = await db.collection("inventory").updateOne(
    {
      tenantId: command.tenantId,
      sku: command.sku,
      available: { $gte: command.quantity }
    },
    {
      $inc: { available: -command.quantity, version: 1 }
    },
    { session }
  );

  const outcome = updated.modifiedCount === 1
    ? { status: "APPLIED" }
    : { status: "REJECTED", reason: "OUT_OF_STOCK" };

  await db.collection("operations").insertOne(
    {
      tenantId: command.tenantId,
      operationId: command.operationId,
      fingerprint: command.fingerprint,
      result: outcome
    },
    { session }
  );

  return outcome;
}
```

This is **core logic inside a valid transaction session**, not a complete program or transaction wrapper. Requirements:

- Topology supports multi-document transactions.
- Commit genuinely succeeds before API reports `APPLIED`.
- Unique index and write-conflict exceptions are handled properly.
- `outcome` is never returned as final if commit remains uncertain.
- Post-commit-timeout retries obey protocol and `operationId`.
- External side effects never execute inside a retryable callback.

## 37. DynamoDB: conditions, transaction tokens, and authoritative lookups

DynamoDB provides APIs including:

```text
PutItem / UpdateItem with ConditionExpression
TransactWriteItems
TransactGetItems
GetItem with matching read consistency
```

Single-item operations carrying stock and markers can use conditional updates where domain and item limits fit. Multi-item invariants use `TransactWriteItems` within supported limits.

DynamoDB supports idempotency tokens (`ClientRequestToken`) for certain transaction APIs within a **specific documented window and rules**; those tokens **do not replace lifetime application deduplication**. Persist business operation records matching your workflow lifetime.

### Never use a GSI to prove non-commit

**Global Secondary Indexes** update asynchronously. Missing an operation in a GSI right after a write **never proves the base item was not written**.

Query the **base table / transaction authority** with appropriate read consistency. With Global Tables / multi-region replication, account for replication lag and consistency contracts—absence in another region does not prove the origin region failed to commit.

### Example scenario

```text
1. TransactWriteItems sent with client token T.
2. Server commits.
3. Client loses response.
4. Retry per token/SDK semantics within valid window.
5. Inspect operation record / transaction result.
```

Never generate a fresh token for the same intent to re-run a debit/stock write while the prior outcome is unknown.

## 38. Cassandra and ScyllaDB: LWT timeouts can still require reconciliation

Cassandra/ScyllaDB support conditional CQL operations in supported scopes:

```sql
UPDATE inventory_by_sku
SET available = ?, version = ?
WHERE tenant_id = ?
  AND sku = ?
IF version = ?;
```

Returning:

```text
[applied] = false
```

means **the condition failed to apply** per protocol; inspect current state and business rules.

However, receiving:

```text
WRITE_TIMEOUT
```

after dispatch does not guarantee the LWT never applied. The coordinator may have progressed partway or committed without the client observing the response.

Safeguards:

- Keep operation identity within the same aggregate/partition where feasible.
- Use conditional compare-and-set matching true engine semantics.
- Read authoritative state/operation markers at compatible consistency levels.
- Never drop `QUORUM` to `ONE` solely to force an ACK.
- Never assume CQL batches give arbitrary cross-partition serializable transactions.
- Never treat an eventual replica as definitive proof of absence.
- Respect timestamp, TTL, and tombstone rules during reconciliation.

**LWTs guard single-partition conditions within supported scope; multi-table workflows still need explicit coordination protocols.**

## 39. Redis: atomic scripts alone do not prevent post-timeout retries

Example:

```text
Client -> INCRBY inventory_reserved 1
Redis -> incremented
Client -> times out before seeing reply
Client -> sends INCRBY again
```

`INCRBY` is atomic per execution, yet **not idempotent across repeated invocations**.

A Lua script can check a marker and mutate state atomically within valid key/slot scope:

```lua
-- KEYS[1] = counter
-- KEYS[2] = dedup marker for operationId
-- ARGV[1] = delta, ARGV[2] = marker TTL (seconds)

local old = redis.call("GET", KEYS[2])
if old then
  return { "DUPLICATE", old }
end

local delta = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])

if not delta or delta <= 0 or not ttl or ttl <= 0 then
  return { "REJECTED", "INVALID_ARGUMENTS" }
end

local value = redis.call("INCRBY", KEYS[1], delta)
redis.call("SET", KEYS[2], tostring(value), "EX", ttl)

return { "APPLIED", tostring(value) }
```

Notes:

- In Redis Cluster, all `KEYS` in the script must satisfy hash-slot constraints.
- Marker TTL must outlive the full retry/replay window.
- Scripts do not guarantee durability across node crashes/failovers; check persistence and replication settings.
- If Redis is purely a cache, never treat a cache marker as the authoritative financial ledger.
- When **exactly-once financial semantics** are required, use a durable authoritative ledger stronger than a standalone cache script.

## 40. Reconciling data across read models and CDC

A system may commit to the source while dashboards or search lag behind:

```text
Authoritative orders:
    O-501.status = PAID, revision = 18.

Search index:
    O-501.status = PENDING, revision = 17.
```

That is **projection lag**, not proof payment failed.

Reconciliation should:

1. Read authority per contract.
2. Identify source revision/generation.
3. Inspect projection version.
4. Replay/repair using conditional apply.
5. Update projection only if source state is newer.
6. Prevent a revision-17 event from overwriting revision 18.
7. Handle deletes and tombstones properly.
8. Monitor CDC retention and event gaps.
9. Track convergence time and freshness.

**Reconciling operation outcomes** and **reconciling derived projections** are related yet distinct problems. Never treat search indexes as sole proof for payment or reservation commits.

## 41. Comparing total row counts is never enough

Suppose:

```text
Source orders:     10,000,000 rows.
Projection orders: 10,000,000 rows.
```

Matching totals can still hide missing order `O-501` offset by extra order `O-999`, or mismatched statuses on the same keys.

Reconcile by:

```text
Key set
Tenant/identity
Generation/revision
Canonical content hash
Deletion markers
Business invariants
```

For payments, reconcile **operation IDs, provider charge IDs, amounts/currencies, and ledger entries**—not merely order counts.

## 42. Late events and reconciliation must never overwrite newer versions

Timeline:

```text
T0: Source operation revision 10 = ACCEPTED.
T1: Source operation revision 11 = APPLIED.
T2: Projection receives event rev11.
T3: Event rev10 arrives late.
```

Applying rev10 unconditionally rolls status backward from `APPLIED` to `ACCEPTED`.

Rule for **state snapshot events**:

```text
apply if:
    incoming.generation is valid
    incoming.revision > stored.revision
    transition is legal
```

For **delta events**, detect revision gaps; skipping rev10 when rev11 missed rev10's delta can corrupt state. A single “highest version wins” rule does not fit every event model.

### Never infer ordering from client timestamps

Client and regional clocks drift. Use authority-assigned sequences, terms, revisions, or causal metadata where ordering matters.

## 43. Operation marker TTL is a safety constraint

Example:

```text
Operation marker TTL: 1 hour.
Message queue retention: 7 days.
Client retries can arrive after 2 days.
```

A message replayed after 2 days finds no marker and executes the old command a second time.

Account for:

- Caller retry windows.
- Queue, DLQ, and replay job retention.
- Webhook redelivery schedules.
- Domain operation uniqueness spans.
- Archival and historical lookup bounds.
- Legal retention, privacy, and security policies.
- Non-repeatable side effect classes.

**Design deduplication TTL alongside the full workflow**, never shrink it arbitrarily just to save storage.

If markers must stay valid long-term while hot storage grows, combine compact ledgers/archives, unique business constraints, or tiered checks—ensuring archives remain authoritative enough to block late replays.

## 44. Deletion and entity recreation complicate reconciliation

An order ID might be reused due to a bug or specific business policy:

```text
Generation 3:
    O-501 revision 20 = DELETED.

Generation 4:
    O-501 revision 1 = ACTIVE.
```

Comparing only `revision` makes deleted generation 3 look “newer” than active generation 4.

Track:

```text
(entityId, generation, revision)
```

or equivalent commit tokens. Deletion markers must carry enough metadata so late events or retries never resurrect old records.

Nor does `NOT_FOUND` from the source prove the entity never existed; distinguish never-created, deleted, tenant-filtered, stale read, and lookup error.

## 45. Never rely solely on timestamps as proof

Example:

```text
Region A:
    operationId=op42 committed at local time 10:00:03

Region B:
    response log says 09:59:59
```

Host clocks drift; sorting logs by local wall-clock time fabricates impossible timelines.

Combine:

- Request/operation IDs.
- Provider transaction IDs.
- DB commit sequence, term, LSN, or `clusterTime` where exposed.
- Parent-child trace relationships.
- Explicit happens-before signals.
- Server/client timestamps annotated with clock uncertainty.
- Log source identity and reliability.

**Reconciliation requires causal and commit evidence**, not merely picking the row with the largest `updatedAt`.

## 46. Reconciliation outcome types

| Conclusion | Minimum condition | Next action |
| --- | --- | --- |
| `APPLIED` | Receipt/ledger proves commit | Return result; emit any missing events idempotently |
| `REJECTED` | Authority proves rejected without commit | Return reason; never re-apply same intent |
| `PENDING` | Durable non-terminal acceptance exists | Keep monitoring / allow protocol cancel |
| `UNKNOWN` | Insufficient evidence | Continue bounded verification |
| `NEEDS_REVIEW` | Automated budget spent or evidence conflicts | Escalate with full audit |
| `COMPENSATED` | A compensating action completed | Retain both original and compensation history |

Never surface `REJECTED` in the UI as “never happened” if a side effect executed and was later compensated. Businesses need an **audit trail**.

## 47. User experience when outcomes are uncertain

What users see matters:

**Avoid:**

```text
Payment failed. Please try paying again right now.
```

after a post-commit timeout.

**Prefer:**

```text
We are verifying your payment result.
Please do not start a new payment for this order.
You can track status using your transaction reference.
```

Once proven:

```text
Payment succeeded.
```

or:

```text
Transaction confirmed as not executed.
You may try again using the instructions below.
```

Never leave users stuck in `UNKNOWN` indefinitely without dispute/support escalation and clear SLA windows. **Reconciliation is part of the product UX**, not merely a hidden backend cron.

## 48. Preventing duplicate actions from the same user

While the UI shows “processing,” users hit reload or click again.

Frontends can:

- Retain `operationId` per session/order workflow per policy.
- Disable creating a new payment attempt while `UNKNOWN`.
- Poll status instead of sending a fresh charge.
- Display verified status and receipts.
- Surface correlation IDs for support.

Yet **never trust only the frontend**: tabs close, users switch devices, or callers hit APIs directly. Backends must enforce uniqueness and idempotency.

Example rule:

```text
UNIQUE active payment intent per (tenantId, orderId, paymentAttemptSequence)
```

paired with explicit rules defining when a new attempt is permitted and who confirms the prior attempt ended.

## 49. Retry budgets and avoiding reconciliation storms

If 10,000 operations time out together during a network partition, polling every 100 ms generates:

\[
10,000 \times 10 = 100,000
\]

status queries/second—hammering an already degraded system.

Enforce:

- Exponential backoff + jitter.
- Global and per-tenant concurrency caps.
- Rate limits toward authorities.
- Priority queues for payment/inventory-critical ops.
- Circuit breakers on unhealthy status providers.
- Bounded queues with DLQ/manual review.
- Separate deadlines for user HTTP requests vs. reconciliation lifecycles.
- Webhooks/callbacks where reliable, backed by periodic audits.

**Reconciliation must never prolong an outage.**

## 50. Reconcile count does not equal verification accuracy

A worker polling a **stale read replica** 1,000 times still misses a commit on the primary.

Measure:

```text
Authoritative read vs eventual read
Replication lag
Commit receipt validity
Event stream retention
Operation status source completeness
```

When the authority is unreachable, “reading harder” adds zero certainty. Keeping `UNKNOWN` and backing off is the right response.

## 51. Java design: strongly typed outcomes

Java 17+ `sealed interface` avoiding lossy `boolean` flags:

```java
public sealed interface OperationOutcome
        permits Applied, Rejected, Pending, Unknown, NeedsReview {
}

public record Applied(
        String operationId,
        String receiptId) implements OperationOutcome {
}

public record Rejected(
        String operationId,
        String reason) implements OperationOutcome {
}

public record Pending(
        String operationId,
        String statusUrl) implements OperationOutcome {
}

public record Unknown(
        String operationId,
        String reason) implements OperationOutcome {
}

public record NeedsReview(
        String operationId,
        String caseId) implements OperationOutcome {
}
```

Records map cleanly to API responses or domain events.

**Why avoid `boolean success`?** On `false`, callers cannot tell definitive rejection from unknown outcome—yet those demand opposite retry policies.

## 52. Java: authority and repository contracts

Illustrative interfaces:

```java
public interface OperationRepository {
    OperationRecord readAuthoritative(
            String tenantId, String operationId);

    boolean transitionIfVersion(
            String tenantId,
            String operationId,
            long expectedVersion,
            OperationState target,
            String verifiedReceipt);
}

public interface ProviderGateway {
    ProviderStatus lookupByIdempotencyKey(
            String tenantId, String operationId);
}

public interface ReconcileQueue {
    void schedule(String tenantId,
                  String operationId,
                  long notBeforeEpochMillis);
}
```

This is an **interface design**, omitting implementations. `readAuthoritative` must follow source-of-truth read semantics and distinguish `UNKNOWN_UNAVAILABLE` errors rather than overloading `null` for both absence and I/O failures.

Crucially, `transitionIfVersion` must block workers from overwriting `APPLIED` with `REJECTED` on weak evidence.

## 53. Java: reconciliation worker pseudocode

```java
public ReconcileDecision reconcile(ReconcileTask task) {
    OperationRecord record;

    try {
        record = operations.readAuthoritative(
            task.tenantId(), task.operationId()
        );
    } catch (AuthorityUnavailableException ex) {
        return ReconcileDecision.retryLater(
            "AUTHORITY_UNAVAILABLE"
        );
    }

    if (record != null && record.isTerminal()) {
        return ReconcileDecision.completed(
            record.outcome()
        );
    }

    ProviderStatus provider;
    try {
        provider = gateway.lookupByIdempotencyKey(
            task.tenantId(), task.operationId()
        );
    } catch (ProviderUnavailableException ex) {
        return ReconcileDecision.retryLater(
            "PROVIDER_UNAVAILABLE"
        );
    }

    if (provider.isVerifiedSuccess()) {
        return persistIfAllowed(
            task, record, OperationState.APPLIED,
            provider.receiptId()
        );
    }

    if (provider.isVerifiedFinalRejection()) {
        return persistIfAllowed(
            task, record, OperationState.REJECTED,
            provider.receiptId()
        );
    }

    if (provider.isStillProcessing()) {
        return ReconcileDecision.retryLater("PENDING");
    }

    return ReconcileDecision.manualReview(
        "NO_CONCLUSIVE_EVIDENCE"
    );
}
```

This is domain-level pseudocode; `operations`, `gateway`, `persistIfAllowed`, and supporting types are omitted.

Implementation requirements:

- Never convert `null` automatically into “provably never applied.”
- `persistIfAllowed` must enforce CAS/versions and verify evidence and transitions.
- When a provider owns payment truth while the local DB owns order state, keep each authority's decision scope separate.
- If an earlier attempt could still commit late, enforce fencing/idempotency before starting a new attempt.
- Workers need retry budgets and durable scheduling.
- Never log payment secrets, tokens, or sensitive payloads.

## 54. Idempotency records require matching read/write consistency

Storing idempotency markers in an eventual replica creates this risk:

```text
Region A:
    operationId op-42 committed.

Region B:
    replication lag.
    GET op-42 -> NOT_FOUND.
```

If Region B accepts a retry with the same `operationId` and applies the effect again, duplicates or conflicting writes happen.

Mitigations:

- Single writer/authority per operation key.
- Consensus / strong conditional writes on the operation record.
- Deterministic routing sending retries to the same authority.
- Cross-region protocols with proper conflict handling.
- Never promise global uniqueness atop infrastructure providing only eventual uniqueness.

An `operations` table does not grant automatic idempotency if its **consistency model cannot enforce uniqueness across the retry scope**.

## 55. Reconciliation under network partitions

When two regions cannot reach each other:

```text
Region A:
    holds APPLIED receipt for op-42.

Region B:
    sees request timeout / UNKNOWN.
```

Region B cannot assume “op-42 never happened” merely because it sees no receipt.

Safe options depend on system design:

- **Wait/reroute** to the authority if a path exists.
- **Persist `UNKNOWN` and reconcile later.**
- **Return `PENDING`** only if the authority already accepted the command durably per contract.
- **Never re-issue non-idempotent side effects.**
- Upon healing, replay/repair and verify receipts.

This is where the **safety vs. availability trade-off** becomes concrete: non-idempotent operations must wait rather than risk duplicates, while mergeable/idempotent operations can proceed.

## 56. Leader elections and stale owners during reconciliation

After failover:

```text
Old leader: epoch 21.
New leader: epoch 22.
```

A lingering worker may still hold a connection or transaction stamped with epoch 21. Letting it commit past epoch 22 without fencing corrupts state.

Require:

- Protocol-managed authority versions/terms.
- Rejection of stale-epoch commits.
- Reconcilers reading from valid authorities.
- Defined recovery semantics for pre-failover in-flight operations.
- Conditional writes validating version/generation.
- Same-`operationId` retries only where safe.

**Not seeing an operation on the newly elected leader right after failover does not prove the old leader never ACKed/committed it**; inspect write concern, durability, and failover guarantees.

## 57. Understanding the true scope of “exactly-once”

Messaging delivery guarantees:

```text
At-most-once:
    May drop, no redelivery.

At-least-once:
    May redeliver, duplicates possible.

Exactly-once processing within a defined system boundary:
    Depends on protocol, transactions, and scope.
```

A distributed workflow spanning DB, queue, HTTP gateway, payment provider, and email **does not magically gain end-to-end exactly-once** because one broker advertises exactly-once.

Pragmatic strategy:

- **Stable `operationId`**.
- Bounded **at-least-once delivery**.
- **Idempotent atomic apply** at every authority.
- **Outbox/inbox** bridging transactions and messaging.
- **Reconciliation** for unknown outcomes.
- **Audits** across boundaries lacking shared atomic transactions.

You can achieve **effectively-once business outcomes within a defined scope** with proper protocols—just never claim guarantees wider than reality.

## 58. Uncertain states and preserving audit data

Whenever payment or operation status is uncertain, retain:

```text
operationId
tenantId
businessId
requestFingerprint
attempt timestamps
provider reference
last known provider state
source commit token (if available)
reconcile attempts
last error category
decision evidence
operator actions
```

Never store:

- Raw payment card numbers, credentials, or sensitive tokens.
- Excessive PII payloads.
- Connection secrets or cluster credentials.

Lock down audit logs with access controls, retention, and redaction policies. For manual resolutions, log **who decided, based on what evidence, and what follow-up action ran**.

## 59. A missed reconciliation caused by RAM-only jobs

Timeline:

```text
T0: Client times out.
T1: App spawns reconcile task in RAM.
T2: App process crashes.
T3: Task disappears.
T4: Operation stays UNKNOWN forever.
```

That is a durability gap in the reconciliation workflow.

Better design:

- Persist a durable job/inbox record before ACKing tracking.
- Run periodic scanners sweeping overdue `UNKNOWN`/`PENDING` rows.
- Use queue workers with at-least-once recovery.
- Keep reconcilers idempotent and checkpointed.
- Alert on records unchecked past SLA.
- Escalate unresolved cases.

Never rely solely on an in-memory `CompletableFuture` or request-bound background thread without durable state when crash recovery is required.

## 60. Reconciliation involves two distinct deadlines

**Request deadline:** how long a user waits for an HTTP reply (e.g., 2 seconds).

**Reconciliation lifecycle deadline:** how long automated verification runs before escalating to manual review (often far longer).

```text
HTTP request:
    2 seconds -> return UNKNOWN / PENDING appropriately.

Reconcile:
    after 1s, 3s, 7s, 15s...
    within a bounded window.

Escalation:
    once policy window expires,
    retain evidence and open case.
```

Neither hold HTTP connections open for 30 minutes waiting for settlement, nor abandon reconciliation the instant HTTP times out.

## 61. Formula for tracking reconciliation backlog

Let:

- \(\lambda\): arrival rate of cases needing reconciliation (cases/s).
- \(\mu\): terminal resolution rate of the reconciler (cases/s).

In a simple queueing model:

\[
\frac{dB}{dt} \approx \lambda - \mu
\]

where \(B\) is the backlog count.

If:

```text
New UNKNOWN cases:    300/s.
Resolved cases:       200/s.
```

backlog grows by roughly 100 cases/s while rates hold steady. Sustained imbalance swells queues and case ages.

Improve **safe resolution capacity**, not merely raw polling QPS—authorities may already be the bottleneck, where extra lookups prolong outages.

## 62. Metrics to monitor

```text
operation_unknown_total
operation_pending_total
operation_applied_total
operation_rejected_total
operation_needs_review_total

reconcile_jobs_created_total
reconcile_jobs_completed_total
reconcile_jobs_retried_total
reconcile_jobs_failed_total
reconcile_backlog
reconcile_oldest_case_age_seconds
reconcile_time_to_terminal_seconds
reconcile_attempts_per_operation

unknown_commit_outcomes_total
authoritative_status_lookup_failures_total
status_lookup_stale_observations_total
conflicting_evidence_cases_total
idempotency_key_reuse_conflicts_total
idempotency_duplicate_suppressed_total
duplicate_business_effects_total

provider_webhook_lag_seconds
outbox_pending_events
cdc_consumer_lag_seconds
manual_review_queue_size
```

These names are **observability templates**, not built-in metrics in any product.

### Metrics more revealing than “jobs succeeded”

- **Time to definitive outcome:** how fast users receive `APPLIED` or `REJECTED`?
- **Unknown age percentiles:** p50/p95/p99 duration spent in `UNKNOWN`.
- **Unresolved cases:** how many lacked evidence past the deadline?
- **Duplicate business effects:** were funds or stock processed twice?
- **Conflicting evidence:** do ledger, provider, and DB disagree?
- **Recovery coverage:** do scanners catch every non-terminal operation?

A worker reporting “100% exception-free runs” still fails the business if it keeps reading stale caches and never resolves outcomes.

## 63. Never use `operationId` as an unbounded metric label

Metrics like:

```text
reconcile_status{operationId="..."} 1
```

across millions of operations trigger high-cardinality explosions that overload monitoring systems.

Prefer low-cardinality dimensions:

```text
operation_type
error_class
status
tenant_tier
source_region
provider_type
age_bucket
```

Store specific `operationId` and `tenantId` values in **access-controlled logs, traces, and ledger records**, not per-ID time series.

## 64. A typical investigation timeline

```text
10:00:00.010 API receives operationId=op-42.
10:00:00.030 Database request dispatched.
10:00:00.080 Leader commits per protocol.
10:00:00.085 Response lost on network reset.
10:00:01.000 API returns UNKNOWN.
10:00:01.020 Reconcile job persisted.
10:00:03.000 Worker performs authoritative lookup.
10:00:03.025 Operation receipt APPLIED found.
10:00:03.050 State reconciled to APPLIED.
10:00:03.070 Client status query returns APPLIED.
```

Here, **no new mutating write occurred** at `10:00:03`; the worker simply confirmed what had already taken place.

In production investigations, substantiate timestamps from reliable logs, traces, and receipts while accounting for clock skew. This timeline is an idealized illustration.

## 65. Fault injection 1: response lost after commit

Test scenario:

1. Generate a fixed `operationId`.
2. Send command to the source authority.
3. Let the database commit succeed.
4. Use a proxy or test harness to drop the response.
5. Client observes timeout.
6. Reconciler looks up `operationId`.
7. Verify `APPLIED` with matching receipt.
8. Retry with the same `operationId` if the SDK/workflow triggers retries.
9. Confirm stock/ledger mutated **only once**.
10. Confirm UI never displays “definitive failure.”

**Expected:** `UNKNOWN` resolves to `APPLIED` with zero duplicated business effects.

## 66. Fault injection 2: request never reached source

1. Block dispatch before request bytes leave, provably within test harness bounds.
2. Caller receives connect/pool error.
3. Reconciliation lookup finds no operation.
4. Where protocol permits, resend **the same `operationId`**.
5. Verify the effect applies once.
6. Confirm no fresh `operationId` is generated.
7. If any stale/in-flight attempt existed, confirm dedup/fencing resolves races cleanly.

**Expected:** one business intent yields at most one effect even if the first attempt never reached the source.

## 67. Fault injection 3: two concurrent reconcilers

1. Enqueue two copies of the same `operationId`.
2. Workers A and B claim concurrently.
3. Both query the source.
4. One transitions state to `APPLIED`.
5. The second sees CAS failure or terminal state.
6. Confirm zero duplicate events, emails, or payments.
7. Crash Worker A before queue ACK.
8. Verify redelivery remains safe.

**Expected:** terminal state transition is idempotent with no duplicate downstream effects.

## 68. Fault injection 4: reading from a lagging replica

1. Operation commits at the authority.
2. Delay or block replication to read replicas.
3. Reconciler hits an eventual replica and observes `NOT_FOUND`.
4. Verify logic **does not** convert absence into definitive rejection.
5. Query via the authoritative path and locate the commit receipt.
6. Confirm transition to `APPLIED`.
7. Confirm no new side effect was issued.

**Expected:** replication lag is never mistaken for non-commit.

## 69. Fault injection 5: status recorded before business effect

Deliberately flawed design under test:

```text
Step 1: Record APPLIED.
Step 2: Update stock.
```

Inject crash between steps. Result:

```text
Ledger: APPLIED.
Stock: unchanged.
```

That is a **false success**. Without atomicity or a reservation state machine, a reconciler reading only the ledger assumes work succeeded.

The test must enforce:

- Atomic commit of both status and effect when contracted.
- Or intermediate `ACCEPTED`/`PENDING` transitioning to `APPLIED` only after proof of the effect.
- Recovery or compensation for multi-step workflows.
- Never returning final success before invariants hold.

## 70. Fault injection 6: out-of-order provider responses and webhooks

Timeline:

```text
T0: Charge request -> timeout.
T1: Webhook SUCCEEDED reaches application.
T2: Application reconciles APPLIED.
T3: Stale webhook PROCESSING arrives late.
```

Under naive last-event-wins, status regresses.

Enforce:

- Provider event IDs, versions, or sequences where available.
- Monotonic valid state transitions.
- Webhook idempotency.
- Authoritative lookups and audits on conflicting events.
- Never overwrite terminal `SUCCEEDED` with `PROCESSING` merely because a message arrived later.

**Arrival order is not necessarily business order.**

## 71. Fault injection 7: operation marker TTL expires

1. Create command and marker.
2. Let the operation commit.
3. Expire or purge the marker prematurely.
4. Replay the old message with the same `operationId`.
5. Observe whether the system executes the effect a second time.
6. Inspect ledger retention, unique business keys, and archival lookup paths.

Any duplicate proves retention or identity scoping fails to cover the replay window.

**This tests lifecycle safety**, not simply picking a bigger TTL number blindly.

## 72. Fault injection 8: network partition during reconciliation

```text
Region A holds receipt APPLIED.
Region B cannot reach A.
Worker B sees UNKNOWN.
```

Expected behavior:

- B must not record `REJECTED` from local absence.
- B must not issue a new charge or reservation.
- B backs off and escalates to manual review if prolonged.
- Once connectivity returns, B fetches the receipt.
- `APPLIED` is published per contract.
- B's read model may lag temporarily, then catches up via repair.

Always test **both safety and recovery time**, not just HTTP 200 counts.

## 73. Test matrix and expected criteria

| ID | Scenario | Required guarantee |
| --- | --- | --- |
| T01 | Response lost after commit | Ultimately resolves to `APPLIED` |
| T02 | Request never reached source | Safe retry with same ID |
| T03 | Two concurrent attempts with same ID | At most one business effect |
| T04 | Same ID, mismatched payload | Reuse conflict detected |
| T05 | Stale lookup returns `NOT_FOUND` | Never wrongly conclude `REJECTED` |
| T06 | Leader failover during commit | Unknown outcome recovered properly |
| T07 | Reconciler crashes after status write | Idempotent redelivery |
| T08 | Concurrent reconcilers on same job | CAS/fencing protects state |
| T09 | Duplicate provider webhooks | Zero double application |
| T10 | Out-of-order webhooks | Terminal state never regresses |
| T11 | Lost CDC event | Detected via gaps/rebuilds/reconciliation |
| T12 | Short marker TTL | Test verifies no double effects |
| T13 | Queue outage | Overdue ops still found by scanner |
| T14 | Authority unavailable | `UNKNOWN` preserved, bounded retries |
| T15 | Long-term unverifiable | `NEEDS_REVIEW` with audit |
| T16 | Business-rejected command | Never blindly retried |
| T17 | Entity deleted and recreated | Generation blocks stale replay |
| T18 | API/UX after timeout | Never prompts new payment creation |
| T19 | External non-DB side effects | Proper outbox/inbox/idempotency |
| T20 | Growing reconcile backlog | Alerts, rate limits, fairness |
| T21 | Cross-region failover | No reliance on stale local absence |
| T22 | Ledger vs. provider conflict | Manual review, no blind overwrites |
| T23 | Cross-shard transactions | Atomicity/commit outcomes per contract |
| T24 | Multi-layer retries | Total attempts stay within budget |

Not all tests belong in production. Use authorized staging and fault-injection harnesses with representative topology and audit logs.

## 74. Acceptance criteria for reconciliation

| ID | Criterion | Verification evidence |
| --- | --- | --- |
| AC-01 | Every critical intent carries stable `operationId` | API contract/integration tests |
| AC-02 | Same `operationId` never applies effect twice | Concurrent retry test |
| AC-03 | Same ID + different payload rejected | Fingerprint conflict test |
| AC-04 | Commit receipt recorded with required atomicity | Transaction/crash test |
| AC-05 | Post-dispatch timeout does not auto-flip to `REJECTED` | Response-drop test |
| AC-06 | Lookups distinguish not-found, unavailable, and stale | Source/read-mode test |
| AC-07 | Terminal states never regress | Out-of-order event test |
| AC-08 | Reconcile jobs are durable and crash-safe | Process restart test |
| AC-09 | Scanner sweeps overdue `UNKNOWN`/`PENDING` records | Recovery coverage test |
| AC-10 | Zero duplicate provider charges | Gateway/idempotency simulation |
| AC-11 | Reconciliation enforces bounded backoff/jitter | Load/partition test |
| AC-12 | Budget exhaustion escalates instead of faking failure | Lifecycle test |
| AC-13 | `NEEDS_REVIEW` creates tracked case, owner, and audit | Manual review drill |
| AC-14 | UI never advises double-payment while `UNKNOWN` | UX integration test |
| AC-15 | Source-projection lag does not corrupt outcome | Eventual read test |
| AC-16 | Commits spanning failover are accurately detected | Leader/term recovery test |
| AC-17 | Marker retention covers full replay window | Delayed retry test |
| AC-18 | Mismatches between source and provider are flagged | Ledger reconciliation test |
| AC-19 | Metrics track case age and time-to-terminal | Observability test |
| AC-20 | Operation status queries enforce tenant authorization | Authorization/tenant isolation test |

Tune exact thresholds, throughput, retention, and priorities to business risk, workload, and real database/provider capabilities.

## 75. Phased rollout plan

### Phase A – Define the contract

1. Inventory operations whose side effects must not duplicate.
2. Define `APPLIED`, `REJECTED`, `PENDING`, and `UNKNOWN`.
3. Designate the source of truth for each operation.
4. Define valid legal/business receipts.
5. Specify `operationId` and payload fingerprint semantics.
6. Align retry/replay windows with deduplication retention.

### Phase B – Storage design

7. Colocate operation records within atomic boundaries where feasible.
8. Select DB transactions or conditional writes matching scope.
9. Index direct lookups by `operationId`.
10. Specify read consistency for status queries.
11. Define idempotency for worker and webhook retries.
12. Plan for failovers, stale replicas, and marker TTLs.

### Phase C – Reconciliation workflow

13. Implement durable reconciliation jobs and recovery sweeps.
14. Enforce CAS, leases/epochs, and bounded concurrency.
15. Query source/provider before retrying external side effects.
16. Log decision evidence to the audit trail.
17. Retain `UNKNOWN` and back off when proof is incomplete.
18. Escalate overdue cases to `NEEDS_REVIEW`, never fake `REJECTED`.

### Phase D – APIs and observability

19. Expose clear `operationId` status responses.
20. Prevent UIs from triggering duplicate payments or reservations.
21. Monitor backlog, unknown age, time-to-terminal, and duplicate effects.
22. Alert on unreachable authorities, growing backlogs, and conflicting evidence.

### Phase E – Testing and operations

23. Inject post-commit response drops.
24. Test concurrent duplicate attempts.
25. Test worker/queue crashes, stale reads, failovers, and partitions.
26. Test out-of-order events, marker expiry, and manual reviews.
27. Document runbooks, ownership, and audit obligations.
28. Observe production metrics and tune budgets without sacrificing safety.

## 76. Incident runbook: surge of `UNKNOWN` outcomes

**Step 1 – Protect against duplicate effects.**

- Prevent retries with newly minted `operationId`s for the same intent.
- Preserve logs and operation records.
- Throttle caller and reconciler concurrency.
- Never silently weaken consistency guarantees.

**Step 2 – Classify the cause.**

- Are responses dropping between client -> API or API -> DB?
- Is a node crash, leader election, or network partition occurring?
- Is impact isolated to one AZ/Region or global?
- Is an external provider gateway unavailable?
- Are queues or CDC lagging or hitting retention limits?

**Step 3 – Identify evidence sources.**

- Operation ledgers / transaction receipts.
- Authoritative DB read paths.
- Provider status lookups by idempotency key.
- Outbox/CDC state if applicable.
- Audit logs and correlation IDs.

**Step 4 – Reconcile safely.**

- Resolve `APPLIED`, `REJECTED`, and `PENDING` strictly from clear proof.
- Retry side effects only under idempotent protocols.
- Bound rates and apply backoff.
- Never overwrite terminal states from stale reads.
- Never delete unresolved operations just to “clear the queue.”

**Step 5 – Drain the backlog.**

- Prioritize payment, inventory, and permission cases by risk.
- Escalate conflicting evidence cases.
- Confirm zero duplicated effects.
- Issue compensations with distinct operation IDs when warranted.
- Communicate verified final outcomes to users.

**Step 6 – Postmortem.**

- Why were responses dropped?
- Why were durable receipts/statuses missing?
- Which layers amplified retries?
- Did any records slip past recovery sweeps?
- Were marker TTLs and queue retention sufficient?
- Did time-to-terminal meet SLO?

## 77. Common misconceptions

**“Timeout means the database did not write.”** False; commits often complete before responses drop.

**“HTTP 500 always means the operation aborted.”** False; failures can occur post-commit during response serialization.

**“Absent from GSI/search means uncommitted at the source.”** False; read projections lag.

**“Not finding `operationId` on a replica proves the operation never ran.”** False; reads may be stale, misrouted, or hit expired markers.

**“Retrying the exact same payload is always safe.”** False; identical payloads still duplicate non-idempotent increments or charges.

**“Generating a fresh UUID per retry avoids collisions.”** Quite the opposite—it tricks the backend into executing a new operation.

**“Passing an idempotency key in the HTTP header is enough.”** False; deduplication markers and business effects need atomic or crash-safe coordination.

**“Wrapping DB updates in a transaction prevents double emails or double charges.”** False; external side effects live outside the DB transaction.

**“An outbox guarantees events publish only once.”** Outboxes require consumer idempotency because relay retries can redeliver.

**“PENDING means payment succeeded.”** `PENDING` only means the workflow has not terminated yet per contract.

**“Once `UNKNOWN` passes the deadline, mark it FAILED.”** Waiting out a deadline never proves failure.

**“Re-running a reconcile worker is inherently dangerous.”** Well-designed reconcilers are idempotent; danger comes from issuing un-deduplicated side effects.

**“Zero duplicate charges on dashboards proves none happened.”** Dashboards lag; check ledgers and provider records.

**“Largest timestamp always wins.”** Clock skew and lack of causal order make raw timestamps unreliable.

**“Reading current entity state tells you who changed it.”** Multiple writers can land on the same state; operation receipts establish provenance.

**“Compensation rolls back history as if nothing happened.”** Compensation is a brand-new audited business action.

**“Polling faster resolves outcomes sooner.”** Aggressive polling can overwhelm the authority and delay recovery.

**“If two sources disagree, pick whichever updated more recently.”** Verify authority, identity, and resolve conflicts explicitly.

**“Exactly-once messaging protects all downstream side effects.”** Only the boundaries actually governed by that protocol receive protection.

## 78. Practice 1: post-reservation timeout

Given:

```text
Source inventory:
    available=1 at version 7.

Command:
    operationId=op-reserve-1.
    quantity=1.

Attempt 1:
    sent.
    Client timeout.

Source after 2 seconds:
    available=0, version=8.

Operation ledger:
    op-reserve-1 = APPLIED, reservationId=R-1.
```

Questions:

1. May the client mint `op-reserve-2` to retry?
2. Which record proves the command actually applied?
3. Why is seeing `available=0` alone insufficient?
4. What should the status API return?
5. If confirmation email hasn't gone out, how should it be handled?

**Hint:** keep the original `operationId`; the ledger receipt proves application per contract; emit emails via outbox/idempotent consumers.

## 79. Practice 2: unknown transaction commit

Scenario:

```text
MongoDB multi-document transaction:
    update order status
    insert operation receipt

Client:
    commitTransaction -> network timeout
```

Tasks:

- Contrast retrying the transaction body vs. retrying commit.
- Explain why payment providers must not be called inside a retryable transaction callback.
- Design the authoritative lookup path for the operation receipt.
- If the authority is unreachable, what must the API return?
- If the transaction committed, what must status lookups report?

**Hint:** obey driver transaction/retry labels; never spawn a new business transaction on unknown commit outcome; keep `operationId` and verify the receipt.

## 80. Practice 3: lagging GSI

Scenario:

```text
DynamoDB base table:
    operation op-42 committed.

GSI:
    has not indexed op-42 yet.

Reconciler:
    queries GSI -> zero items.
```

Questions:

1. May it conclude `REJECTED`?
2. Which source must it query instead?
3. Why is `NOT_FOUND` not always definitive?
4. What if another region in a Global Table hasn't replicated the record yet?
5. How should status query retries be bounded?

**Hint:** query the authoritative base item/transaction path with matching consistency; never infer failure from eventual GSI absence.

## 81. Practice 4: duplicate webhooks

Gateway delivers:

```text
eventId=e101, chargeId=CH-781, status=SUCCEEDED
eventId=e101, chargeId=CH-781, status=SUCCEEDED
eventId=e100, chargeId=CH-781, status=PROCESSING
```

Tasks:

- Design deduplication by `eventId`.
- Ensure late `PROCESSING` cannot downgrade `SUCCEEDED`.
- Store provider references in the operation ledger.
- How should a subsequent valid `REFUNDED` event transition state?
- Why is `latest arrival wins` unsafe?

**Hint:** idempotency, versioned state machines, authoritative lookups, and distinct events for refunds.

## 82. Practice 5: non-atomic `operationId` marker

Broken design:

```text
Step 1: decrement stock.
Step 2: insert operationId marker.
```

A crash strikes between steps.

Tasks:

1. Describe all resulting states.
2. Why might a reconciler seeing `NOT_FOUND` on the marker draw the wrong conclusion?
3. Propose at least two designs protecting the invariant.
4. If the database forbids transactions across two partitions, how should layout or workflows change?
5. How would you fault-inject between the two steps?

**Hint:** co-located atomic updates, supported transactions, or ledger-first workflows with intermediate states and recovery; never treat an executed side effect as “never happened.”

## 83. Practice 6: reconciliation policy by business domain

Given three operations:

```text
A. User likes an article.
B. User reserves the last available seat.
C. User initiates a payment.
```

Specify:

| Criterion | Like | Last seat | Payment |
| --- | --- | --- | --- |
| Stable `operationId` needed? | Often helpful | Mandatory per contract | Mandatory per contract |
| Temporary `UNKNOWN` tolerable? | Possibly, UX-dependent | Must lock/reconcile | Strict reconciliation required |
| Duplicate effect acceptable? | Can design via set membership | No | No |
| Authority | Reaction record | Seat owner / unique guard | Payment provider / ledger |
| Retry | Idempotent set/add | Same ID + conditional commit only | Same ID / provider protocol only |
| UI | Pending reaction may show optimistically | Never show confirmed without receipt | Never report failed while unknown |

Also specify retention, time-to-terminal, manual review, and fault-injection test policies.

## 84. Template for specifying a reconciliation workflow

```yaml
operation:
  name: "reserve_inventory"
  sourceOfTruth: "authoritative inventory"
  idempotency:
    keyScope: "tenant + orderLine + attempt"
    requestFingerprintRequired: true
    dedupRetention: "align with replay window"
  states:
    - NEW
    - PENDING
    - APPLIED
    - REJECTED
    - UNKNOWN
    - NEEDS_REVIEW
  commitEvidence:
    - "transaction receipt"
    - "operation ledger"
  readConsistency:
    statusLookup: "authoritative"
  retry:
    writeRetryRequiresDedup: true
    backoff: "exponential jitter"
    boundedAttempts: true
  reconciliation:
    durableQueue: true
    periodicScanner: true
    concurrentWorkerFencing: true
    staleReadDoesNotProveAbsence: true
    conflictingEvidence: "manual review"
  api:
    statusEndpoint: "/operations/{operationId}"
    pendingDoesNotMeanCommitted: true
  metrics:
    - unknown_case_age
    - time_to_terminal
    - duplicate_business_effect
    - conflicting_evidence
```

This is a **requirements specification template**, not runnable configuration for a specific database.

## Conclusion

**State reconciliation when outcomes cannot be concluded immediately** is an essential capability for distributed NoSQL applications. When a request times out, a connection resets, or leadership changes, all the client truly knows is that **it never received a response**. The operation may have committed, been rejected, or remain pending. Thus, `UNKNOWN` must never be turned into `REJECTED`, and side-effecting intents must never be resent under fresh `operationId`s without protective protocols.

A reliable design combines **stable `operationId`s, payload fingerprints to catch misuse, authoritative ledgers/receipts, atomicity or crash recovery between markers and business effects, consistent status lookups, durable reconciliation queues, CAS/fencing for workers, bounded backoff, and manual review escalation**. Whether using MongoDB, DynamoDB, Cassandra/ScyllaDB, or Redis, ground your design in that product's exact transaction, conditional write, and retry semantics—never treating every timeout or `NOT_FOUND` as identical evidence.

Above all, separate **reconciling operation outcomes**, **reconciling read models/CDC**, and **compensating completed business steps**. They complement one another without being interchangeable. Success here does not mean “every request eventually returns 200”—it means **every business intent is traceable and resolved from evidence, side effects never duplicate, false successes or false failures are never announced, and unresolved cases follow a clear escalation path**.
