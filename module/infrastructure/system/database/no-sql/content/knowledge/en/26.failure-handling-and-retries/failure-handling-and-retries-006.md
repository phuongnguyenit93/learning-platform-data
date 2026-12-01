# Idempotency of Storage Commands vs. End-to-End Business Operations

## 1. Clicking "Pay" once can send multiple requests

Suppose a customer clicks **Pay** for order `O-42`. The API receives the request, deducts balance or calls a payment gateway, updates the order status in NoSQL, and sends back a response. Right after the database commits, however, the client–server connection drops.

The client sees a timeout and retries:

```text
10:00:00  Client -> API: POST /pay, request R-42
10:00:01  API -> Database: save payment = PAID
10:00:02  Database: COMMIT succeeds
10:00:03  Response from API -> Client lost
10:00:05  Client: timeout, retry POST /pay
10:00:06  API receives request R-42 again
```

If the retry creates another payment, charges the customer again, or sends a second confirmation email, the system is **not idempotent at the business-operation level**.

This can still happen even when the individual storage command is a `PUT`, `SET`, or `updateOne` considered idempotent. A safely repeatable storage command **does not automatically guarantee** that the entire sequence of business steps is safe to repeat.

This lesson belongs to **Database No SQL**, chapter **Distributed Failures and Retries**. The goal is to distinguish accurately between:

1. **Idempotency of a single storage command** on one object.
2. **Idempotency of a request/API** when retried by a client or proxy.
3. **Idempotency of the entire business operation** spanning multiple database records, message brokers, and external services.

Core mindset:

> **Retries are normal in distributed systems. To make retries safe, bind a fixed identifier to the same business intent and enforce mechanisms ensuring repeated executions produce no unintended extra effects.**

### Learning objectives

After this lesson, you will be able to:

- State the definition of idempotency and distinguish it from "executed only once."
- Analyze `PUT`, `DELETE`, `SET`, `INCR`, `$inc`, `$set`, upserts, and conditional writes.
- Explain **unknown commit outcomes** caused by lost ACKs.
- Distinguish request IDs, idempotency keys, entity IDs, transaction IDs, and message IDs.
- Design an operation ledger with `IN_PROGRESS`, `COMMITTED`, `FAILED_FINAL`, or `UNKNOWN` states.
- Prevent concurrent duplicate requests from running simultaneously via unique claims, conditional writes, or transactions.
- Combine data mutations and dedup markers **atomically within the same consistency scope**.
- Handle external side effects such as payments, emails, object storage, and event publishing.
- Use transactional outboxes, consumer inboxes/dedup, and reconciliation.
- Determine idempotency key retention, late-retry risks, and the boundaries of "exactly once."
- Write retry strategies with deadlines, backoff, jitter, and outcome reconciliation.
- Apply these principles using the real semantics of MongoDB, DynamoDB, Cassandra, and Redis.

## 2. Mathematical definition: applying twice gives the same result as applying once

A state transformation \(f\) is **idempotent** if:

\[
f(f(x)) = f(x)
\]

For any valid state \(x\) within the defined domain, applying the exact same operation again does not change the **target state** after the first application.

### 2.1. An assignment is a classic example

Suppose:

```text
balance = 100
setBalance(80) -> 80
setBalance(80) -> 80
```

Repeating "set balance to 80" on the same record does not reduce `balance` further.

### 2.2. An increment is not idempotent

```text
likes = 10
incrementLikes(1) -> 11
incrementLikes(1) -> 12
```

Hence:

\[
f(x)=x+1 \Rightarrow f(f(x))=x+2\ne x+1
\]

If every retry resends `increment(1)`, the like count can climb past the user's actual actions.

### 2.3. Idempotency must be evaluated over **all observable consequences**

A command:

```text
SET status = "PAID"
```

may keep `status=PAID` across repeated executions. However, if each execution also:

- Increments `revision`.
- Writes `updatedAt=now()`.
- Emits an `OrderPaid` event.
- Sends a confirmation email.
- Captures money at a gateway.
- Appends another audit record.
- Decrements inventory.

then the **overall operation** may not be idempotent.

An operation can be idempotent with respect to **one data field** while remaining non-idempotent with respect to **the set of side effects that matter**.

### 2.4. Distinguish final state from HTTP response

Repeating a `DELETE` can keep the state "resource does not exist," even if the first call returns `204` and the second returns `404`. Idempotency in resource state **does not require byte-for-byte identical responses**.

However, if the **API contract** promises to replay the exact same result for the same idempotency key, the service must persist the response/result accordingly. That is an additional guarantee layer, not something born automatically from mathematical idempotency.

## 3. Three distinct scopes of idempotency

| Scope | Unit examined | Example | What is not automatically protected |
|---|---|---|---|
| **Storage command** | One command on one key/document | `SET key "PAID"` | Other commands in the workflow |
| **Request / API** | One logical call with a request ID | `POST /orders` with idempotency key | Side effects outside the API or downstream consumers |
| **End-to-end business** | One business intent across multiple systems | "Charge order O-42 exactly once" | Requires provider, broker, DB, and reconciliation coordination |

### 3.1. Storage command

For example:

```text
PUT order:O42 -> status=PAID
```

If repeated with the same payload when the command only assigns state, this part can be idempotent.

### 3.2. API

A request:

```http
POST /orders
Idempotency-Key: create-order-42
```

must ensure sending the same intent twice does not create two different orders, even when the server created an ID on the first try before the response was lost.

### 3.3. Business

A checkout operation:

```text
1. Reserve inventory.
2. Create payment intent.
3. Charge provider.
4. Mark order PAID.
5. Publish OrderPaid.
6. Send receipt email.
```

You cannot conclude the whole workflow is idempotent merely because step 4 is `SET status=PAID`.

**Exactly one mutation in the DB does not mean exactly one external side effect.**

## 4. Why do distributed failures trigger retries?

When a client receives no response, any of the following may have happened:

| Scenario | Did the server receive the request? | Could it have committed? |
|---|---|---|
| DNS/connect failed before sending | Possibly not | Usually no, yet verify request path |
| Request lost in transit | Uncertain | Uncertain |
| Server received, then crashed before mutation | Yes | Possibly not |
| Database committed, DB ACK lost | Yes | **Yes** |
| API got DB ACK, client response lost | Yes | **Yes** |
| Timeout due to slow reads/quorum | Possibly | Possibly |
| Gateway returned `504` after forwarding | Possibly | **May already have completed** |
| Client cancelled request | Possibly | May finish committing after client left |

From the client's perspective:

```text
Timeout ≠ Operation failed
Timeout ≠ Operation committed
Timeout = Outcome not reliably known from this response
```

### 4.1. Unknown commit outcome

Example:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: createOrder(operationId=R42)
    A->>D: commit order R42
    D-->>A: commit succeeded
    Note over A,C: Connection drops, client ACK lost
    C--xA: No result received
    C->>A: retry createOrder(operationId=R42)
    A->>D: lookup R42
    D-->>A: COMMITTED order=O42
    A-->>C: Return result O42
```

What protects the user here is not "only one request was sent," but that **both requests are recognized as the same intent** and the first outcome is retrieved.

### 4.2. Retries are not just a UI bug

Retries can originate from:

- Client SDKs.
- HTTP reverse proxies.
- Load balancers.
- Message broker redeliveries.
- Worker restarts.
- Scheduler failovers.
- Queue visibility timeouts.
- Operator reruns.
- Batch replays or CDC.
- Offline clients syncing hours later.

Applications must be designed upfront for repeats occurring across **multiple layers**, not just a user clicking a Retry button in the UI.

## 5. Idempotency of common storage commands

The table below describes **conceptual semantics under stable data conditions**, not a guarantee that implementations across every NoSQL engine behave identically.

| Command | Usually idempotent on primary state? | Risks to check |
|---|---|---|
| `SET key = value` | Yes when setting the same value | TTL, version, events, logs, changing metadata |
| `PUT full document` same content | Possibly | Replace can still trigger timestamps/revisions/index side effects |
| `DELETE key` | Yes for "absent" state | Response/status, delete events, audits, tombstones |
| `INSERT new ID` unconditional | Depends on key/upsert semantics | Duplicate entities if a new ID is generated per retry |
| `INSERT IF NOT EXISTS` | Can prevent second creation | Races, response replay, scope of condition |
| `UPDATE set field = X` | Yes for that field | Update timestamps, triggers/CDC/revisions |
| `UPDATE field = field + 1` | **No** | Every retry increments again |
| `APPEND list event` | **No** without deduplication | Duplicate elements |
| `ADD TO SET element` | Yes under set equality | Logical duplicates with distinct IDs, set size |
| `CAS expectedVersion→newVersion` | Blocks stale repeats | Retries must look up outcome; failure does not prove commit |
| `UPSERT` | Depends on the update itself | Can overwrite newer data or reset TTL |
| `INCR counter` | **No** | Retries double-count |
| `ACK queue message` | Depends on broker/consumer state | Insufficient by itself to protect business side effects |

### 5.1. Even a conditional assignment must be understood fully

Suppose:

```json
{
  "_id": "O42",
  "status": "PENDING",
  "revision": 8
}
```

Command:

```text
SET status = PAID IF revision = 8
SET revision = 9
```

Attempt 1 may succeed; the retry gets `VERSION_CONFLICT` because revision is now 9. This **blocks writing again**, yet the client needs to know whether the conflict occurred because **it committed earlier** or because another writer updated it.

Without an operation ID, `VERSION_CONFLICT` does not by itself prove the first transaction succeeded.

### 5.2. "Idempotent PUT" does not mean "every PUT is safe"

A handler:

```text
PUT /order/O42
  update record status=PAID
  chargePayment()
