# Reconciling State After Timeouts and Indeterminate Outcomes

An integrated system sends a request to create an order, capture a payment, or update inventory and hits a **timeout**. The client does not receive a success response, yet that **does not prove the operation failed**. The server may have written the data, the payment gateway may have captured funds, or background work may still be running after the HTTP connection closed.

This is the **unknown outcome** problem. To handle it safely, the API needs a way to identify business intent, durably store state, look up results, reconcile against the source of truth, and decide whether to proceed. Simply seeing a timeout and sending a brand-new request risks duplicate orders, double charges, duplicate events, or corrupted reconciliation ledgers.

This lesson belongs to the **Reliability and Failure Handling** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. Following the goal of designing APIs as **communication contracts between systems**, we tie together request-response semantics, HTTP statuses, idempotency, data versioning, security, performance, and compatibility to build a reliable reconciliation workflow.

After this lesson, learners can:

- Distinguish *request timeout*, *business failure*, *processing*, and *unknown outcome*.
- Design transaction identifiers enabling lookups even when the initial creation response is lost.
- Identify sources of truth, polling policies, webhooks, and ordering of state persistence.
- Build state machines and reconciliation workflows that avoid falsely concluding "failed" or duplicating side effects.
- Handle 404, 409, 202, 5xx, and eventually consistent states per contract.
- Test timeouts before/after commit, crashes, duplicate webhooks, stale states, and manual reconciliation.

## 1. Timeout Does Not Equal Business Failure

Consider an app calling a payment API:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "checkout-482-attempt-1"

{
  "clientOperationId": "op_client_482_1",
  "orderId": "ord_482",
  "amountMinor": 450000,
  "currency": "VND"
}
```

The client waits 5 seconds and times out. At least four distinct realities can produce that exact symptom:

| What actually happened | Possible business state | All the client observes |
|---|---|---|
| Request never reached API server | Not accepted | Timeout/connection error |
| API accepted request yet has not called provider | Accepted, waiting | Timeout |
| Provider captured funds, yet reply lost in transit | **Paid** | Timeout |
| Provider received command yet responds slowly or still pending | **Processing / undetermined** | Timeout |

An HTTP `504 Gateway Timeout` can also occur when a proxy waits too long on upstream. `504` indicates an issue **in the gateway/proxy role**, not confirmation that the provider or database rolled back.

### Three Axes to Keep Separate

| Axis | Examples | Question |
|---|---|---|
| **Communication** | Connected, timed out, reset | Did the client receive a response? |
| **Execution progress** | Unreceived, queued, processing, completed | Which step has the system reached? |
| **Business outcome** | Succeeded, terminal failure, unknown | Was the order/charge/write actually committed? |

Never collapse all three axes into one boolean flag `success=false`. **Unknown outcome** must be its own state, because safe handling differs completely from **confirmed failure**.

## 2. Visualizing the Uncertainty Window on a Timeline

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant D as Database
  participant P as Payment Provider
  C->>A: POST /payments (key K, operation O)
  A->>D: Persist intent O
  D-->>A: Commit
  A->>P: Create payment (reference O)
  P-->>P: Capture funds successfully
  Note over P,A: Provider response delayed or lost
  Note over C,A: Client HTTP connection times out
  C--xA: Timeout (outcome unknown)
  A->>D: Record UNKNOWN / needs reconciliation
  C->>A: GET /payment-operations/by-client-id/O
  A-->>C: 200 status=unknown
  A->>P: Query transaction by reference O
  P-->>A: Transaction succeeded
  A->>D: Finalize SUCCEEDED and paymentId
  C->>A: GET /payment-operations/by-client-id/O
  A-->>C: 200 status=succeeded
```

The diagram shows one possible flow. The API does not always get a chance to write `UNKNOWN`: a process may crash before the final write. Therefore, **operation intent must be durably persisted before major side effects**, or business constraints must allow rediscovering the operation during recovery.

What matters is not how the HTTP request ended, but **which source of truth confirms whether the effect happened**.

## 3. Identifying the Source of Truth for Each Business Step

Reconciliation cannot start with a vague "check the logs." First know which system holds authority to confirm each effect's state.

Example order creation with payment and stock hold:

| Step | Authoritative source of truth | What to reconcile? |
|---|---|---|
| Create order | Internal orders table and transaction | Does an order exist for this client reference? |
| Hold inventory | Inventory service reservation record | How much was held, and is it still valid? |
| Capture funds | Payment provider or authoritative payment system ledger | Captured, declined, pending, or refunded? |
| Emit event | Outbox/event store, consumer deduplication state | Was the event published/processed? |
| Send email | Message provider and notification record | Accepted/sent or outcome unclear? |

Never conclude **"unpaid"** solely because the internal payment table lacks `succeeded`. If the provider received and processed the request, the source of truth must include **provider-side state** and a shared queryable reference.

Likewise, a log entry `"sendPayment started"` does not confirm capture; a timeout log does not prove the provider declined the transaction.

### 3.1. Technical Result and Business Result Can Differ

For example, `HTTP 200` from a provider may mean **a processing job was accepted**, not that funds were captured yet. Integrating clients must inspect **response schemas and business statuses**, never inferring purely from HTTP status.

Conversely, a `5xx` response can appear after the server committed the DB yet failed while building the response or logging. Thus **HTTP status is an observation of one exchange**, not a ledger replacing the source of truth.

## 4. Operation Identifiers Must Exist Before the Timeout

An API returning `paymentId` only inside the `201` response has a flaw: if that response is lost, the client lacks the ID needed to query the outcome. A more reliable design establishes a **stable reference before the very first send**.

Example:

```text
orderId            = ord_482
clientOperationId  = op_client_482_1
idempotencyKey     = checkout-482-attempt-1
serverOperationId  = op_7AD (may only be known after API records it)
providerReference  = payref_op_client_482_1
```

Concepts do not have to be identical:

| Identifier | Created by | Purpose | Notes |
|---|---|---|---|
| `requestId` | Gateway/server | Trace **a single HTTP call** | May change on every retry |
| `clientOperationId` | Client | Identify **one business intent** | Generated/saved before first call |
| `Idempotency-Key` | Client per API contract | Identify retries of the same intent | Has deduplication scope and TTL |
| `serverOperationId` | Server | Query job/transaction state inside the API | May not reach client if response is lost |
| `providerReference` | API or provider per contract | Look up side effects at external service | Must be passed/saved stably; may differ from HTTP key |
| `paymentId` | Payment system | Created payment resource | May not exist yet while state is unknown |

**Common mistake:** Using each HTTP attempt's `requestId` as the transaction ID. On retry, `requestId` changes, breaking the link back to the same intent.

### 4.1. Identifier Scoping and Security

An ID never grants permission to view data by itself. Lookup endpoints must verify identity, tenant, relationship to the order, and operation scope. The server must prevent two tenants using the same `clientOperationId` from colliding.

Enforce a unique constraint on the tuple:

```text
(
  authenticated_tenant_id,
  client_application_id,
  canonical_operation_type,
  client_operation_id
)
```

This is an illustrative model; actual scope may vary, yet must be published and enforced from **trusted identity**, never self-declared tenant headers.

## 5. Durably Registering Intent Before Side Effects

An endpoint can split into two phases:

1. **Intent intake:** validate, authenticate, authorize, save the operation record and outbox event in one DB transaction; only on successful commit does it count as durably accepted.
2. **Execution:** worker processes, updates progress, calls provider with stable reference, reconciles outcome, finalizes state.

```mermaid
flowchart TD
  A["POST with operation ID/key"] --> B["Auth, perms, validate, fingerprint"]
  B --> C{"Operation exists in scope?"}
  C -->|No| D["Transaction: create operation + outbox"]
  D --> E["Durable commit"]
  E --> F["202 Accepted + status URL, if still connected"]
  C -->|Yes, same fingerprint| G["Return recorded state/result"]
  C -->|Yes, different fingerprint| H["Reject mismatch"]
  E --> I["Worker claims job"]
  I --> J["Call provider with stable reference"]
  J --> K{"Outcome?"}
  K -->|Clear success| L["SUCCEEDED"]
  K -->|Clear final failure| M["FAILED_FINAL"]
  K -->|Timeout/unclear| N["UNKNOWN / RECONCILING"]
  N --> O["Query provider, webhook & ledger"]
  O --> K
```

**A durable operation record alone does not create provider-side exactly-once.** If a worker crashes after calling the provider and before writing the result, recovery still relies on reference lookup or provider-supported idempotency.

### 5.1. When Should You Not Split Into a Job?

For short local updates inside a single DB transaction, the server can complete synchronously and persist the idempotency result in the same transaction. If commit succeeded yet the response was lost, the client uses the same key to retrieve the result. Crucially, **the business write and result record must leave no unprotected gap**.

For operations calling multiple services, taking long, or crossing unreliable networks, durable operation/job models are far easier to observe and recover than holding HTTP connections open until every system finishes.

## 6. State Machine for Outcome Reconciliation

Never lump `processing`, `unknown`, and `failed` into one `error` state. An illustrative model:

| State | Meaning | Terminal? |
|---|---|---|
| `RECEIVED` | Intent recorded, execution not started | No |
| `QUEUED` | Waiting for processing resources | No |
| `PROCESSING` | Worker/provider currently executing | No |
| `UNKNOWN` | Hit an error; cannot determine side effect | No |
| `RECONCILING` | Cross-checking with provider/ledger/truth source | No |
| `SUCCEEDED` | Business proof of completion per contract | Yes |
| `FAILED_FINAL` | Certain proof of final failure, no partial side effects | Yes |
| `MANUAL_REVIEW` | Automation could not conclude, needs human review | Should not be treated as success or failure |
| `CANCELLED` (if any) | Cancelled per confirmed policy | Terminal only once effects are handled/reconciled properly |

**Never infer `FAILED_FINAL` from retry exhaustion.** "Automated retry budget exhausted" is only an operational state; external side effects may still have succeeded.

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> QUEUED
  QUEUED --> PROCESSING
  PROCESSING --> SUCCEEDED
  PROCESSING --> FAILED_FINAL
  PROCESSING --> UNKNOWN: timeout / crash / lost response
  UNKNOWN --> RECONCILING
  RECONCILING --> SUCCEEDED: proof of success
  RECONCILING --> FAILED_FINAL: proof of terminal failure
  RECONCILING --> MANUAL_REVIEW: automated reconciliation exhausted
  MANUAL_REVIEW --> RECONCILING: new evidence added