```

may use HTTP `PUT` and still charge money on every call. An HTTP method does not make arbitrary side effects inside a handler idempotent.

## 6. Set vs. increment commands: same desire, different properties

Suppose reserved inventory is `reserved=10`.

**Approach A — increment:**

```text
reserved = reserved + 1
```

Repeating twice yields 12.

**Approach B — absolute set:**

```text
reserved = 11
```

Repeating yields 11, yet fails if another writer already updated the value to 12: a blind set can **overwrite a newer update**.

Therefore:

- Increments are not idempotent.
- Blind sets may look idempotent in isolation yet still cause **lost updates** under concurrency.
- CAS/transactions protect state preconditions.
- Operation IDs/ledgers distinguish retries of the exact same intent.

**Never turn a business increment into a blind set just for superficial idempotency.**

## 7. HTTP methods: GET, PUT, DELETE, and POST do not replace business design

Under HTTP semantics, methods have properties like safe or idempotent, yet an application handler can still emit unexpected side effects.

### 7.1. GET

`GET` is designed for retrieval and safe semantics. Even so, a server might increment view counters, log, or trigger work. If a `GET /claimVoucher` actually grants a voucher, the API misuses semantics and retries or crawlers can cause harm.

### 7.2. PUT

`PUT` typically represents replacing or setting deterministic resource state. Repeating the same representation can yield the same target state. Yet if code emits an event each time, you still must prevent duplicate events.

### 7.3. DELETE

Calling `DELETE /resource/R` repeatedly still leaves the resource absent. Returning `204` first and `404` next can fit the API contract. If you must replay the exact prior response, keep an operation record.

### 7.4. POST

`POST` can create resources or run actions that are **not idempotent by default**. However, a `POST` API can easily be made idempotent with a key:

```http
POST /v1/payments
Idempotency-Key: pay-order-O42-v1
```

The issue is not picking which HTTP verb "cures" duplicates, but **ensuring one business intent commits once**.

## 8. Request ID, idempotency key, and business ID are different

A request may carry:

```json
{
  "requestId": "req-9249",
  "idempotencyKey": "payment-O42-v1",
  "orderId": "O42",
  "paymentIntentId": "PAY-O42-1"
}
```

| ID | Purpose | Interchangeable? |
|---|---|---|
| `requestId` | Trace a single call/attempt | No, if retries use a new `requestId` |
| `idempotencyKey` | Identify a retried logical operation | May map to a business ID, must be defined clearly |
| `orderId` | Identity of the order entity | Does not always equate to a single operation on the order |
| `paymentIntentId` | Identity of a payment intent | Can serve as a natural dedup key for a charge |
| `messageId` | Identify a message delivery/event | One business operation may emit multiple messages |
| `transactionId` | Identify a transaction in DB/provider | Does not automatically link every service end-to-end |

### 8.1. Keys must stay stable across retries

Wrong:

```text
Attempt 1: idempotencyKey = random-A
Attempt 2: idempotencyKey = random-B
```

Right:

```text
Logical payment = pay-order-O42-v1
Attempt 1: same key
Attempt 2: same key
Attempt 3: same key
```

Never reuse the same key for **two genuinely distinct intents**, such as a second purchase the next day.

### 8.2. Choose the right namespace

A bare key `42` easily collides across tenants, endpoints, or resource types.

A clean scope can be:

```text
(tenantId, operationType, idempotencyKey)
```

Example:

```text
(t17, CREATE_PAYMENT, pay-O42-v1)
(t18, CREATE_PAYMENT, pay-O42-v1)
```

These are two distinct intents belonging to two tenants and must be separated in the unique constraint.

### 8.3. A key is not an access permission

Knowing an idempotency key does not grant access to view another tenant's payment details. `GET /operations/:id` must enforce tenant/resource authorization. Never leak a response from another scope on key collision.

## 9. Same key, different payload: never run silently

Suppose:

```text
Attempt 1:
  Idempotency-Key = pay-O42-v1
  amountMinor = 120000

Attempt 2:
  Idempotency-Key = pay-O42-v1
  amountMinor = 200000
```

Returning the old result to request 2 without flagging the payload mismatch can mislead the client about the amount. Executing request 2 breaks protection of the original intent.

Store a **fingerprint** of the canonicalized payload:

```json
{
  "scope": "tenant:t17/CREATE_PAYMENT",
  "idempotencyKey": "pay-O42-v1",
  "requestFingerprint": "sha256:<digest>",
  "status": "COMMITTED",
  "resultId": "PAY-42"
}
```

### 9.1. Canonicalizing payloads

The fingerprint must cover all **semantically significant** fields:

- Tenant/resource identity.
- Operation type/version.
- Amount/currency.
- Target payee/account.
- Item list and quantities.
- Flags affecting side effects.

Define canonicalization rules explicitly:

- Ignore JSON field order if the schema treats objects as unordered.
- Distinguish `120000` vs. `120000.0` per numeric schema rules.
- Normalize Unicode if required by the domain.
- Handle missing fields vs. explicit `null`.
- Define array ordering rules.
- Exclude per-attempt volatile fields like `traceId` or `clientAttemptAt` if they do not alter intent.

### 9.2. Fingerprints do not replace atomic operations

A hash only tells you whether payloads match. If two duplicate requests arrive concurrently at two workers, you still need an **atomic claim/transaction** so only one execution transitions state.

### 9.3. Payload conflicts

An API can return `409 Conflict` with code `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST`. Never "auto-fix" by generating a fresh key on the server, as that can accidentally execute a second payment.

## 10. Operation ledger: recording how far an intent progressed

A model storing metadata per logical operation:

```json
{
  "_id": "tenant:t17/CREATE_PAYMENT/pay-O42-v1",
  "requestFingerprint": "sha256:<digest>",
  "status": "IN_PROGRESS",
  "ownerEpoch": 12,
  "createdAt": "2026-11-14T10:00:00Z",
  "updatedAt": "2026-11-14T10:00:01Z",
  "resultId": null,
  "responseCode": null,
  "expiresAt": null
}
```

### 10.1. Minimal state machine

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> IN_PROGRESS: atomic claim
    IN_PROGRESS --> COMMITTED: commit effect + result
    IN_PROGRESS --> FAILED_FINAL: business validation fails
    IN_PROGRESS --> NEEDS_RECONCILIATION: owner crash / outcome unknown
    NEEDS_RECONCILIATION --> COMMITTED: authoritative confirmation
    NEEDS_RECONCILIATION --> FAILED_FINAL: authoritative rejection
    NEEDS_RECONCILIATION --> IN_PROGRESS: safe takeover under epoch
    COMMITTED --> [*]
    FAILED_FINAL --> [*]
```

You may add states like `PENDING_EXTERNAL`, `COMPENSATING`, or `COMPENSATED` depending on business needs. Do not force every workflow into a two-state "done / not done" machine.

### 10.2. What should the ledger store?

- Scope and idempotency key.
- Request fingerprint.
- Business-meaningful state.
- Business result ID.
- Canonical response or sufficient data to reconstruct it.
- Timestamps and retention policy.
- Version/epoch/owner for recovery.
- **Final** error code if confirmed failed.
- Provider request ID for external side effects.
- Necessary audit details without exposing PII or secrets.

### 10.3. Do not expire the ledger too early

If a client can retry after 24 hours while the ledger keeps keys for 5 minutes, a late retry can trigger a new side effect. TTL must match **retry contracts and business consequences**.

Some natural business uniqueness rules—such as "order O42 can capture payment only once"—need guards lasting for the payment lifecycle, longer than the API idempotency key window.

## 11. Atomic claim: two duplicate requests arriving simultaneously

Scenario:

```text
Worker A: CHECK does idempotencyKey exist? -> NO
Worker B: CHECK does idempotencyKey exist? -> NO
Worker A: charge()
Worker B: charge()
```

This is a **check-then-act** race; querying "record absent" before acting is not enough.

### 11.1. Use unique conditional creation

```text
INSERT operation(key, fingerprint, status=IN_PROGRESS)
ONLY IF key does not exist
```

Only one worker can win the claim inside the defined consistency domain. The other worker reads the existing operation record and decides whether to return the prior result, a pending status, or a payload conflict.

### 11.2. Winning a claim does not mean the side effect committed

A worker can crash after creating `IN_PROGRESS` and before executing the business action. Treating an existing claim as "already paid" is a bug.

You need explicit lifecycle states and takeover/recovery backed by solid evidence.

### 11.3. Separate "in progress" from "finished"

| Ledger state | What should a retry do? |
|---|---|
| No record | Attempt atomic claim |
| Valid `IN_PROGRESS` | Return `202`/poll or wait boundedly |
| `COMMITTED` | Return stored result, do not re-execute |
| `FAILED_FINAL` | Return finalized business error |
| `NEEDS_RECONCILIATION` | Reconcile; do not auto-rerun non-idempotent side effects |
| Mismatched fingerprint | Return conflict |
| Expired record | Follow retry/retention contract; may need longer-lived business guard |

## 12. Same transaction: writing outcome and dedup marker together

The cleanest design for operations affecting **a single consistency/transaction domain** writes the dedup marker and business mutation in the same atomic commit.

Suppose reserving one ticket:

```text
BEGIN ATOMIC TRANSACTION
  IF operation R42 was already committed:
      return prior result

  CLAIM operation R42 if not exists
  ASSERT seatsRemaining >= 1
  DECREMENT seatsRemaining by 1
  CREATE reservation RSV42
  SET operation R42 = COMMITTED with result RSV42
COMMIT
```

If the transaction fails before commit, it never leaves behind a half-done "seat decremented without saving operation" state. If commit succeeds and the response is lost, a retry reading the ledger finds the result.

### 12.1. Required conditions

- Same transaction/atomic boundary genuinely supported by the database.
- Unique claim or equivalent serializable exclusion.
- Business predicates checked under appropriate isolation.
- Atomic write of result + ledger.
- Retries after unknown commits query using a sufficiently strong read path.
- Operation ID unchanged.
- Conditions evaluated against **the authoritative source**, never an eventual cache.

### 12.2. No multi-record transactions?

You can reshape the data model to:

- Embed the dedup marker inside the same aggregate document/item.
- Perform a conditional state transition carrying the operation ID on that item.
- Split the workflow into a stateful saga with compensation.
- Use an event log as source of truth with async projections.
- Use a dedicated authority service guarding exclusive resources.

**Never claim atomicity across two collections or keys just because individual writes are atomic.**

## 13. One idempotent command can still leave the workflow non-idempotent

Example:

```text
1. SET order.status = PAID
2. INCR customer.totalPayments
3. PUBLISH OrderPaid
4. SEND receipt email
```

Suppose repeating step 1 leaves `status` unchanged. Yet retrying the whole workflow:

- Increments `totalPayments` twice.
- Publishes `OrderPaid` twice.
- Sends the email twice.

Idempotency of step 1 does not "propagate" downstream. A mental formula:

\[
\operatorname{Idempotent}(f)
\not\Rightarrow
\operatorname{Idempotent}(g\circ f)
\]

when \(g\) has non-idempotent side effects.

### 13.1. Simply reordering steps is not enough

If:

```text
publish event -> mark DB
```

crashing between steps publishes an event while the DB never updates.

If:

```text
mark DB -> publish event
```

crashing between steps commits the DB while the event is never published.

You need a protocol bridging both steps, such as a **transactional outbox** paired with consumer idempotency, or a genuinely supported cross-resource transaction mechanism.

## 14. Caveats on "exactly once"

In distributed systems, distinguish:

- **At-most-once delivery:** a message is never resent after failure; it may be lost.
- **At-least-once delivery:** a message may be resent until acknowledged; duplicates are possible.
- **Effectively-once business effect:** multiple deliveries/attempts occur, yet the application enforces that one logical operation creates one contract-compliant outcome.
- **Exactly-once processing within a bounded scope:** some platforms offer transactional processing across inputs and outputs living inside that same system.

Never say "the message broker guarantees exactly once, so external emails and payments definitely happen only once."

### 14.1. Delivery vs. effect

```text
Message R42 delivered twice
-> Consumer invoked twice
-> Business effect committed once
```

This is a valid design. You do not have to stop duplicate invocations; you must stop **unwanted duplicate outcomes**.

### 14.2. Scope is what matters most

A broker can coordinate offsets and output topics transactionally within its own platform. Yet if a consumer calls a bank API that times out, the broker transaction cannot roll back the bank call.

For correct end-to-end effects, every side-effect boundary needs its own protocol/idempotency.

### 14.3. Choosing a pragmatic architecture

For domains intolerant of duplicates, **at-least-once delivery + idempotent consumer/operation ledger + reconciliation** is usually the pragmatic architecture. Still document dedup lifetimes, failure models, and irreversible actions.

## 15. MongoDB: from `$set` to an operation ledger inside a transaction

MongoDB provides single-document atomic updates and supports multi-document transactions on supported scopes/deployments. Exact command and update semantics must still be checked carefully.

### 15.1. `$set` and `$inc`

```javascript
// May be idempotent for the status field.
db.orders.updateOne(
  { _id: "O42" },
  { $set: { status: "PAID" } }
);

// Not idempotent: increments every time.
db.orders.updateOne(
  { _id: "O42" },
  { $inc: { paymentCount: 1 } }
);
```

If a handler runs both on retry, `paymentCount` can double-increment even while `status` stays `PAID`.

### 15.2. `$addToSet` has limits

```javascript
db.users.updateOne(
  { _id: "U42" },
  { $addToSet: { tags: "verified" } }
);
```

Adding the exact same string repeatedly avoids duplicate elements under MongoDB semantics. Yet if each retry adds an object containing a newly generated `eventId`, the objects differ and both get appended.

`$addToSet` does not deduplicate **logical business intents** if the representation changes across attempts.

### 15.3. Upsert with a fixed ID

```javascript
db.orders.updateOne(
  { _id: "O42" },
  {
    $setOnInsert: {
      customerId: "U42",
      status: "PENDING",
      createdAt: new Date("2026-11-14T10:00:00Z")
    }
  },
  { upsert: true }
);
```

With the same `_id` and stable insert-only fields, order creation avoids duplicates within the unique key's scope. However:

- Generating a new `_id` per retry still creates duplicates.
- Two requests sharing an ID with different payloads must detect the conflict.
- If the business action also deducts inventory, emits events, and charges payment, order upsert alone is insufficient.
- On write concern/replication failures, understand ACK and rollback semantics.

### 15.4. Atomic conditional transition on one document

A simple modeling approach:

```javascript
const result = db.orders.updateOne(
  {
    _id: "O42",
    status: "PENDING"
  },
  {
    $set: {
      status: "PAID",
      paymentIntentId: "PAY-O42-v1"
    }
  }
);
```

A second attempt normally matches zero documents because `status` changed. Yet if the first response was lost, `matchedCount=0` does not prove who changed the state; you may need to read the authoritative order/payment intent and verify the operation ID.

### 15.5. Multi-document transactions

Illustrative pseudocode, not a drop-in driver replacement:

```javascript
await session.withTransaction(async () => {
  // Unique index on (tenantId, operationType, idempotencyKey).
  await operations.insertOne({
    tenantId: "t17",
    operationType: "RESERVE",
    idempotencyKey: "reserve-R42",
    fingerprint: "<sha256>",
    status: "COMMITTED",
    reservationId: "RSV42"
  }, { session });

  const inventory = await stock.updateOne(
    { _id: "SKU42", available: { $gte: 1 } },
    { $inc: { available: -1 } },
    { session }
  );

  if (inventory.matchedCount !== 1) {
    throw new Error("OUT_OF_STOCK");
  }

  await reservations.insertOne({
    _id: "RSV42",
    tenantId: "t17",
    sku: "SKU42",
    operationId: "reserve-R42"
  }, { session });
});
```

This snippet merely shows **the writes that belong in the same transaction**. Production code must handle duplicate key errors on retries, concurrency, transient transaction errors, unknown commit results, transaction options/write concern, and reading the ledger with proper consistency.

**Never call payment gateways or send emails inside a transaction callback that the driver may retry.** The callback can re-execute, repeating external side effects.

### 15.6. Retrying when commit outcome is unknown

Some drivers support commit retries or specific error labels; never assume from any timeout error that the transaction aborted. Query the operation ledger/status where possible using a stable operation ID and the driver's protocol.

## 16. DynamoDB: conditional writes and transaction deduplication

DynamoDB supports **`ConditionExpression`**, `TransactWriteItems`, and specific transaction idempotency semantics within documented limits.

### 16.1. Create item if it does not exist

```json
{
  "TableName": "Orders",
  "Item": {
    "PK": { "S": "TENANT#t17#ORDER#O42" },
    "status": { "S": "PENDING" },
    "operationId": { "S": "create-order-R42" }
  },
  "ConditionExpression": "attribute_not_exists(PK)"
}
```

The condition prevents duplicate items under the same primary key. Yet if a retry uses `ORDER#O43`, it no longer protects the same logical order.

### 16.2. Conditional inventory decrement

```json
{
  "TableName": "Inventory",
  "Key": {
    "PK": { "S": "SKU#42" }
  },
  "UpdateExpression": "SET available = available - :q",
  "ConditionExpression": "attribute_exists(PK) AND available >= :q",
  "ExpressionAttributeValues": {
    ":q": { "N": "1" }
  }
}
```

The condition protects against overselling on a single item per API contract. However, if retried after an unknown outcome, the second request can subtract another unit while stock remains. **Condition `available >= 1` is not an idempotency key.**

### 16.3. Combining operation ledger and inventory

Conceptual transaction:

```text
TransactWriteItems:
  Put Operation(key=reserve-R42, status=COMMITTED, result=RSV42)
      condition attribute_not_exists(PK)
  Update Inventory(SKU42)
      condition available >= 1
      set available = available - 1
  Put Reservation(RSV42)
      condition attribute_not_exists(PK)
```

Writes commit together or not at all within supported transaction scope. Retries after timeouts must look up the operation ID via an appropriate read path without changing keys.

### 16.4. `ClientRequestToken` has limits

DynamoDB `TransactWriteItems` supports `ClientRequestToken` for transaction request idempotency **within a finite documented time window**. Never rely on that token as permanent protection for a business operation that might retry days later.

A dedicated business operation ledger helps:

- Distinguish retries after the token window expires.
- Reconcile outcomes after unknown results.
- Return stored results to clients.
- Bind to the order/payment lifecycle.
- Catch token reuse with a different payload.

Verify exact retention windows and error semantics for your API version.

### 16.5. Multi-region / global tables

A conditional write succeeding in Region A does not automatically guarantee the same logical operation cannot simultaneously succeed in Region B **if the active multi-writer replication mode lacks a sufficiently strong consistency domain**.

Identify the exact global table mode, authoritative ID-allocating region, or appropriate ownership/escrow mechanism. Never treat an eventual GSI query as proof an operation never ran.

## 17. Cassandra: same primary key does not mean every retry is harmless

Cassandra generally treats `INSERT`/`UPDATE` as upserts on the same primary key. Rewriting identical column values can converge to the same final data state under certain assumptions.

### 17.1. Example writing a stable event ID

```sql
INSERT INTO events_by_id (
    event_id, tenant_id, event_type, payload
) VALUES (
    58b73241-61ef-4d62-8921-2a5dfd6b80e0,
    't17',
    'ORDER_CREATED',
    '{"orderId":"O42"}'
);
```

Repeating the same primary key and values can produce the same logical row. Still watch out for:

- Cell timestamps/versions.
- TTLs being reset on rewrite per command/engine semantics.
- Tombstones, write ordering, and concurrent writers.
- Same primary key with a different payload.
- Secondary indices/materialized views and external side effects.
- An event producer generating a new UUID on each retry.