```

In real systems, late callbacks, refunds, or chargebacks may require **subsequent business states** after `SUCCEEDED`, such as `REFUNDED`; those are new business operations or adjustment events rather than silently overwriting a payment to `FAILED_FINAL` and erasing its successful history.

### 6.1. Allow Only Valid State Transitions

An older webhook reporting `processing` must never overwrite a record already `succeeded`. Use:

- Record versioning (*optimistic concurrency/version column*).
- Event sequence numbers or trusted provider timestamps when guaranteed.
- State-transition policies validating `(old_state, new_state)`.
- Unique constraints on provider transaction/reference and event ID deduplication.
- Transactions updating state together with corresponding audits/outboxes.

Never assume callbacks arrive in order or only once. Many providers guarantee *at-least-once* delivery; duplicate webhooks must be handled idempotently.

## 7. HTTP Contract Allowing Clients to Look Up After Timeout

Because creation responses can get lost, APIs should expose a **status endpoint queryable by a pre-known reference**.

Creation example:

```http
POST /v1/payment-operations HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: "checkout-482-attempt-1"

{
  "clientOperationId": "op_client_482_1",
  "orderId": "ord_482",
  "amountMinor": 450000,
  "currency": "VND"
}
```

When durably accepted yet incomplete, response may be:

```http
HTTP/1.1 202 Accepted
Location: /v1/payment-operations/op_7AD
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_7AD",
  "clientOperationId": "op_client_482_1",
  "status": "processing",
  "statusUrl": "/v1/payment-operations/op_7AD"
}
```

`202 Accepted` indicates only **accepted for processing**, not payment success. If the response vanishes before the client learns `op_7AD`, the client can query by `clientOperationId` or use the API's published idempotency lookup:

```http
GET /v1/payment-operations/by-client-id/op_client_482_1 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_7AD",
  "clientOperationId": "op_client_482_1",
  "status": "reconciling",
  "result": null,
  "lastCheckedAt": "2026-11-27T10:12:30Z",
  "retryAfterSeconds": 5
}
```

`retryAfterSeconds` is an **illustrative application field**, not a standard HTTP header. Docs must clarify it guides **the next status poll**, not sending another POST with a new key.

### 7.1. Successfully Reconciled Response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_7AD",
  "status": "succeeded",
  "result": {
    "paymentId": "pay_381",
    "orderId": "ord_482",
    "amountMinor": 450000,
    "currency": "VND"
  },
  "finalizedAt": "2026-11-27T10:12:35Z"
}
```

The client marks the operation succeeded **after receiving a reliable terminal outcome**, not merely on intake acceptance. If the operation succeeded yet the order later transitioned elsewhere, read the live business resource as needed; operation status reflects the execution outcome of that identified intent.