### 17.2. `UPDATE counter` differs from an ordinary upsert

Cassandra counters have distinct semantics; incrementing a counter multiple times is not idempotent per logical intent. Blind retries after timeouts can double-increment without an external dedup mechanism or alternative design.

### 17.3. LWT for conditional claims

```sql
INSERT INTO operation_claims (
    tenant_id, operation_id, fingerprint, status
) VALUES (
    't17', 'reserve-R42', 'hash-abc', 'IN_PROGRESS'
)
IF NOT EXISTS;
```

Lightweight transactions (LWT) provide conditional uniqueness within supported scope. However, **inserting a claim row** and **updating a separate inventory table** are not automatically atomic just because the claim uses LWT.

If invariants span multiple partitions, rethink the data model, source of truth, or reconciliation/compensation workflows.

### 17.4. Consistency levels do not create deduplication

Running `counter = counter + 1` at `QUORUM` does not make addition idempotent. Stronger replication ACKs do not alter the algebraic properties of the operation.

## 18. Redis: SET, INCR, NX, and atomic scripts

### 18.1. `SET` and `INCR`

```redis
SET order:O42:status PAID
SET order:O42:status PAID

INCR order:O42:chargeAttempts
INCR order:O42:chargeAttempts
```

Two `SET`s produce the same final value, whereas two `INCR`s increment twice.

### 18.2. TTL alters observable idempotency

```redis
SET session:U42 valid EX 3600
```

Retrying 10 minutes later resets the TTL per command semantics. If expiration time is part of the state you must preserve, re-sending the command is not strictly equivalent to the first execution.

You may need to store an immutable absolute expiry or use appropriate options per version/contract.

### 18.3. `SET NX` for bounded deduplication

```redis
SET dedup:reserve-R42 processing NX EX 3600
```

This can let one attempt win a claim on a stable primary within the TTL window. However:

- The key can expire while work is still running.
- Worker A may crash after claiming.
- Redis failover under asynchronous replication can lose an ACK'd key.
- A may wake up and proceed after its claim expired.
- Winning a claim does not mean inventory or payment committed.
- Results may not be saved atomically with the effect.

Thus `SET NX` alone **does not guarantee an exactly-once business effect**.

### 18.4. Lua and single-instance atomicity

A Redis script can read `processed` and mutate a key within one atomic execution on a primary. In Redis Cluster, keys touched by a script/transaction must obey hash-slot constraints. Still account for durability, failover, and external side effects.

Conceptual example:

```lua
-- KEYS[1] = inventory counter key
-- KEYS[2] = dedup key for operation
-- ARGV[1] = quantity (positive integer)
-- ARGV[2] = result marker

if redis.call("EXISTS", KEYS[2]) == 1 then
    return { "DUPLICATE", redis.call("GET", KEYS[2]) }
end

local available = tonumber(redis.call("GET", KEYS[1]))
local quantity = tonumber(ARGV[1])

if not available or not quantity or quantity <= 0 then
    return { "INVALID_STATE" }
end

if available < quantity then
    return { "OUT_OF_STOCK" }
end

redis.call("DECRBY", KEYS[1], quantity)
redis.call("SET", KEYS[2], ARGV[2])
return { "COMMITTED", ARGV[2] }
```

This script models an **atomic update inside the Redis execution domain**, not an unconditionally durable distributed transaction across all Redis failovers. Production needs proper data/response formatting, TTLs, authorization, hash slots, persistence, monitoring, and failure contracts.

### 18.5. Redis cache does not replace an authoritative ledger

If the payment ledger lives in another database, placing a short-TTL dedup key in Redis may curb retry traffic, yet is not proof of whether payment was charged. Idempotency guards with financial impact must live inside an authoritative transaction domain or be enforced by the provider.

## 19. Payments: a problem one `updateOne` cannot solve

A payment workflow typically crosses multiple boundaries:

```mermaid
flowchart LR
    C["Client"] --> A["Order API"]
    A --> D["NoSQL orders + operation ledger"]
    A --> P["Payment provider"]
    D --> O["Outbox / events"]
    O --> E["Email / Notifications"]
```

Suppose a request retries after the provider charged the card, before the API saved to the DB:

```text
T0 Create payment intent.
T1 Provider charge succeeds.
T2 Provider -> API response lost.
T3 API times out.
T4 Client retries.
```

If the API calls `charge` again with a **different provider idempotency key**, it can charge twice.

### 19.1. A payment intent is the logical identity

You can define:

```text
paymentIntentId = PAY-ORDER-O42-CAPTURE-1
providerIdempotencyKey = PAY-ORDER-O42-CAPTURE-1
```

Retries of the same intent must reuse the exact provider key and semantically identical payload.

### 19.2. A safer flow

1. Create the payment intent in the DB with a natural key / unique guard.
2. Record status `PENDING_PROVIDER`.
3. Call the provider using the stable idempotency key.
4. Once confirmed, save the provider reference and transition to `PAID` conditionally.
5. On timeout, never assume the provider did not process it.
6. Query/reconcile the provider by payment intent or reference.
7. Once an authoritative result is known, update the DB and emit events via outbox.
8. API retries return the intent's state instead of creating a new payment.

### 19.3. No distributed ACID transaction spans every provider

Order databases and payment providers generally do not share an ACID transaction. Intermediate states are inevitable:

- DB has an intent, provider does not know it yet.
- Provider charged, DB has not recorded it yet.
- DB confirmed, outbox notification still pending.
- Provider responds slowly or a webhook arrives later.

The solution is **sagas/state machines + provider idempotency + reconciliation + compensation**, not pretending an overarching cross-system transaction exists.

### 19.4. Provider idempotency also has limits

Read your provider's policy on:

- Idempotency key retention duration.
- Scoping by account/endpoint.
- Same key, different payload behavior.
- Which errors are cached/replayed.
- When a request counts as started.
- Outcome lookup APIs.
- Repeated webhook deliveries.

Never assume every provider keeps idempotency keys forever.

## 20. Transactional outbox: persisting events with data changes

A common pattern:

```text
Transaction:
  Update order -> PAID
  Insert outbox event OrderPaid with eventId=E42
Commit
```

A separate publisher reads the outbox:

```text
Read pending outbox E42
Publish E42
Mark published
```

### 20.1. Why an outbox is needed

Without an outbox:

```text
DB commit -> process crash -> event never published
```

Or:

```text
event published -> DB rollback
```

An outbox places business state and the **intent to emit an event** inside one atomic DB commit when supported by the engine.

### 20.2. An outbox does not yield exactly-once delivery on its own

The publisher can experience:

```text
Publish E42 succeeds
Broker ACK lost
Publisher retries E42
Broker receives E42 again
```

Hence consumers must still be idempotent. The outbox solves **never forgetting to publish after DB commit**, not preventing duplicate deliveries.

### 20.3. Event IDs must stay stable

An event can carry:

```json
{
  "eventId": "ORDER-PAID-O42-v1",
  "operationId": "PAY-O42-v1",
  "orderId": "O42",
  "eventType": "OrderPaid",
  "sourceVersion": 18
}
```

If retrying publication generates a new `eventId` each time, consumer dedup keyed by `eventId` will miss the duplicate.

## 21. Consumer inbox / deduplication

A consumer receives `OrderPaid` and awards loyalty points. The broker may deliver the event multiple times.

**Unsafe design:**

```text
onMessage(event):
  increment(customer.points, 10)
  ack(event)
```

If the process crashes after incrementing and before ACKing, the message is redelivered and adds another 10.

### 21.1. Atomic inbox + effect

```text
BEGIN TRANSACTION
  IF inbox.has(consumerName, eventId):
      return already_processed

  INSERT inbox(consumerName, eventId)
  INCREMENT customer.points by 10
COMMIT

ACK message
```

If the transaction commits and the broker ACK is lost, redelivery hits the inbox record and avoids awarding points twice.

### 21.2. Scope per consumer

The same event `E42` may legitimately feed two consumers:

- Loyalty service awards points.
- Analytics service increments metrics.

If the inbox unique key is only `eventId` shared across all consumers, the second consumer would wrongly skip it. Scope by:

```text
(consumerName, eventId)
```

or an equivalent natural operation identity.

### 21.3. What if the inbox and business data live in two systems?

Writing the inbox first and incrementing in another DB risks **losing the effect** on crash; applying the effect first and writing the inbox second risks **duplicates**.

Choose one of:

- Place inbox and effect inside the same transaction domain.
- Make the effect itself carry a conditional idempotency key.
- Use a reconcilable workflow.
- Adopt a business contract tolerant of duplicates with compensation.

### 21.4. Offset ACKs are not business commits

A committed broker offset does not prove loyalty points were saved. Examine ACK/DB ordering and crash windows carefully.

## 22. Multi-step sagas: per-step and end-to-end idempotency

A checkout saga:

```text
PENDING
  -> INVENTORY_RESERVED
  -> PAYMENT_AUTHORIZED
  -> ORDER_CONFIRMED
  -> RECEIPT_SCHEDULED
```

Each step needs:

- An operation ID tied to the checkout.
- State transition preconditions.
- Idempotency keys for external side effects.
- Durably persisted results/receipts.
- Recovery/reconciliation for unknown outcomes.
- Valid compensation if progress cannot continue.
- Protection against invalid state jumps during parallel retries.

### 22.1. State machine diagram

```mermaid
stateDiagram-v2
    [*] --> STARTED
    STARTED --> RESERVED: reserve by checkoutId
    RESERVED --> PAYMENT_PENDING: create payment intent
    PAYMENT_PENDING --> PAID: provider confirms
    PAYMENT_PENDING --> PAYMENT_UNKNOWN: timeout / lost ACK
    PAYMENT_UNKNOWN --> PAID: reconcile succeeds
    PAYMENT_UNKNOWN --> FAILED: reconcile confirms no charge
    PAID --> CONFIRMED: conditional order commit
    FAILED --> RELEASED: release reservation idempotently
    CONFIRMED --> [*]
    RELEASED --> [*]
```