### 7.2. Status Endpoint Can Return 200 When the Operation Failed

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op_7AD",
  "status": "failed_final",
  "failure": {
    "code": "PAYMENT_DECLINED",
    "message": "Transaction was declined."
  }
}
```

`200 OK` here means **the status GET succeeded**, not that the business payment succeeded. Clients must check `status` and `failure.code`.

Explicitly separating these two outcome layers prevents the common bug "HTTP 200 means money was collected."

## 8. Meaning of 404 When Looking Up Uncertain Outcomes

When a client calls `GET /operations/by-client-id/{id}` and receives `404 Not Found`, at least three possibilities exist in real architectures:

1. The operation was never recorded.
2. The operation was just recorded yet lookup storage has not synced.
3. The client is unauthorized to view it, and the API intentionally returns 404 to mask existence.

Thus **404 does not automatically prove no side effect occurred**. This matters especially with lagging replicas, cached lists, or providers that index transactions asynchronously.

### 8.1. How to Make 404 More Meaningful?

A contract can offer a guarantee:

> Once an operation is accepted and capable of causing side effects, its reference record is durably persisted and queryable via a consistent channel before dispatching side effects.

Delivering on that promise requires reading from an appropriately consistent store, or tight durable registration coupled to execution workers. Simply sticking `clientOperationId` into a request without consistent registration/reads creates no guarantee.

If the system cannot promise a strict 404, docs should state **observation windows and re-check policies**:

- Shortly after a POST timeout, 404 may mean "not yet visible in lookup store."
- Clients can run bounded polls, never inferring transaction failure automatically.
- After the reconciliation window, if evidence is still absent, transition to published business handling; never assume `failed_final` just from elapsed time.

### 8.2. Provider 404s Must Follow Provider Contracts Too

A provider endpoint may return `not found` when a transaction is unindexed, pending, or out of account scope. Unless the provider guarantees `404` proves the transaction **does not exist and cannot be created afterward**, never use it to justify sending a new charge.

**You cannot deduce provider guarantees from HTTP status names**; understand the provider's documentation and transaction lifecycle.

## 9. Three-Tier Evidence Reconciliation Process

A practical strategy classifies evidence:

| Evidence | Confidence in example | Decision |
|---|---|---|
| Committed success record matching provider transaction reference | High when record and provider align | Finalize `SUCCEEDED` if not yet finalized |
| Provider query confirms succeeded transaction by reference | High if provider is authoritative and lookup API reliable | Finalize `SUCCEEDED`, save reference |
| Provider confirms terminal failure with zero side effects | High per provider contract guarantee | Finalize `FAILED_FINAL` |
| API server sent request to provider, got no response | Insufficient | `UNKNOWN` |
| Provider query returns `processing/pending` | Non-terminal | Continue bounded reconciliation |
| Provider query returns 404 within eventual-consistency window | Insufficient | Recheck / run supplemental cross-check |
| Logs show only timeout or HTTP `504` | Insufficient | Never infer success or failure |
| Provider query and webhook contradict | Must verify order/evidence | Never overwrite arbitrarily; possibly manual review |

**"High evidence" depends on the source system's exact contract.** For example, a provider reporting `authorized` rather than `captured` must not count as "final funds collected" if business rules require capture.

### 9.1. Distinguishing Financial States

For payments, typical states include:

- `created`: intent record exists.
- `authorized`: amount authorized/held per flow.
- `captured`: funds captured per provider definition.
- `settled`: periodic settlement completed.
- `declined`: rejected.
- `refunded` or `reversed`: refunded/reversed following an earlier state.

Never collapse all of these into `success=true`. Define your API's exact **business success point** — intent creation, authorization, capture, or settlement — because each leads to different downstream actions.

## 10. Coordinating Polling, Webhooks, and Periodic Reconciliation

The three mechanisms play complementary roles:

| Mechanism | Strengths | Risks/limits |
|---|---|---|
| **Polling** from client to status endpoint | Client-driven, simple, recovers after lost callbacks | Consumes requests; may read un-updated state |
| **Webhook/callback** from provider to backend | Fast notification when provider state changes | Can arrive late, duplicate, out of order, or drop |
| **Reconciliation job** on backend | Periodically sweeps unfinalized operations against truth sources | Needs quotas, checkpoints, and dedup against concurrent runs |

A system can combine all three: webhooks give fast updates, polling tracks progress for clients, and reconciliation jobs catch missed webhooks or incomplete callbacks.

### 10.1. Webhooks Are Untrusted Until Verified

On receiving a webhook, the backend must:

1. Verify signature/HMAC, mTLS, or provider-published auth mechanism.
2. Check timestamps/nonces or anti-replay policies when supported.
3. Validate reference, merchant account, amount, and currency against internal operation.
4. Deduplicate events via stable IDs and unique constraints.
5. Enforce valid state transitions; never regress `SUCCEEDED` to `PROCESSING` on late callbacks.
6. Persist state and outbox/audits in an appropriate transaction.
7. Respond to the callback per provider rules to avoid unnecessary retries.

Never trust webhook JSON solely because it hit the right endpoint or contained a plausible `paymentId`. **Spoofed webhooks can trick backends into finalizing wrong states if auth and business checks are missing.**

### 10.2. Bounded Polling with Backoff

Status endpoints can get hammered by clients, so APIs must publish recommended intervals and load limits. Example:

```text
Lookup 1: after 2 seconds
Lookup 2: after 4 seconds
Lookup 3: after 8 seconds
Subsequent: 15–30 seconds per policy, with jitter
Stop auto-polling after deadline; keep operation in unresolved state
```

Numbers are **illustrative**. Interactive flows use short polling deadlines; batch/imports may span minutes or hours. When a client stops polling, the server **must never assume the business task was cancelled**.

If the provider/gateway returns `429` or `503` with `Retry-After`, reconciliation layers must honor wait guidance and retry budgets rather than causing a query storm.

### 10.3. Prevent Two Workers from Reconciling the Same Operation

Multiple instances may spot `UNKNOWN` together. Coordinate ownership:

- Claim jobs via unique rows/compare-and-swap/transactions or fenced leases when needed.
- Preserve `operationId` and provider reference.
- Update states with version checks to prevent lost updates.
- Allow recovery if a worker dies mid-run.
- Never delete unverified records simply because a lease expired.

Two workers **only reading** provider status merely add load, yet two workers deciding to **re-execute side effects** pose severe risk. Therefore "reconciliation" must cleanly separate **lookup** from **re-execution**.

## 11. Do Not Re-Execute When the Outcome Is Still Unclear

Suppose the API does not know whether the provider charged funds. Three choices exist:

| Choice | When appropriate? | Safety conditions |
|---|---|---|
| **Reconcile via query** | Provider offers transaction lookup by reference | Use durable reference; verify amount/currency/account |
| **Resend same intent with idempotency** | Provider supports deduplication with right scope/TTL and operation type | Keep same key/reference, immutable payload, understand provider contract |
| **Stop automation, require manual review** | Cannot tell if transaction occurred and provider lacks safe guarantees | Never auto-recharge; supply records/evidence for review |

**Never use a timeout as an excuse to mint a new idempotency key for the same payment.** Changing keys makes the provider treat it as a brand-new transaction.

Likewise, if a periodic job scans `UNKNOWN` and fires a brand-new `POST /payments` request, that is **re-execution**, not reconciliation — demanding rigorous business justification and strict deduplication.

### 11.1. When Can You Conclude It Never Ran?

After investigation, a system might prove an operation **never started**, for example:

- Intent remains durably in `RECEIVED`.
- No worker ever claimed it and no external call can run before committing the claim state.
- Lease/transaction guarantees ensure no stale worker still holds execution rights.
- Source state is consistent enough to rule out in-flight calls or late callbacks.

Only when all necessary preconditions are proven and the contract permits may controlled retries proceed. A lone `SELECT status='received'` is rarely enough to prove zero side effects if code has out-of-order state-write windows.

## 12. Illustrative DB Schema and Reconciliation Algorithm

An operations table might store:

```sql
CREATE TABLE payment_operations (
  operation_id         TEXT PRIMARY KEY,
  tenant_id            TEXT NOT NULL,
  client_operation_id  TEXT NOT NULL,
  idempotency_key      TEXT NOT NULL,
  request_fingerprint  TEXT NOT NULL,
  order_id             TEXT NOT NULL,
  amount_minor         BIGINT NOT NULL,
  currency             TEXT NOT NULL,
  state                TEXT NOT NULL,
  provider_reference   TEXT NOT NULL,
  provider_payment_id  TEXT,
  version              BIGINT NOT NULL DEFAULT 1,
  last_checked_at      TIMESTAMPTZ,
  created_at           TIMESTAMPTZ NOT NULL,
  updated_at           TIMESTAMPTZ NOT NULL,
  UNIQUE (tenant_id, client_operation_id),
  UNIQUE (tenant_id, idempotency_key),
  UNIQUE (provider_reference)
);
```

This SQL illustrates one fixed operation scope. In systems with multiple client apps or operation types, **unique keys must reflect the contract's true namespace**; never copy illustrative unique keys blindly across platforms.

A record in flight might look like:

```json
{
  "operationId": "op_7AD",
  "tenantId": "tenant_A",
  "clientOperationId": "op_client_482_1",
  "state": "UNKNOWN",
  "providerReference": "payref_op_client_482_1",
  "providerPaymentId": null,
  "version": 4,
  "lastCheckedAt": "2026-11-27T10:12:30Z"
}
```

Fields like `tenantId`, provider reference, or internal metadata **do not all belong** in public status responses.

### 12.1. Pseudocode for Handling UNKNOWN

```javascript
async function reconcilePayment(operationId) {
  const op = await operationStore.getForReconciliation(operationId);
  if (!op || isTerminal(op.state)) return;

  // Query solely using the reference persisted from the initial intent.
  const result = await provider.lookupByReference({
    reference: op.providerReference,
    merchantAccount: trustedMerchantAccount(op.tenantId)
  });

  if (result.kind === "confirmed_captured") {
    assertSameAmountCurrencyAndAccount(op, result);
    await operationStore.finalizeIfVersionMatches({
      id: op.operationId,
      expectedVersion: op.version,
      nextState: "SUCCEEDED",
      providerPaymentId: result.paymentId
    });
    return;
  }

  if (result.kind === "confirmed_final_failure") {
    await operationStore.finalizeIfVersionMatches({
      id: op.operationId,
      expectedVersion: op.version,
      nextState: "FAILED_FINAL",
      failureCode: result.code
    });
    return;
  }

  // Pending / lookup timeout / inconclusive: never create a new charge.
  await operationStore.markReconcilingIfVersionMatches({
    id: op.operationId,
    expectedVersion: op.version,
    checkedAt: nowUtc(),
    nextCheckAt: calculateBoundedBackoff(op)
  });
}
```

This is **pseudocode**: `provider.lookupByReference`, `finalizeIfVersionMatches`, and helpers must be built for real APIs/DBs. Add provider error handling, concurrent webhook handling, transactions/audits, and job permissions. If the provider returns ambiguous states or mismatched amount/account, **never finalize arbitrarily**.

### 12.2. State Transitions via Compare-and-Swap

Suppose a webhook finalized `SUCCEEDED` while the reconciliation job was running. The job must not overwrite the outcome with stale data. A conditional update checking version and state prevents this:

```sql
UPDATE payment_operations
SET state = 'SUCCEEDED',
    provider_payment_id = :payment_id,
    version = version + 1,
    updated_at = :now
WHERE operation_id = :operation_id
  AND version = :expected_version
  AND state IN ('PROCESSING', 'UNKNOWN', 'RECONCILING');
```

If zero rows update, the worker re-reads state and acts on the latest facts rather than issuing an unconditional overwrite.

This state update is only the **local mutation**; if emitting a `PaymentCaptured` event is needed, write to an outbox in the same transaction so events never fire without persisted state or vice versa.

## 13. Webhooks and Polling Can Race

Example:

```text
T0: Job queries provider -> gets "pending"
T1: Provider sends webhook "captured"
T2: API persists state=SUCCEEDED
T3: T0's job tries writing state=RECONCILING
```

If T3 uses an unconditional update, the succeeded state gets overwritten backward. Require:

- Webhook deduplication by event ID/provider reference.
- State transition and version checks on commit.
- Never letting stale observations overwrite newer determinations.
- When two pieces of evidence **substantively contradict**, log both and escalate to reconciliation rather than picking whichever arrived last.
- Avoid using untrusted client or uncalibrated local machine timestamps as the sole source of transaction ordering.

A valid `captured` webhook does not automatically mean all downstream workflow steps finished: order updates, emails, or entitlement grants may still be pending. Separate **payment outcome** from **overall workflow progress**.

## 14. Multi-Step Reconciliation with Partial Success

Suppose a workflow runs:

```text
1. Create order     → SUCCEEDED
2. Hold inventory   → SUCCEEDED
3. Capture payment  → UNKNOWN
4. Send email       → NOT_STARTED
```

You cannot mark the whole workflow "failed" merely because step 3 timed out. Overall status should reflect **what completed and what remains uncertain**.

| Step | Current state | Next action |
|---|---|---|
| Order | Created | Do not create a new order on retry |
| Inventory | Held | Track hold TTL, avoid reserving twice |
| Payment | Unknown | Look up provider/reference first |
| Email | Not started | Wait for verified payment outcome |

If payment eventually fails, the system may need **compensation** such as releasing the reservation or moving the order to awaiting payment. That is a saga/workflow with compensating actions, **not an atomic cross-service rollback**.

If payment succeeded while updating the order failed, never charge again; **complete the order update** via safely replayable messages/events or reconciliation.

### 14.1. Compensation Does Not Erase Effect History

A refund is a new transaction; it does not make the initial charge "never have happened." Sending a correction email does not delete the sent email. Systems should persist **event history and forward state transitions**, avoiding mutating records to "failed" and erasing traces of real side effects.

For financial workflows, account for ledgers, transaction references, refund approval permissions, and auditing.

## 15. Handling Prolonged Unknown States and Manual Review

Not every incident resolves automatically. A provider lookup API might be missing, return conflicting states, or exceed history retention windows.

When automated reconciliation cannot conclude within budget:

1. Keep state in `MANUAL_REVIEW` or `UNRESOLVED`, never auto-flipping to `FAILED_FINAL`.
2. Record reason, timestamps, attempt counts, references, collected evidence, and executed steps — **without storing unnecessary credentials or secrets**.
3. Alert operational channels or an access-controlled review queue.
4. Allow authorized operators to inspect provider/ledger records and confirm state with documented evidence.
5. Audit operator identity, timestamp, decision, and evidence source.
6. Run refunds/compensation or re-execution only through approved workflows with separate idempotency.

**Expiring timeouts, polling budgets, or TTLs are not proof of failure.** The goal is keeping the system truthful and investigable rather than showing a confident but wrong conclusion.

### 15.1. Operation Retention Differs from Idempotency Key Retention

An idempotency record may expire in 24 hours per illustrative policy, while payment/ledger records need much longer lookup windows. If an operation remains unfinalized, deleting all references when key TTL expires can make reconciliation impossible.

Distinguish:

- **Deduplication retention:** how long keys recognize retries.
- **Operation status retention:** how long clients can query progress/outcomes.
- **Business record retention:** how long transactions and audits stay per business/legal rules.
- **Unresolved retention:** evidence retention for unclear operations, often longer than standard TTLs.

Specific windows must be published and comply with security/privacy duties. **Never keep sensitive data indefinitely merely for debugging convenience.**

## 16. When Should Clients Resend a POST?

If the API supports idempotency and the client does not know the outcome, it can resend **the same key and same business payload** so the server can:

- Replay the finalized result.
- Return an in-progress status or `409` per contract.
- Return an endpoint/job ID for client tracking.
- Reject a mismatch if the payload no longer represents the same intent.

Yet this is safe only if the server truly enforces **atomic claims**, fingerprinting, durable state, and downstream side-effect protection. Adding `Idempotency-Key` on the client against an API that ignores it creates zero idempotency.

For payments, prefer **status GETs or provider reconciliation** when outcomes are uncertain and end-to-end deduplication is unproven.

| Situation | Should client resend POST? |
|---|---|
| First request definitely never reached intake, per reliable guarantee | Possibly per policy |
| Operation currently processing | Usually no new creation needed; use status endpoint or same key per contract |
| Operation already succeeded | Never create anew; use finalized result |
| Operation `failed_final`, user wants a fresh payment attempt | Treated as a **new intent**, if workflow permits |
| Operation unknown, provider lacks reliable idempotency/lookup | **Never auto-resend** |
| Operation unknown, provider supports deduplication by same reference/key within active TTL | Possible per provider/API contract, still monitor state |
| Idempotency TTL expired while outcome still unknown | Reconcile/manually inspect first; never treat as a harmless fresh request |

Never apply rules like "timed out past 10 seconds means unprocessed" without transactional evidence and system guarantees.

## 17. HTTP Statuses and Errors During Reconciliation

| HTTP response | HTTP transport meaning | What clients should understand |
|---|---|---|
| `202 Accepted` on operation create | Accepted for processing | No final outcome yet; track status |
| `201 Created` on resource finish | Created per contract | Can use resource ID; if response lost, still needs lookup |
| `200 OK` on status GET | Status read succeeded | Read business `status` inside body |
| `404 Not Found` on status GET | Resource not found/not disclosed at endpoint | Does not automatically prove business action never ran |
| `409 Conflict` on duplicate in-flight POST | Conflicts with current execution state per API | Keep same key; wait/poll instead of minting new key |
| `422 Unprocessable Content` on key mismatch | Key bound to a different payload | Never retry with new payload under same intent |
| `429 Too Many Requests` | Exceeded rate/quota | Slow polling, honor backoff/Retry-After |
| `500`, `502`, `503`, `504` | Server/gateway error or unavailability | Undetermined whether business action committed |
| `401 Unauthorized`, `403 Forbidden` | Authentication/authorization issue | Never disclose unauthorized state/reconciliation |

Some APIs return `200` with `status: "unknown"` on GET; others design different responses purposefully. What matters is a **consistent contract**, never forcing clients to guess business state from HTTP status alone.

### 17.1. Example Notice When Outcome Cannot Yet Be Verified

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_7AD",
  "status": "unknown",
  "message": "Unable to verify outcome yet. Do not initiate a new transaction.",
  "nextAction": "poll_status",
  "retryAfterSeconds": 10
}
```