### 22.2. Compensation must also be idempotent

Calling:

```text
releaseReservation(R42)
```

twice must not restore two units of stock if release already happened. Compensation must rely on reservation state and operation IDs, not blindly running `INCR stock` on every call.

### 22.3. Do not call it "end-to-end exactly once" if steps are independent

A saga can achieve **effectively-once business invariants** if every step and side effect is guarded, yet indeterminate periods still exist. No universal SDK flag makes all components roll back atomically together.

## 23. Race between two retries: who gets to execute?

Clients/proxies may dispatch two concurrent attempts when timeouts are short:

```text
R42 attempt A -> API worker 1
R42 attempt B -> API worker 2
```

The workers run on two different nodes. Using `synchronized` or a local map in JVM A offers zero protection in JVM B.

### 23.1. Unique claim

A unique key in the DB or sufficiently consistent conditional insert acts as the arbiter:

```text
Worker 1: claim R42 -> WON
Worker 2: claim R42 -> EXISTS
```

### 23.2. The claiming worker can die

If an `IN_PROGRESS` claim lasts forever, the operation stalls. Use leases with owner epochs/heartbeats and protocol-guided takeovers.

### 23.3. Stale workers and fencing

```text
Worker A claims epoch 10.
A pauses.
Lease expires.
Worker B takes over epoch 11.
A resumes.
```

If both A and B can commit effects, a dedup claim alone is insufficient. The target must verify `currentEpoch`/version during mutation, or external side effects must carry provider idempotency.

### 23.4. Fencing only protects when enforced at the target

An epoch token logged locally yet ignored by an external payment gateway will not stop A from charging. You need provider idempotency/reconciliation or a guard enforced right where the side effect happens.

### 23.5. Highest-seen fences have a vulnerability window

If a target only remembers the highest generation it has **seen so far**, then in the window after B gets a new token before the target sees it, A's stale write can still slip through. Instant commit-time authority requires sharing an authoritative consistency domain or a properly designed registration handshake.

## 24. Replaying results and response contracts

For a resource-creating request:

```http
POST /v1/orders
Idempotency-Key: create-O42-v1
Content-Type: application/json

{
  "customerId": "U42",
  "items": [
    { "sku": "BK-01", "quantity": 1 }
  ]
}
```

First call:

```http
HTTP/1.1 201 Created
Location: /v1/orders/O42
Content-Type: application/json

{
  "orderId": "O42",
  "status": "CONFIRMED",
  "operationId": "create-O42-v1"
}
```

Retries can return **the same business result** (either 201 or another documented status per API policy), without creating `O43`.

### 24.1. Replay old response vs. read current state?

Two valid product contracts exist:

1. **Replay original response:** store the HTTP status/body and return it as on the first call; fits short-lived API idempotency keys.
2. **Return current operation outcome:** return current state (e.g., order is now `SHIPPED`) via a status endpoint, distinguishing the original commit receipt from newer snapshots.

Never accidentally satisfy a fresh checkout intent by "returning an old order's state" if the caller reused a key improperly.

### 24.2. `202 PENDING` pattern

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/create-O42-v1
Content-Type: application/json

{
  "operationId": "create-O42-v1",
  "status": "IN_PROGRESS",
  "resultReady": false
}
```

Use this only when the service durably accepted the operation per contract and lacks a final outcome yet. `202` does not mean the order is confirmed.

### 24.3. Unknown status is not failed

```json
{
  "operationId": "create-O42-v1",
  "status": "OUTCOME_UNKNOWN",
  "checkStatusAt": "/v1/operations/create-O42-v1"
}
```

This is a payload model. The client may have disconnected before receiving any response; therefore, the client must know how to query the same operation ID once reconnected.

## 25. Choosing appropriate HTTP status codes

| Scenario | Typical status considered | Explanation |
|---|---|---|
| New resource created/committed | `201 Created` | Succeeded per contract |
| Mutation/operation finished | `200 OK` or `204 No Content` | Per API |
| Command durably accepted, uncommitted | `202 Accepted` | Pending, needs lookup |
| Key reused with same payload post-commit | Replay outcome per contract | Do not re-execute |
| Same key, different payload | `409 Conflict` | Improper scope/idempotency reuse |
| State conflict from concurrent write | `409 Conflict` | May come from another writer |
| Invalid business validation | `400` or `422` per convention | Do not retry raw payload endlessly |
| Rate limited | `429 Too Many Requests` | Backoff, `Retry-After` |
| No quorum/authority | `503 Service Unavailable` | Temporarily unable to meet guarantees |
| Gateway timeout after forwarding | `504 Gateway Timeout` | Outcome may be unknown |
| Resource genuinely absent | `404 Not Found` | Never infer from timeout or stale index |
| Unauthorized | `401`/`403` | Never bypass to expose another tenant's ledger |

HTTP status is only **part** of the API contract. Specifically, `503`/`504` do not prove an operation aborted when the request may have passed the commit point.

## 26. Retry policies: when to retry vs. when to reconcile

| Outcome | Strategy |
|---|---|
| Connect failure definitely pre-send | Retry same key within deadline |
| Server returned final business error | Do not retry as an infrastructure error |
| `429` | Backoff/jitter/`Retry-After` as appropriate |
| `503` due to lost quorum before commit | Retry same key after backoff |
| Timeout after sending | Treat as unknown; look up or idempotently retry |
| `409` due to mismatched fingerprint | Never retry same key with altered payload |
| `IN_PROGRESS` from ledger | Poll/wait boundedly; do not execute a second time |
| `COMMITTED` | Return stored result |
| Provider charge timeout | Reconcile provider with stable payment intent |
| Duplicate message | Consumer inbox/dedup; ACK after correct effect |
| Conditional write failure | Inspect record/operation ledger; do not treat blindly as network fault |

### 26.1. Exponential backoff with jitter

One model:

\[
delay_k = \min(delay_{\max},\, base \cdot 2^k)\times U(0,1)
\]

where `U(0,1)` is a uniform random variable illustrating jitter. Other backoff variants have distinct properties; pick based on SLOs.

Essentials:

- Total deadline.
- Maximum retry attempts.
- Per-attempt timeout.
- Per-service and per-client retry budgets.
- Prevent synchronized retries across clients.
- Circuit breakers/backpressure under overload.
- Propagate operation ID across every attempt.

### 26.2. Retry storms can worsen incidents

If 10,000 clients retry simultaneously as the network heals, duplicate requests can spike CPU, ledgers, and DBs. Even when idempotency preserves correctness, **performance** suffers. Use rate limits, caching completed results, single-flight coalescing (as a local optimization), and admission control.

### 26.3. Hedged requests

A client sends a duplicate read to two replicas to trim tail latency. For writes or side-effecting actions, firing two concurrent requests **must be protected by end-to-end idempotency**—never assume hedging is safe just because the URL is identical.

## 27. Java 17: simulating an operation ledger and atomic business effect

The following example uses an **in-memory** store with `synchronized` to illustrate one atomic boundary. It provides no distributed durability or consensus; in production, replace it with DB transactions or conditional mutations at an appropriate source of truth.

Example: each logical reservation holds at most one seat. Two attempts sharing an ID run concurrently yet deduct stock only once.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class InMemoryReservationStore {
    enum State { COMMITTED, REJECTED }

    record Result(State state, String reservationId, String message) {}

    record Operation(
        String fingerprint,
        Result result
    ) {}

    private int available = 1;
    private final Map<String, Operation> operations = new HashMap<>();

    // Simulates a transaction within a single JVM only.
    public synchronized Result reserve(
            String tenantId,
            String operationId,
            String sku,
            int quantity
    ) {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(operationId);
        Objects.requireNonNull(sku);
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        String scope = tenantId + "/RESERVE/" + operationId;

        // Illustrative fingerprint. Production uses canonical encoding,
        // normalized inputs, and a proper cryptographic digest.
        String fingerprint = sku + "#" + quantity;

        Operation prior = operations.get(scope);
        if (prior != null) {
            if (!prior.fingerprint().equals(fingerprint)) {
                throw new IllegalStateException(
                    "IDEMPOTENCY_KEY_PAYLOAD_MISMATCH"
                );
            }
            return prior.result();
        }

        if (available < quantity) {
            Result denied = new Result(
                State.REJECTED, null, "OUT_OF_STOCK"
            );
            operations.put(scope, new Operation(fingerprint, denied));
            return denied;
        }

        available -= quantity;
        String reservationId = "RSV-" + operationId;
        Result accepted = new Result(
            State.COMMITTED, reservationId, "RESERVED"
        );

        // State mutation and ledger update share a synchronized
        // critical section, not a real DB transaction.
        operations.put(scope, new Operation(fingerprint, accepted));
        return accepted;
    }

    public synchronized int available() {
        return available;
    }

    public static void main(String[] args) {
        InMemoryReservationStore store = new InMemoryReservationStore();

        Result first = store.reserve(
            "t17", "reserve-R42", "SKU42", 1
        );
        Result retry = store.reserve(
            "t17", "reserve-R42", "SKU42", 1
        );

        System.out.println(first);
        System.out.println(retry);
        System.out.println(store.available()); // 0, not -1

        Result anotherOrder = store.reserve(
            "t17", "reserve-R43", "SKU42", 1
        );
        System.out.println(anotherOrder); // OUT_OF_STOCK
    }
}
```

### 27.1. What does this code illustrate?

- Two attempts with the same scope/key/payload return the exact same result.
- Stock deduction occurs once for the same operation ID.
- Different payloads under the same key are rejected.
- Two distinct logical operations still contend for inventory.
- Operation tracking and state mutation live inside one critical section.

### 27.2. What does this code **not** provide?