This is a custom API response model. If lookup fails because the status service is down, the server may return `503` with Problem Details; **a failure of the status query** never alters what already occurred at the provider.

## 18. Security During Reconciliation

A status lookup endpoint can reveal payment existence, amounts, payer identities, or cross-tenant resources. Ensure:

- Authenticate callers and verify authorization by tenant, order, and operation.
- Never treat `clientOperationId` or `Idempotency-Key` as a **bearer token** granting access.
- Guard against ID guessing, enforce rate limits, and prevent enumeration.
- Never include provider credentials, full transaction payloads, or secrets in error JSON.
- Mask financial/personal details by role; a coarse status may suffice for certain roles.
- Never log tokens, sensitive payment data, or raw provider responses into logs/traces.
- Enforce verified TLS between client, API, provider, and internal services.
- Protect webhooks with signature verification and access policies.
- For private operations, consider `Cache-Control: no-store` so shared caches never leak data across callers.

Use `requestId` per lookup call, `operationId` for the whole intent, and `providerReference` in protected internal logs. Each serves a distinct role; not all need exposure to callers.

## 19. Reliability and Operational Cost of Reconciliation

Reconciliation must never cause a new outage. If 100,000 `UNKNOWN` transactions pile up after a provider outage, workers need load controls:

- Backoff with jitter plus `Retry-After`/provider quota compliance.
- Concurrency limits on simultaneous reconciliations.
- Priority separation between live transactions and lookup sweeps.
- Checkpoints and durable queues for crash recovery.
- Retry budgets per operation and per provider.
- Alerts on backlog depth and age of unfinalized operations.
- Circuit breakers when providers remain unreachable, without dropping pending references.