- Process restarts wipe the ledger and inventory.
- Two separate JVMs do not share `synchronized`.
- No replication or quorum.
- No persisted claims, failovers, or owner epochs.
- No external provider side effects.
- No TTL/retention or full authorization.
- Naive string-concatenated fingerprint is ambiguous with delimiter inputs.
- No real DB transaction isolation.

**Never use `HashMap`/`synchronized` as a multi-node production idempotency solution.** The value of this example is seeing **why ledger lookup and business mutation must share an atomic consistency boundary**.

## 28. Java: separating business IDs from attempt IDs in the API layer

A service can define:

```java
record PlaceOrderCommand(
    String tenantId,
    String idempotencyKey,
    String customerId,
    String sku,
    int quantity
) {}

record PlaceOrderResult(
    String orderId,
    String status
) {}

interface OrderOperations {
    // Implementation must guard atomic claim + inventory + order.
    PlaceOrderResult executeOnce(PlaceOrderCommand command);

    // Reads authoritative operation ledger.
    PlaceOrderResult findCommitted(
        String tenantId,
        String idempotencyKey
    );
}
```

Controller:

```java
final class PlaceOrderHandler {
    private final OrderOperations operations;

    PlaceOrderHandler(OrderOperations operations) {
        this.operations = operations;
    }

    PlaceOrderResult handle(PlaceOrderCommand command) {
        // Do not generate a new idempotencyKey on each attempt.
        return operations.executeOnce(command);
    }
}
```

The hard part lives inside `executeOnce` and recovery paths, not a `@Retryable` annotation. If that method calls a payment provider before recording the ledger, the controller cannot save it from duplicates.

### 28.1. Driver-layer retries

A driver may retry certain writes automatically per its semantics. That helps, yet does not make an entire business method idempotent. When each HTTP request issues three DB commands and one provider call, the driver only understands commands inside its own scope.

### 28.2. Never put side effects inside an automatically retried transaction callback

A transaction helper may re-invoke its callback after a transient conflict. If the callback calls:

```java
paymentGateway.charge(...);
```

before the transaction commits, re-running the callback can charge twice. Commit the payment intent/outbox inside the DB, then call the provider via a separate idempotent workflow.

## 29. TTL, retention, and deduplication time boundaries

Keeping every idempotency key forever can bloat storage and indices. Many systems therefore set ledger retention windows.

Suppose:

```text
Max client retry:      24 hours
Max queue redelivery:  72 hours
Max offline sync:       7 days
Provider key retention: per provider contract
```

If the ledger retains keys for only 1 hour, a message redelivered after 2 days will look brand new.

### 29.1. Size retention from the longest retry path

A starting guideline:

\[
T_{\text{dedup}}
\geq
\max(
T_{\text{client retry}},
T_{\text{queue redelivery}},
T_{\text{offline replay}},
T_{\text{recovery replay}}
)
\]

This is an estimate under an accepted failure model, not an absolute mathematical guarantee. Operations with long-lived consequences may require **business unique keys** surviving even longer.

### 29.2. An expired key does not erase business consequences

If a payment was captured, a TTL deleting `pay-O42-v1` does not erase the charge at the provider. Post-TTL retries can charge again without natural intent uniqueness or long-lived provider-side deduplication.

### 29.3. Preventing infinite replays may require two layers

- **API idempotency ledger:** finite TTL for legitimate short/medium-term retries.
- **Business invariant ledger:** longer-lived records tied to entity lifecycles, e.g., each order permits at most one captured payment intent of a given kind.

### 29.4. TTL while a record is still `IN_PROGRESS`

Never auto-purge an uncertain claim and let a new request run if the old side effect might still finish late. Require leases/owner epochs and reconciliation before takeover.

### 29.5. Deleting personal data

Ledgers may contain payloads, emails, IPs, or payment metadata. Enforce privacy/retention policies:

- Store fingerprints/IDs instead of full sensitive bodies whenever possible.
- Retain only fields needed for reconciliation.
- Apply encryption and access controls.
- Erase or redact PII per legal and business mandates.
- Never let ledger deletion reopen dangerous duplicate side effects; use non-sensitive tombstones or guards where appropriate.

## 30. Relationship between idempotency, uniqueness, and consistency

Three related yet distinct concepts:

**Idempotency:** repeating one logical operation creates no extra effects.

**Uniqueness:** a value/object is unique within a scope, e.g., a unique order ID.

**Consistency/isolation:** concurrent operations obey committed read/write invariants.

### 30.1. A unique order ID does not stop double stock deduction

Handler:

```text
DECREMENT stock
INSERT order O42 if not exists
```

Two concurrent attempts with the same ID can both decrement stock before one insert fails the unique constraint. Stock still gets deducted twice without a transaction or compensation.

Reversing the order:

```text
INSERT order O42 if not exists
DECREMENT stock
```

can create an order without deducting stock if a crash hits mid-way.

### 30.2. Idempotency keys do not arbitrate two different intents

Two buyers with **two distinct operation IDs** compete for one last ticket. Neither is a retry of the other.

The invariant:

\[
confirmedReservations \le 1
\]

still needs conditional decrements, transactions, or escrow. **Deduplication is not concurrency control across distinct operations.**

### 30.3. Read consistency affects lookups

An eventual read missing a newly committed operation record can trick an API into thinking the key does not exist. Never decide to re-run a non-idempotent operation based solely on a potentially stale replica or index. Unique claims and conditional mutations must run within a sufficiently consistent domain.

## 31. Multi-region retries and another region receiving the same key

Suppose a client sends attempt 1 to Region A, times out, and retries at Region B:

```text
Region A: operation R42 -> IN_PROGRESS/COMMITTED
Region B: operation R42 -> local replica lookup misses R42
```

If both regions can claim independently under eventual replication, **the same idempotency key can be accepted twice**.

### 31.1. Patterns to reduce risk

- Designate one authoritative region per operation ID.
- Assign ownership per tenant/resource with deterministic routing.
- Use global transactions/consistency modes that genuinely enforce the guard.
- Use escrow/partitioned quotas when invariants can be split.
- Enforce operation IDs/natural unique keys within one consistency domain.
- Reconcile/compensate when a multi-writer contract deliberately accepts conflicts.

### 31.2. Global caches alone are not enough

Regional Redis caches can both miss a key during a partition. Separate keys in separate caches do not establish global uniqueness.

### 31.3. Restores and counter rollbacks

If an idempotency ledger or generation counter is restored from an older snapshot, acknowledged claims can vanish. Recovery must reconcile against business records and providers rather than treating old snapshots as complete history.

## 32. Batch imports and partial failures

A batch contains 1,000 events; the API writes 700 and times out. The client retries the entire batch.

If each event carries a **stable event ID** and storage enforces conditional inserts/deduplication, replaying all 1,000 causes zero duplicates. If IDs are auto-generated per attempt, those 700 events appear twice.

### 32.1. Per-item vs. per-batch idempotency?

**Per-item dedup** fits when:

- Batches can partially succeed.
- Events are independent.
- Items can retry individually.
- Stable entity/event IDs exist.

**Per-batch dedup** fits when:

- The entire batch shares a real transaction boundary.
- All-or-nothing semantics are required.
- The batch ID stays fixed and is never reused for different payloads.

Some NoSQL batch APIs do not provide cross-partition transactions despite the name "batch." Check each engine's contract.

### 32.2. Detailed responses

```json
{
  "batchId": "import-42",
  "items": [
    { "eventId": "E1", "status": "COMMITTED" },
    { "eventId": "E2", "status": "ALREADY_COMMITTED" },
    { "eventId": "E3", "status": "RETRYABLE_ERROR" }
  ]
}
```

Never lump transient errors on 300 items into "entire batch failed" if 700 items already committed.

### 32.3. Pagination checkpoints

An importer retrying from an older offset must preserve event IDs and rely on item-level deduplication. Advancing a checkpoint before writes commit can lose data; committing writes before advancing the checkpoint causes redelivery—which is why idempotency is mandatory.

## 33. Idempotent upserts do not prevent lost updates

Suppose two different clients act:

```text
Client A: set name="Mai"
Client B: set name="Lan"
```

Each `set` may be individually idempotent. Yet under this execution order:

```text
A -> B -> retry A
```

the final value becomes `Mai`, erasing B's newer update.

This is a **lost update from a stale retry**, even though A repeated the exact same payload.

### 33.1. Version guards are required

```text
UPDATE record
SET name="Mai", revision=11
WHERE revision=10
```

Once B bumps revision to 11, A's retry expecting revision 10 must not blindly overwrite.

### 33.2. Both deduplication and ordering are needed

- Operation IDs prevent **the same intent** from repeating.
- Version/CAS prevents **stale intents** from overwriting newer state.
- Epochs/fencing prevent **deposed writers** from landing late writes.
- Authorization governs **who is permitted** to act.

None of these four replaces the other three.

## 34. Deletes and preventing data resurrection on retries/restores

A delete command is typically state-idempotent:

```text
DELETE doc D42
DELETE doc D42
=> D42 no longer exists
```

Yet distributed systems introduce risks:

- An offline replica retains an old copy.
- Tombstones expire before retention windows close.
- Restoring a backup reintroduces a deleted document.
- CDC replay recreates an old item.
- An offline client sends a stale update after deletion.
- Retrying deletion triggers "send account deleted email" multiple times.

### 34.1. Tombstones and versions

Recording deletions with versions or a deletion ledger distinguishes "never existed" from "deleted at an authoritative version." An update targeting an older version must not resurrect a deleted document unless the contract permits it.

### 34.2. Delete side effects still require deduplication

If every `DELETE` also cancels an invoice or issues a refund, track a `refundOperationId`. A missing document after deletion does not prove whether the refund executed.

## 35. Observing and auditing idempotency

Useful metrics:

| Metric | Meaning |
|---|---|
| `idempotency_first_claims` | New logical operations claimed |
| `idempotency_duplicate_hits` | Duplicate attempts recognized |
| `idempotency_payload_conflicts` | Same key with mismatched payload |
| `operation_in_progress_age` | Long-running unfinished claims |
| `operation_unknown_outcome_count` | Unverified outcomes |
| `operation_reconciliation_backlog` | Operations awaiting reconciliation |
| `duplicate_side_effect_prevented` | Repeats blocked at target |
| `duplicate_business_effect_detected` | Actual invariant breaches detected |
| `provider_idempotency_replay_hits` | Provider-recognized retries, if exposed |
| `outbox_publish_attempts` | Publish attempts / potential duplicates |
| `consumer_inbox_duplicate_hits` | Redeliveries skipped by consumers |
| `failed_final_replays` | Finalized business errors replayed |
| `ledger_ttl_evictions` | Expired dedup records |
| `late_retry_after_ttl` | Retries arriving past protection window |
| `transaction_conflicts` | Concurrent claim/version conflicts |
| `retries_per_operation` | Distribution of attempts per logical operation |
| `status_lookup_latency` | Time to resolve unknown outcomes |
| `quorum_timeout_rate` | Retries sparked by lost quorum |

### 35.1. What should be logged?

Audit log example:

```json
{
  "tenantId": "t17",
  "operationType": "PAYMENT_CAPTURE",
  "operationId": "PAY-O42-v1",
  "attemptId": "req-9249",
  "ledgerStatus": "COMMITTED",
  "resultId": "PAY-42",
  "sourceRevision": 18,
  "providerRef": "provider-tx-881",
  "event": "IDEMPOTENT_REPLAY"
}
```

Never log full card numbers, secret tokens, or unnecessary PII. Hash or mask sensitive identifiers in exported telemetry.

### 35.2. A high dedup rate is not always a bug

Duplicate hits naturally rise during network glitches or broker redeliveries—showing idempotency is doing its job. However, sudden spikes can signal retry storms, misconfigured deadlines, slow providers, or overly short queue visibility timeouts.

### 35.3. What matters most

Do not merely count duplicate attempts; track **actual duplicate business effects** and **lost or stuck operations**.

## 36. Fault testing idempotency

### Test 1 — Lost ACK after commit

1. Send operation `R42`.
2. DB commits successfully.
3. Drop the response.
4. Retry with the same key.

**Expectation:** no second resource/effect created; returns first result or authoritative status.

### Test 2 — Two concurrent attempts

1. Send 100 requests sharing the same `idempotencyKey`.
2. Spread across multiple API nodes.

**Expectation:** one atomic claim; all others see `IN_PROGRESS`/`COMMITTED` without executing separately.

### Test 3 — Same key, different payload

Send the same key while changing amount from 100,000 to 200,000.

**Expectation:** conflict error; no second charge and no silent replay as if identical.

### Test 4 — Crash after claim

Worker writes `IN_PROGRESS` and crashes before applying the side effect.

**Expectation:** operation does not hang forever; takeover/recovery runs with guards and reconciliation.

### Test 5 — Crash after provider charge

Provider charge succeeds; API crashes before updating the DB.

**Expectation:** retry uses the same provider intent/key and reconciles; zero second charge.

### Test 6 — Crash after outbox publish

Publisher sends the event and crashes before marking `published=true`.

**Expectation:** event may redeliver; consumer handles it idempotently without awarding points twice.

### Test 7 — Stale worker past lease

A claims epoch 11 and pauses; B takes over epoch 12 and commits; A resumes.

**Expectation:** target rejects A's stale epoch mutation or external provider dedup blocks it.

### Test 8 — TTL expires before late retry

Ledger TTL is 1 hour; client retries 2 days later.

**Expectation:** per contract, a natural guard or provider reconciliation protects it, or the limit is explicitly documented; no accidental second charge.

### Test 9 — Eventual read lag

Operation committed on authority, yet a nearby replica lags. Retry queries the replica and sees nothing.

**Expectation:** no new business effect issued; atomic claims and authoritative lookups protect correctness.

### Test 10 — Multi-region split

Two regions receive the same operation ID during a WAN partition.

**Expectation:** invariants hold per global consistency/ownership policy, or conflicts are detected cleanly if multi-writer is permitted.

### Test 11 — Batch 700/1000

Cut the network after 700 items commit, then retry all 1,000.

**Expectation:** 1,000 unique events total, not 1,700.

### Test 12 — Consumer crash before ACK

Business mutation and inbox commit succeed, then consumer crashes before broker ACK.

**Expectation:** redelivery repeats no effect; message is ACK'd once detected as already processed.

### Test 13 — Delete + retry

`DELETE` resource twice, each triggering a refund request.

**Expectation:** resource deleted once and refund issued at most once per refund ID.

### Test 14 — Concurrent distinct logical operations

Two different operation IDs try to buy the last ticket.

**Expectation:** at most one `CONFIRMED`; per-operation idempotency **never** substitutes for a stock guard.

### Test 15 — Version change between retries

A sets profile name with `expectedRevision=10`; B writes revision 11; A retries.

**Expectation:** A does not overwrite B; outcome distinguishes `ALREADY_APPLIED` from version conflict via the ledger.

### Test 16 — Restore and backfill

Restore state from an older backup or replay old CDC streams.

**Expectation:** confirmed business effects do not replay as new; ledgers, tombstones, and sequences recover consistently.

## 37. Evaluating outcomes via concrete invariants

For single-ticket bookings:

\[
confirmedReservations \le availableInitial
\]

For payment intents:

\[
capturesPerPaymentIntent \le 1
\]

For event batches:

\[
uniqueCommittedEventIds = uniqueValidInputEventIds
\]

under the defined acceptance/rejection rules.

For loyalty points:

\[
pointsAddedForEvent(E42) \in \{0,10\}
\]

when business rules award 10 points once: before processing finishes it may temporarily be 0; once validly completed, it equals 10.

### 37.1. Never check only "HTTP 2xx"

Two payment calls both returning `200` can be valid if both return **the same payment result**. Two distinct provider charge IDs for one intent mean a duplicate side effect occurred.

### 37.2. Never use client timestamps to judge correctness

Clocks drift, ACKs drop, and messages arrive late. Rely on operation IDs, commit evidence, provider references, versions, and transaction logs.

### 37.3. Measure throughput accurately

In a load test generating 100,000 attempts/s where 20% are retries of existing operation IDs, **logical business throughput** may be only 80,000 unique successful operations/s. Never count duplicate hits as newly completed business effects.

## 38. Common anti-patterns

| Anti-pattern | Why it is dangerous | Better approach |
|---|---|---|
| "Timeout definitely means failed" | Commit may already have succeeded | Unknown outcome + status lookup |
| Generate new idempotency key per retry | Creates a brand-new logical operation | Stable key tied to intent |
| Rely solely on HTTP `PUT` | Handlers often have side effects | Deduplicate the entire workflow |
| `SET status` and assume payment is safe | Charges can still repeat | Payment intent / provider idempotency |
| Use `INCR` for retryable actions | Every retry increments | Atomic operation ledger |
| Read first, then insert claim | Race between workers | Conditional insert / unique claim |
| Claim in one DB, act in another with no recovery | Crash between steps | Sagas / reconciliation |
| Separate ledger and effect called "atomic" | Partial commit possible | Same-domain TX or effect-level idempotency |
| Omit request fingerprint | Key reuse with different intent slips through | Scope + canonical payload |
| Ledger key lacks tenant | Cross-tenant collisions/leaks | Composite namespace and auth |
| Cache-only deduplication | Cache eviction/TTL/failover loses state | Durable authoritative guard |
| `SET NX` with TTL equals exactly once | Lease expires / stale worker runs | Epochs/fencing and effect guards |
| Fencing logged only, not enforced | Target still accepts stale writes | Atomic target enforcement |
| Send email inside retried TX callback | Callback may re-run | Outbox + idempotent dispatcher |
| Outbox means broker never duplicates | Publish ACK can be lost | Consumer inbox/dedup |
| ACK broker before DB commit | Crash drops effect | ACK after commit + dedup |
| Provider timeout -> retry with new ID | Double charge | Same provider key + reconcile |
| Eventual GSI as dedup oracle | False missing records | Authoritative key / conditional write |
| Dedup TTL shorter than retry horizon | Late retry creates second effect | Retention + business guards |
| Conflate final vs. transient failures | Wrong replays or endless loops | Explicit state machine |
| Two distinct ops share `stock=1` | Idempotency does not guard concurrency | Conditional decrement / transaction |
| Use absolute balance set to dodge increment | Lost updates | CAS/revisions and ledger |
| Restore old snapshot, drop operation IDs | Re-executes effects | Reconcile, monotonic recovery |
| Store full sensitive payload in ledger | Privacy/security risk | Fingerprints and minimal metadata |
| Skip crash-between-steps tests | Bugs appear only in production | Boundary fault injection |
| Measure only duplicate request counts | Hides duplicate business effects | Audit business invariants |
| Promise "exactly once" without scope | Masks failure modes | Document delivery/effect/dedup windows |

## 39. Practice exercises

### Exercise 1 — Idempotent functions

Given three functions:

\[
f(x)=10,\qquad g(x)=x+1,\qquad h(x)=\min(x,10)
\]

**Task:** which are idempotent? Prove using \(f(f(x))=f(x)\).

**Hint:** constant assignment and taking min with a constant can be idempotent; increment is not.

### Exercise 2 — Repeated DELETE

An API `DELETE /profiles/U42` returns `204` first and `404` second.

**Question:** does that necessarily break idempotency? If the API requires replaying the original response, what is needed?

**Hint:** resource state can still be identical, while contract response replay requires a persisted operation record.

### Exercise 3 — Lost ACK

The DB commits an order, yet the client times out.

**Task:** draw the timeline and show how retries reuse a stable operation ID to avoid creating a second order.

**Hint:** query the authoritative ledger and return the prior result.