`MANUAL_REVIEW` entries route to operational queues, while `PROCESSING`/`RECONCILING` can still update via webhooks. Processes must avoid "closing" uncertain records just to clear unresolved counts on dashboards.

### 19.1. Metrics to Monitor

| Metric | Purpose |
|---|---|
| Count of `UNKNOWN/RECONCILING` operations | Detect bottlenecks or connectivity faults |
| Max age and percentiles of unresolved time | Measure user and operational impact |
| Conversion rate of unknown → succeeded/failed_final | Measure reconciliation effectiveness |
| Late, duplicate, out-of-order callbacks | Monitor races and provider behavior |
| Provider lookup volume, retries, 429/503s | Prevent lookup load amplification |
| Duplicate payment/business reference count | Catch duplicate side-effect risks |
| Manual review queue size and resolution time | Track manual recovery capacity |
| Ledger vs. internal state discrepancies | Detect accounting drift |
| Operations producing multiple provider transactions | Alert on critical bug needing investigation |

Structured logs should include correlation IDs, state transitions, and outcome codes, **never raw tokens or unnecessary secrets**.

## 20. Testing Timeouts and Reconciliation from Multiple Angles

Testing only "client receives `504`" is inadequate. Verify internal and external states **after every breakpoint**.

| Test case | How to trigger | Invariant to verify |
|---|---|---|
| Disconnect before server receives request | Block connection at edge | Do not assume accepted; look up per contract |
| Timeout after operation record commits | Drop `202` response | Client still looks up via `clientOperationId` |
| Timeout after business DB commits | Cut `201` response | Lookup finds exact order/payment; zero duplicates |
| Provider succeeds, response lost | Simulate provider charge then timeout | Operation UNKNOWN → reconciles SUCCEEDED, no recharge |
| Provider terminally declines | Authoritative declined response | Finalizes FAILED_FINAL, does not hang forever |
| Provider stays pending long | Simulate slow async transaction | Never marked failed solely from waiting |
| Provider returns temporary 404 | Indexing delay | Never sends new charge based solely on 404 |
| Provider has no lookup API | Outcome unknown | Routes to manual review, no auto-recharge |
| Crash before side effect | Stop worker after durable claim | Safe state recovery |
| Crash after side effect before DB write | Stop worker in that exact window | Recovers via provider reference/idempotency |
| Webhook arrives before polling | Callback finalizes state | Polling never overwrites terminal outcome |
| Duplicate webhook | Send same event ID multiple times | Zero duplicate side effects or business events |
| Out-of-order webhooks | `succeeded` then `processing` | Never downgrades finalized state |
| Spoofed webhook | Bad signature/merchant | Rejected, zero state mutation |
| Two reconciliation workers race | Concurrent execution on same operation | Versioned/claimed updates; zero overwrites |
| Lagging replica | Read-after-write misses record | Client does not treat 404 as failure proof |
| Idempotency TTL expires | Operation still unclear | Does not delete evidence or blindly re-execute |
| Client poll timeout | Missed GET status response | Bounded GET retry; never creates new POST |
| Status 200 with `failed_final` | GET returns terminal failure | Client does not mark payment succeeded |
| Partial workflow | Order and stock done, payment unknown | Never recreates order/stock hold |
| Compensation | Payment failed, must release hold | Compensation audited and never repeats illegally |
| Revoked permissions | Caller retries status GET post-revoke | Never leaks protected data |
| Provider amount mismatch | Provider returns different amount/currency | Never auto-finalizes succeeded |
| Provider overload | Lookup returns 429/503 | Proper backoff, circuit breaker, and quotas |
| Multiple ops on same order | Two operations race for order state | Business constraints and concurrency control hold |

### 20.1. Checking Actual Consequences

After tests, verify:

1. How many business objects were created?
2. How many real provider transactions exist for the same intent?
3. Do internal ledgers and providers match on amount, currency, and reference?
4. Were any reservations or emails/events duplicated?
5. Does every UNKNOWN operation have a recovery path or manual review?
6. Did any callback regress a terminal state?
7. Did clients receive clear guidance not to start a new operation while outcome is unclear?

A system returning "clean" responses while holding two charges **still fails reliability**.

## 21. Misconceptions to Avoid

**"Timeout means the request failed."** Wrong: it only means a qualifying response was not received. The server may have committed.

**"Getting 504 from gateway means provider did not process."** Wrong: the gateway can time out after upstream committed side effects.

**"No payment in internal DB means not charged."** Wrong if the provider processed it before internal persistence recorded it.

**"404 from status endpoint always proves transaction never existed."** Wrong with eventual consistency, authorization masking, or lacking durable intake guarantees.

**"Just retry POST with a new key to get past UNKNOWN."** Risks creating extra transactions.

**"Idempotency key guarantees exactly-once across all systems."** Requires checking downstreams, TTLs, unique business references, and crash recovery.

**"After waiting long enough, UNKNOWN becomes FAILED_FINAL."** Elapsed time is not business proof.

**"Webhook succeeded means the entire workflow succeeded."** Order, inventory, and notification steps may still be incomplete.

**"Later-arriving webhook is newer state."** May be a redelivery or out-of-order event; enforce transitions/versions.

**"Manual review means operation failed."** It is an inconclusive state awaiting verification, not terminal failure.

**"Only store requestId for reconciliation."** RequestId changes across retries and cannot bind one business intent.

**"GET status returning 200 means payment succeeded."** 200 only confirms the HTTP query; read the business status in the body.

## 22. Case Exercise: A Payment Without Response

App A creates a payment for order `ord_700` for 900,000 VND. Client sets `clientOperationId=op_order700_pay1` and idempotency key K before sending. After 5 seconds, client hits timeout. Payment provider has a lookup API by merchant reference, though its search index lags by a few seconds.

Observed timeline:

```text
T0: API writes operation=PROCESSING, outbox commits
T1: Worker sends provider reference R
T2: Client times out
T3: Provider lookup R returns NOT_FOUND (not necessarily terminal)
T4: Provider webhook reports CAPTURED
T5: Stale reconcile job prepares to write UNKNOWN
```

**Questions:**

1. At T2, should the client create a new payment?
2. At T3, can we finalize `FAILED_FINAL` solely from `NOT_FOUND`?
3. At T4, what must the backend verify before writing `SUCCEEDED`?
4. At T5, how do we prevent regressing `SUCCEEDED` back to `UNKNOWN`?
5. If T4 never arrived and provider still could not be queried, what should state/handling be?

**Suggested answers:**

1. No. Look up using `clientOperationId`/K; preserve the same intent.
2. No, unless provider contracts prove `NOT_FOUND` is terminal negation for that reference; here indexing lag is known.
3. Verify webhook signature, merchant account, reference, amount, currency, event uniqueness, and transition validity.
4. Use versions/compare-and-swap and transition policies, re-reading on conflict; never overwrite unconditionally.
5. Stay in `UNKNOWN/RECONCILING` with bounded backoff, then `MANUAL_REVIEW` if proof stays missing; never auto-recharge.

This exercise highlights that **reconciliation is gathering evidence to determine state**, not merely resending requests until seeing HTTP 2xx.

## 23. Post-Timeout Reconciliation Design Checklist

- [ ] Timeouts and 5xx separated from verified business failure outcomes.
- [ ] Clients establish stable intent identifiers **before the first send**, not just post-hoc requestIds.
- [ ] Identifier/idempotency scopes bind tenant, client, and operation from trusted identity.
- [ ] Operations/intents durably persisted before side effects in suitable models.
- [ ] Business references/IDs passed stably to providers and queryable.
- [ ] `UNKNOWN/RECONCILING` states kept distinct from `FAILED_FINAL`.
- [ ] Clear definitions of `SUCCEEDED`/`FAILED_FINAL` tied to business sources of truth.
- [ ] Status endpoint supports lookup after initial creation response is lost.
- [ ] HTTP 202/200 separated from business status inside body.
- [ ] 404s from API/replicas/providers never treated as absolute negation without contract proof.
- [ ] Polling enforces backoff, jitter, deadlines, and quotas; stopping polling does not cancel jobs.
- [ ] Webhooks authenticated, deduplicated, and ordered/transition-guarded.
- [ ] Reconciliation workers use claims/versions to avoid overwriting terminal states.
- [ ] Provider timeouts never auto-trigger recharges; any retries rely on idempotency/reconciliation guarantees.
- [ ] Outboxes/transactions protect local mutations alongside crash recovery.
- [ ] Multi-step workflows expose partial progress and audited compensation.
- [ ] `MANUAL_REVIEW` path has clear evidence and decision permissions.
- [ ] Idempotency TTLs separated from operation/business/audit retention windows.
- [ ] Caches, logs, status endpoints, and webhooks never leak cross-tenant data.
- [ ] Tests cover breakpoints pre/post-commit, duplicate/late callbacks, and replica lag.
- [ ] Monitoring tracks `UNKNOWN` age, backlogs, ledger drift, manual review rates, and duplicate side effects.
- [ ] API docs and SDKs specify post-timeout behavior and unknown states instead of leaving clients guessing.

**Conclusion:** For APIs with side effects, **not receiving a response is never proof an operation did not occur**. A reliable integration identifies intent before sending, keeps durable records, reconciles against authoritative sources of truth, guards callbacks and polling against backward state overwrites, and provides manual review when evidence is inconclusive. Proper reconciliation preserves consistency without turning one timeout into two transactions.

### References

- **RFC 9110 — HTTP Semantics**, HTTP statuses, especially `202 Accepted`, `409 Conflict`, `503 Service Unavailable`, and `504 Gateway Timeout`: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs**, structured error responses: https://www.rfc-editor.org/rfc/rfc9457
- **RFC 6585 — Additional HTTP Status Codes**, `429 Too Many Requests`: https://www.rfc-editor.org/rfc/rfc6585
- **RFC 9111 — HTTP Caching**, protecting representations and freshness during status lookups: https://www.rfc-editor.org/rfc/rfc9111
- **OWASP API Security Top 10 (2023)**, object-level authorization and resource limits: https://owasp.org/API-Security/editions/2023/en/0x00-header/
- **PostgreSQL — INSERT / ON CONFLICT**, unique constraints and atomic conflict handling for persisting intent: https://www.postgresql.org/docs/current/sql-insert.html