### Exercise 4 — Same key, different payload

Client uses `pay-R42` for 100,000, then retries with 120,000.

**Task:** choose the right HTTP status and error code, and list which fields belong in the request fingerprint.

**Hint:** conflict; tenant, operation type, currency, amount, and payment target.

### Exercise 5 — Stock and dedup

Inventory has 1 left. Two attempts share `R42`, while another buyer sends `R43`.

**Task:** design transactions/invariants so `R42` never deducts twice and `R43` never oversells.

**Hint:** unique ledger + conditional decrement + reservation record inside an atomic scope.

### Exercise 6 — MongoDB

Given document:

```json
{
  "_id": "O42",
  "status": "PENDING",
  "revision": 8
}
```

**Task:** contrast retry behavior across `$set`, `$inc`, conditional `updateOne`, and a transaction with an operation ledger.

**Hint:** setting status alone may be okay, increment is not; CAS blocks stale concurrency, while the ledger identifies prior success.

### Exercise 7 — DynamoDB

A transaction uses `ClientRequestToken`, and the client retries past the service's supported token window.

**Task:** propose a natural business operation guard and authoritative lookup.

**Hint:** tokens cover a bounded horizon; maintain a ledger tied to the payment/order lifecycle where needed.

### Exercise 8 — Cassandra counters

A consumer uses a Cassandra counter to add 10 points per event. A message is redelivered.

**Task:** why doesn't `CL=QUORUM` stop double-counting? Propose a design alternative.

**Hint:** LWT claims keyed by event ID with an appropriate workflow, or unique event records + aggregated projection.

### Exercise 9 — Redis TTL

`SET key value EX 3600` is resent 30 minutes later.

**Question:** does TTL state change? Why is "SET same value" insufficient for full-state idempotency?

**Hint:** expiration can be reset by the command.

### Exercise 10 — Outbox

The DB commits `OrderPaid`, then the process crashes before publishing.

**Task:** describe a transactional outbox and why consumers still need an inbox/dedup.

**Hint:** the outbox persists publish intent with DB state, while publishers can still emit duplicates.

### Exercise 11 — Payment provider

Provider charge succeeds, API times out, and the ledger remains `PENDING_PROVIDER`.

**Task:** design the next steps so no double charge happens.

**Hint:** stable provider key + lookup/reconciliation, never retrying with a new intent.

### Exercise 12 — Two workers claiming concurrently

Two API nodes receive the same key within 10 ms.

**Task:** explain why separate `if (!exists) insert` statements fail, and what an atomic claim does.

**Hint:** check-then-act race; unique/conditional write at the authority.

### Exercise 13 — Consumer inbox

Message `E42` is delivered twice; the consumer must add exactly 10 points.

**Task:** specify state, transaction steps, and when to ACK the broker.

**Hint:** atomic inbox + business mutation, ACK after commit.

### Exercise 14 — Ledger TTL

Client retries up to 24 hours, queue redelivery 7 days, offline replay 10 days.

**Task:** pick a meaningful minimum TTL under this failure model and explain why payment intents may need an even longer guard.

**Hint:** size to the largest horizon plus recovery/retention margin per policy.

### Exercise 15 — Stale worker

A holds epoch 5; B takes over epoch 6; A resumes and writes results.

**Task:** design the target conditional mutation and explain the highest-seen gap.

**Hint:** enforce current-authorized epoch and CAS revision at the target.

### Exercise 16 — Multi-region

Regions A and B both receive `R42` during a WAN partition.

**Task:** why are per-region eventual caches/unique tables insufficient globally? Propose an ownership model.

**Hint:** single authoritative consistency domain, or per-key regional ownership and reconciliation.

### Exercise 17 — Batch retry

Importing 1,000 events: 700 commit, connection times out, entire batch retries.

**Task:** design per-item operation IDs and state the expected final unique count.

**Hint:** 1,000 unique records, not 1,700.

### Exercise 18 — End-to-end checkout

Checkout includes reserving stock, charging a provider, marking order `PAID`, and sending email.

**Task:** for each step, specify the dedup key, atomic boundary, crash recovery, and source of truth.

**Hint:** reserve ledger, payment intent/provider key, conditional order transition, outbox + notification consumer dedup.

## 40. Implementation checklist

### Business specification

- [ ] Clearly defined what a **logical operation** is?
- [ ] Identified all "at most once" invariants?
- [ ] Distinguished retrying the same intent from a new intent?
- [ ] Identified which effects are compensable vs. irreversible?
- [ ] Defined final success, final failure, pending, and unknown states?
- [ ] Defined clear response-replay / status-lookup rules?

### Keys and ledgers

- [ ] Clients/proxies/workers preserve the same idempotency key across retries?
- [ ] Keys scoped by tenant/resource/operation?
- [ ] Canonical payload fingerprinting implemented?
- [ ] Same key with mismatched payload rejected?
- [ ] Ledger uses **atomic** unique claim / conditional insert?
- [ ] Completed outcomes persisted durably?
- [ ] Lookups use sufficiently strong consistency?
- [ ] Ledger TTL/retention matches the retry horizon?
- [ ] Longer-lived business guards exist if API keys expire?
- [ ] Ledger and status endpoints enforce authorization?

### Atomicity and concurrency

- [ ] Effect and dedup marker share the same transaction where feasible?
- [ ] Concurrent duplicate attempts handled?
- [ ] CAS/revisions prevent stale retries from overwriting newer writes?
- [ ] Owner epochs/fencing protect worker takeovers?
- [ ] Atomic business preconditions guard stock/quotas/uniqueness?
- [ ] Idempotency not conflated with isolation?
- [ ] Fresh entity IDs never generated on retries of the same create operation?

### External systems and messaging

- [ ] Providers support idempotency within needed scope/horizon?
- [ ] Payment intents, provider references, and reconciliation implemented?
- [ ] Transactional outbox used for events after DB commit?
- [ ] Consumers have inbox/dedup and atomic effects?
- [ ] Broker redelivery / offset crash windows handled?
- [ ] Emails/notifications use stable logical IDs?
- [ ] Object storage/pointers use CAS or immutable artifacts?
- [ ] Compensation steps also guarded against retries?

### Operability

- [ ] Retry budgets, deadlines, backoff/jitter, and rate limits configured?
- [ ] Unknown outcomes never mislabeled as aborted?
- [ ] Status lookup available after client timeouts?
- [ ] Monitoring tracks both duplicate hits and duplicate business effects?
- [ ] Alerts fire on `IN_PROGRESS` operations stuck too long?
- [ ] Provider/ledger/side-effect reconciliation active?
- [ ] Chaos tests cover lost ACKs, mid-step crashes, multi-region splits, and TTL expiry?
- [ ] Backup restore plans avoid replaying already-committed effects?
- [ ] Logs/audits prove business invariants while protecting PII?

## 41. References

When implementing in production, verify your **exact database version, SDK, consistency guarantees, and transaction scope**:

- [MDN — Idempotent HTTP methods](https://developer.mozilla.org/en-US/docs/Glossary/Idempotent) — HTTP idempotency fundamentals.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — request and method semantics.
- [MongoDB Atomicity](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/) — single-document atomic operations.
- [MongoDB Transactions](https://www.mongodb.com/docs/manual/core/transactions/) — transaction scopes and retry semantics.
- [MongoDB Retryable Writes](https://www.mongodb.com/docs/manual/core/retryable-writes/) — server-supported retry scopes and conditions.
- [DynamoDB Condition Expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html) — conditional writes.
- [DynamoDB Transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html) — `TransactWriteItems`, `ClientRequestToken`, and limits.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — upserts, consistency levels, LWTs, and counters.
- [Redis SET](https://redis.io/docs/latest/commands/set/) — `NX` and expiry options.
- [Redis INCR](https://redis.io/docs/latest/commands/incr/) — increment semantics.
- [Redis Scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/) — atomic Lua execution and scope.
- [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) — client tokens and retry semantics.
- [AWS Builders' Library — Timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) — retry policies.
- [Microservices Patterns — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html) — persisting event publish intent with business state.
- [Microservices Patterns — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — handling redeliveries.
- [Kafka Documentation](https://kafka.apache.org/documentation/) — delivery and processing semantics within Kafka's scope.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — replication, transactions, fault tolerance, and distributed systems.

These URLs are starting points for checking contracts. A feature named "retryable," "transactional," or "exactly once" **does not automatically extend its guarantees to every API and external system**.

## 42. Conclusion

**Storage-command idempotency is a narrow property; end-to-end business-operation idempotency is a commitment spanning multiple states and systems.** A repeated `SET` may leave one field unchanged while still sending two emails, deducting inventory twice, or charging twice if the rest of the workflow lacks protection.

In distributed systems, a client timeout cannot tell whether a request committed or not. Instead of disabling retries to dodge duplicates, design so **the same intent carries a stable identity**, competing attempts are arbitrated by an **atomic claim**, business effects and dedup markers commit inside **the same consistency boundary** whenever possible, and external side effects are guarded by **provider idempotency, transactional outboxes/inboxes, reconciliation, and compensation**.

A reliable design combines:

1. **Stable operation IDs** scoped properly by tenant and operation.
2. **Request fingerprints** preventing key reuse for different intents.
3. **Atomic claims and ledgers** persisting state and results.
4. **Conditional mutations / CAS / transactions** preserving invariants across distinct logical operations.
5. **Timeout / unknown-outcome protocols** so retries never add extra effects.
6. **Outboxes and idempotent consumers** for event delivery.
7. **Provider-specific idempotency** for side effects outside the database.
8. **Retention, recovery, and chaos testing** aligned with real retry horizons.

The final question is not **"is my `SET`/`PUT` command idempotent?"**—it is **"if the same business intent is resent when the database committed and lost the ACK, another worker took over, or a message was delivered a third time, do every single user-facing and financial consequence still happen only the permitted number of times?"**
