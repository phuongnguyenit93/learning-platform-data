# Idempotent Operations and Protecting Business Outcomes

A user clicks **Place Order**; the server deducts inventory and creates the order, yet the connection drops before the browser receives the response. The browser, load balancer, or worker may resend the request. If every resend creates a new order or deducts stock again, the system turns **one business intent** into multiple side effects.

Within the **Concurrent Updates** chapter of NoSQL Databases, "idempotent operations" mean more than a command that runs without errors when called again. It must preserve the **intended business outcome** when requests retry, messages replay, two workers run concurrently, responses drop, or servers crash mid-flight.

This lesson explains idempotency, intent-identifying keys, atomic conditions/CAS, result ledgers, state machines, Outbox/Inbox, resolving outcomes after timeouts, and corresponding techniques across MongoDB, DynamoDB, Cassandra/ScyllaDB, and Redis. Transaction scope, isolation, retries, and durability depend on product, version, topology, and driver; adapt examples to your real system's contract.

## 1. One Request May Execute Multiple Times

~~~text
Client                       API                       Database
  | POST /reservations         |                            |
  |--------------------------->|                            |
  |                            | reserve stock + save hold  |
  |                            |--------------------------->|
  |                            |<---------------------------|
  |                            |       committed            |
  |               X            |                            |
  |<------- response lost -----|                            |
  |                            |                            |
  | POST /reservations (retry) |                            |
  |--------------------------->|                            |
~~~

Distinguish:

- **Business intent:** customer wants to hold 2 units of SKU-A for `reservationId=R1001`.
- **Attempt:** one HTTP request or event delivery to a worker.
- **Effect:** the mutation actually committed.
- **Response:** the result the client may or may not have received.

One intent can have multiple attempts. An effect may have committed without the response reaching the client. Sound design bounds **effects per intent**, not how many times a handler executes.

## 2. Defining Idempotency

An operation `f` with intent `r` is state-idempotent when repeating it causes no further state change after it has been applied:

\[
f(f(S,r),r)=f(S,r)
\]

Where `S` is system state. Examples:

~~~text
SET product.status = "INACTIVE":
  once:  INACTIVE
  twice: INACTIVE

INCREMENT product.viewCount by 1:
  once:  101
  twice: 102
~~~

Distinguish three layers:

| Layer | What Is Protected |
|---|---|
| Idempotent command | Calling the same command again causes no extra state effect |
| Idempotent business outcome | Same intent never reserves/deducts/charges/refunds a second time |
| Stable result replay | Same key can return the original decision, including rejections |

Calling `SET status="ACTIVE"` twice may leave the same field value, yet if each call also sends an activation email, the business flow is not idempotent. **Safe replay must cover all related side effects**, not just one database field.

Idempotency also does not strictly require identical HTTP response bytes every time: an API can return the stored result or current state per an explicit contract. What is forbidden is applying extra business effects beyond the intent.

## 3. Idempotency Differs from Exactly-Once Delivery

In distributed systems:

- **At-most-once:** avoids duplicate delivery, yet can lose messages under certain failures.
- **At-least-once:** retries to ensure delivery, accepting duplicate deliveries.
- **Exactly-once processing semantics:** an engine may guarantee this within a specific stream/transaction boundary, without automatically spanning external payments, emails, or other databases.

The standard practical goal is **at-least-once delivery + idempotent effects + durable outcome tracking**.

~~~mermaid
flowchart TD
    A["Business intent with stable ID"] --> B["Request or message may repeat"]
    B --> C["Atomic dedup / conditional check"]
    C --> D{"Intent already decided?"}
    D -->|Yes| E["Return prior outcome, or conflict if payload differs"]
    D -->|No| F["Apply effect once"]
    F --> G["Persist durable result and recovery capability"]
~~~

An in-memory `processed=true` flag is insufficient: worker restarts or two concurrent instances do not reliably share RAM state.

## 4. Retrying One Intent Differs from a New Intent

~~~text
Request A:
  tenant=t01, reservationId=R1001, SKU-A, quantity=2

Request B:
  tenant=t01, reservationId=R1001, SKU-A, quantity=2
  -> same intent, likely a retry

Request C:
  tenant=t01, reservationId=R1002, SKU-A, quantity=2
  -> new intent, even though SKU and quantity match A

Request D:
  tenant=t01, reservationId=R1001, SKU-A, quantity=7
  -> old key with different payload: conflict
~~~

Identical payloads do not automatically mean duplicates: a customer can intentionally place two similar orders. A request arriving with the same key but a different quantity must never silently receive the old quantity's result as if fulfilling the new request.

Scope identifiers cleanly, e.g.:

~~~text
(tenantId, operationType, idempotencyKey)
~~~

Never use `userId` alone as an idempotency key when one user can place multiple orders. Never mint a fresh key on each retry. Document rules for key reuse across API versions, RESERVE vs. RELEASE, or tenants.

## 5. API Contract When Keys Are Reused

| Situation | Behavior to Design |
|---|---|
| New key, valid payload | Process or record the intent |
| Existing key, matching payload, known outcome | Return prior outcome or current state per contract |
| Existing key, different payload | Report conflict; apply no new effect |
| Existing key, work still PENDING | Return pending or wait boundedly |
| Prior commit outcome unknown | Look up outcome and reconcile |
| Previously used key whose ledger TTL expired | Enforce source-lifecycle replay protection |

An HTTP API might use `409 Conflict` for key/payload conflicts, `202 Accepted` for in-progress, and `200/201` for recorded outcomes; no single status code fits all cases. Document behavior clearly in the API contract.

Knowing a key does not grant permission to read someone else's result. The server must still authenticate tenant, user, and authorization before returning business outcomes.

## 6. Fingerprints Bind Keys to Payloads

Also store a fingerprint of the **business-meaningful content**:

~~~json
{
  "tenantId": "t01",
  "operation": "RESERVE",
  "idempotencyKey": "R1001",
  "payload": {
    "sku": "SKU-A",
    "quantity": 2
  }
}
~~~

A ledger record:

~~~json
{
  "_id": "t01:RESERVE:R1001",
  "tenantId": "t01",
  "operation": "RESERVE",
  "fingerprint": "sha256:<digest>",
  "status": "COMMITTED",
  "resourceId": "R1001",
  "outcome": {
    "kind": "HELD",
    "acceptedQuantity": 2
  }
}
~~~

Fingerprints should not blindly hash raw JSON text. If key order changes without altering meaning, it should count as the same payload. Apply **canonicalization**:

1. Identify which fields belong to the intent.
2. Normalize SKU/quantity per schema; never silently coerce string `"2"` to number `2` unless the contract allows it.
3. Distinguish missing, null, and defaults consistently.
4. Sort order lines if ordering carries no business meaning.
5. Exclude tracing timestamps or network nonces from the fingerprint.
6. Store a digest or canonical payload strong enough to catch conflicts reliably.

Fingerprints only compare intents; they **do not grant authorization**. If ledgers retain sensitive responses/payloads, enforce proper storage, access controls, and retention.

## 7. Why Check-Then-Act Is Insufficient Under Concurrency

Two workers receive the same key:

~~~text
Worker A: GET dedup(R1001) -> missing
Worker B: GET dedup(R1001) -> missing
Worker A: decrement stock
Worker B: decrement stock
Worker A: insert dedup
Worker B: insert dedup -> duplicate
~~~

The unique constraint blocks the second marker, **too late** because both decrements already ran before the marker. Check-then-act across separate commands creates races.

A safe pattern when the database supports transactions:

~~~text
BEGIN ATOMIC TRANSACTION
  INSERT Intent(R1001) IF ABSENT
  CONDITIONAL UPDATE Stock
  SAVE Outcome
COMMIT
~~~

If two workers hit the same unique key, only one transaction records the intent validly. The other reads the outcome or handles the transient conflict. When markers and effects cannot commit together, use an atomic single-aggregate model or a durable recoverable state machine.

**Never swallow every duplicate-key error and return success.** Same key with a different fingerprint is a conflict.

## 8. Which Commands Are Safe to Repeat and Which Are Not?

| Command / Effect | When Repeated | Caveats |
|---|---|---|
| `$set: {status:"ACTIVE"}` | Final value usually unchanged | Side effects/events/versions may repeat |
| `$unset` field | Field stays missing | Missing differs from explicit null |
| `$addToSet` tag | Does not duplicate equivalent value | Doesn't solve all object-array uniqueness |
| `DELETE` record | Record stays absent | Quota releases/audits could re-fire |
| `$inc: {stock:-2}` | Deducts multiple times | Requires business intent ID |
| `$push` to array | Appends element again | Needs separate key or different operator |
| Create Order with new ID | Can create multiple orders | Stable IDs and uniqueness |
| Send email | Can send multiple emails | Message IDs, dedup, and policies |
| Charge payment | Can charge multiple times | Provider idempotency and reconciliation |

State idempotency also does not make retries free. They still add read/write load, cache traffic, index updates, and tracing events.

## 9. Idempotency and Optimistic Concurrency Solve Different Problems

Repeating `SET status="ACTIVE"` may be idempotent yet still **overwrite** a newer change from another writer:

~~~text
T0: Product status=ACTIVE, version=7
A reads v7, wants status=INACTIVE
B reads v7, wants status=ARCHIVED
A writes INACTIVE
B writes ARCHIVED from stale snapshot
~~~

Require current version/status conditions:

~~~javascript
db.products.updateOne(
  {
    _id: "p100",
    tenantId: "t01",
    version: 7,
    status: "ACTIVE"
  },
  {
    $set: { status: "INACTIVE" },
    $inc: { version: 1 }
  }
);
~~~

If version changed, `matchedCount=0` forces re-reading or returning a conflict. Never swap `expectedVersion` to the new version just to force a stale snapshot overwrite.

- **Idempotency key:** prevents the same intent from acting twice.
- **CAS / optimistic concurrency:** prevents two different intents from overwriting a newer change.
- **State machine:** permits only valid business transitions.

All three complement rather than replace one another.

## 10. State Machines Protect Business Outcomes

A reservation may flow through:

~~~mermaid
flowchart LR
    A["REQUESTED"] --> B["HELD"]
    A --> F["REJECTED"]
    B --> C["CONFIRMED"]
    B --> D["EXPIRED"]
    B --> E["CANCELLED"]
~~~

A conditional transition:

~~~javascript
db.reservations.updateOne(
  {
    _id: "R1001",
    tenantId: "t01",
    status: "HELD"
  },
  {
    $set: {
      status: "CONFIRMED",
      confirmedAt: new Date()
    }
  }
);
~~~

If a retry gets `matchedCount=0`, assume neither failure nor success: read current state and verify whether this intent caused `CONFIRMED`. If the record is already `CANCELLED`, never resurrect it because a stale confirm message arrived late.

State machines must specify legal transitions and precedence when `CONFIRM`, `CANCEL`, and `EXPIRE` contend. Accompanying stock/payment effects must sit within appropriate consistency boundaries.

## 11. Create-Only Differs from Upsert

When the app requires "create order if absent, reject if already present," use create-only with a unique key. In MongoDB:

~~~javascript
db.orders.insertOne({
  _id: "ord-1001",
  tenantId: "t01",
  status: "CREATED",
  createdAt: new Date()
});
~~~

A second attempt with the same ID hits duplicate key. The API can read the existing order, compare owner/fingerprint, and return the original intent's result.

Conversely:

~~~javascript
db.orders.updateOne(
  { _id: "ord-1001" },
  {
    $set: {
      status: "CREATED"
    }
  },
  { upsert: true }
);
~~~

If the order was already `PAID`, that resets it back to `CREATED`. **Upsert does not mean idempotent create-only.** Upsert fits when business rules allow updating existing records, not when creates must leave existing orders intact.

A unique index on `(tenantId, externalOrderId)` protects business-scoped uniqueness, though unique indexes do not check whether payloads match or differ.

## 12. Atomic Decrements Prevent Overselling, Not Duplicate Intents

A pool starts with 10 units:

~~~javascript
const qty = 2;

const result = db.stockPools.updateOne(
  {
    _id: "pool-SKU-A",
    tenantId: "t01",
    available: { $gte: qty }
  },
  {
    $inc: {
      available: -qty,
      held: qty
    }
  }
);
~~~

`available >= qty` and decrement run in the same document update. That prevents two **different intents** from driving stock negative when both target the same authoritative source.

Yet:

~~~text
Stock available = 10
R1001 decrements 2 -> available = 8, response lost
Retry R1001        -> available = 6
~~~

Both attempts passed the sufficient-stock check. **Conditional decrements guard capacity; they do not enforce R1001's idempotency**. You must identify the intent and record the applied effect.

## 13. Result Ledgers: Protecting Effects and Decisions

A result record:

~~~javascript
{
  _id: "t01:RESERVE:R1001",
  tenantId: "t01",
  operation: "RESERVE",
  fingerprint: "digest...",
  status: "COMMITTED",   // or REJECTED / PENDING
  resourceId: "R1001",
  outcome: {
    kind: "HELD",
    acceptedQuantity: 2
  },
  createdAt: ISODate("2026-11-14T09:00:00Z")
}
~~~

Two common contracts exist:

- **Effect ledger:** guarantees the same intent applies its effect at most once. Retries may read the resource's current state.
- **Result ledger:** records even the initial decision (e.g., `HELD` or `OUT_OF_STOCK`) so replaying the key returns an outcome equivalent to the first call.

Crucial distinction: if the first call lacked stock and returned `REJECTED`, and inventory is later replenished, should retrying the same key transition to `HELD`? If the contract says **same intent, same decision**, store `REJECTED` too and never flip decisions because later data changed. If the product wants to allow "try buying again once restocked," issue a **new intent/attempt** or publish a different contract.

Idempotency does not mean caching every error forever: validation/permission errors, transient technical errors, and business rejections need distinct classifications and retention rules.

## 14. MongoDB: Dedup and Stock in the Same Transaction

When intent ledgers, stock, and reservations sit in separate documents, protecting invariants across them requires an appropriate consistency boundary. MongoDB supports multi-document transactions on supported topologies.

Pattern:

~~~text
BEGIN TRANSACTION
  intent = find intent by unique (tenant,operation,key)
  if exists:
      if fingerprint mismatch:
          return IDEMPOTENCY_CONFLICT
      else:
          return stored outcome

  insert unique intent(key,fingerprint,status=DECIDING)
  conditional update Stock if available >= quantity

  if stock matched:
      insert Reservation with stable ID
      update intent outcome=HELD, status=COMMITTED
  else:
      update intent outcome=OUT_OF_STOCK, status=REJECTED

COMMIT
~~~

If storing rejections too, the transaction must **commit the `REJECTED` ledger without touching stock**. Never throw an exception that rolls everything back while assuming the rejection was persisted.

Two transactions with the same key may both miss the ledger on read, yet **unique keys and conflict handling** prevent both from committing independent ledgers. The loser re-reads the outcome after the winner commits, checks the fingerprint, and returns the matching result.

### 14.1. Short Handler Pseudocode

~~~javascript
// Pseudocode; runAtomicTransaction, findIntent, reserveStock
// are illustrative abstractions, NOT MongoDB driver methods.
async function reserveOnce(db, command) {
  const intentKey = [
    command.tenantId, "RESERVE", command.reservationId
  ].join(":");
  const fp = canonicalFingerprint(command);

  return await db.runAtomicTransaction(async (tx) => {
    const old = await tx.findIntent(intentKey);

    if (old) {
      return old.fingerprint === fp
        ? old.outcome
        : { kind: "IDEMPOTENCY_CONFLICT" };
    }

    await tx.insertIntent({
      key: intentKey,
      fingerprint: fp,
      state: "DECIDING"
    });

    const reserved = await tx.reserveStockIfAvailable({
      poolId: command.poolId,
      quantity: command.quantity
    });

    const outcome = reserved
      ? { kind: "HELD", id: command.reservationId }
      : { kind: "OUT_OF_STOCK" };

    if (reserved) {
      await tx.insertReservation({
        id: command.reservationId,
        poolId: command.poolId,
        quantity: command.quantity,
        status: "HELD"
      });
    }

    await tx.saveIntentDecision(intentKey, outcome);
    return outcome;
  });
}
~~~

For real MongoDB implementations, use sessions/`withTransaction`, `insertOne`, `updateOne` with `$gte`/`$inc`, unique indexes, and handle duplicate keys, write conflicts, and unknown commit results. Every operation must share **the same session** while validating tenant, payload, quantity, uniqueness, and business state. Do not copy this pseudocode verbatim as driver API calls.

**Never call payment/email inside the transaction callback**: helpers may retry callbacks on transient conflicts. Keep IDs/payloads stable across retries and orchestrate non-DB side effects separately.

## 15. Why a Standalone PENDING Marker Is Not Enough

Error-prone design:

~~~text
1. INSERT Intent(R1001,PENDING)
2. DECREMENT stock by 2
3. UPDATE Intent(R1001,COMMITTED)
~~~

If a worker crashes after step 1, stock may not be deducted. If it crashes after step 2, stock was deducted yet the ledger stays `PENDING`. A new worker cannot tell from `PENDING` alone **whether it may deduct again**.

Alternatives:

- Colocate intent and effect in the same atomic aggregate or transaction.
- Use a durable movement ledger where recorded movements are the authoritative source for availability.
- Use a recoverable state machine whose steps each carry unique IDs and condition/version guards.
- Use a Saga with idempotent compensation and reconciliation.
- Use a transactional engine covering the required boundary.
- Pre-allocate escrow quotas if hot keys bottleneck.

**Two separate atomic commands do not create cross-command atomicity.** Document crash windows and how to verify whether an effect already applied.

## 16. Redis: Script Combining Dedup and Counter Updates

When quota and intent markers share **the same Redis atomic execution scope**, an illustrative Lua script can do both:

~~~lua
-- KEYS[1]: quota hash with fields available, held
-- KEYS[2]: intentId -> outcome hash
-- ARGV[1]: intentId
-- ARGV[2]: positive integer quantity

local intentId = ARGV[1]
local qty = tonumber(ARGV[2])

if not qty or qty < 1 or qty % 1 ~= 0 then
  return redis.error_reply("INVALID_QUANTITY")
end

local old = redis.call("HGET", KEYS[2], intentId)
if old then
  -- Production: must verify fingerprint/payload.
  return old
end

local available = tonumber(
  redis.call("HGET", KEYS[1], "available")
)
if not available or available < qty then
  redis.call("HSET", KEYS[2], intentId, "REJECTED")
  return "REJECTED"
end

redis.call("HINCRBY", KEYS[1], "available", -qty)
redis.call("HINCRBY", KEYS[1], "held", qty)
redis.call("HSET", KEYS[2], intentId, "HELD")
return "HELD"
~~~

Subsequent runs with the same intent ID see the outcome and avoid extra deductions. Still, this pattern **is incomplete for production**: add fingerprints, numeric/overflow validation, retention, hash-size caps, `RELEASE`/`CONFIRM` transitions, and recovery policies.

An atomic script does not guarantee **failover durability**, as AOF/RDB persistence, fsync, replication, and ACKs carry separate semantics. Under Redis Cluster, keys inside one script must obey hash-slot constraints; use shared hash tags where the model allows.

If Redis is an evictable cache, never use a Redis-only dedup marker to guard charges or inventory writes in another transactional database without durable protection at the source.

## 17. DynamoDB: Conditions and Transactional Writes

An intent item created only when absent:

~~~text
PutItem(
  TableName = "Idempotency",
  Item = {
    PK:"TENANT#t01",
    SK:"RESERVE#R1001",
    fingerprint:"..."
  },
  ConditionExpression = "attribute_not_exists(PK)"
)
~~~

This is pseudocode, not a complete SDK payload. If the condition fails, the caller must read the existing item, compare fingerprints, and determine the outcome rather than returning success blindly.

If the effect updates a separate Stock item, **conditional `PutItem` on intent followed by a separate `UpdateItem` on stock** still leaves a crash window. Use `TransactWriteItems` within supported scope, or an appropriate atomic/state-machine model. Verify item/request limits, transaction conflicts, region scope, idempotency tokens, read consistency, and durability.

An API **client transaction token** has its own window and semantics. It does not necessarily replace a business key tied to the Order lifecycle and multi-day replay protection.

## 18. Cassandra/ScyllaDB: LWT and Keyed Create-Only

Cassandra/ScyllaDB normally treats CQL `INSERT` as an upsert. An intents table:

~~~sql
CREATE TABLE reservation_intents_by_tenant (
  tenant_id text,
  reservation_id text,
  pool_id text,
  quantity int,
  fingerprint text,
  status text,
  PRIMARY KEY ((tenant_id), reservation_id)
);
~~~

Conditional creation where supported by engine/version:

~~~sql
INSERT INTO reservation_intents_by_tenant
  (tenant_id, reservation_id, pool_id, quantity,
   fingerprint, status)
VALUES
  ('t01','R1001','pool-SKU-A',2,'digest...','PENDING')
IF NOT EXISTS;
~~~

LWT/conditional writes stop two competing inserts on the same key within their guarantee scope. **However, creating an intent in one partition and modifying stock in another does not form a two-partition ACID transaction.** Nor is a CQL batch a general replacement for arbitrary multi-partition transactions.

Design state machines, reconciliation, and conditional transitions, or reshape the model so invariants sit inside supported atomic boundaries. On CQL timeouts, the outcome is unknown to the caller; never assume it was not applied.

## 19. Driver Retryable Writes Differ from API Idempotency

Some drivers/databases offer **retryable writes** for specific operations using protocol-level session/statement identities and retention. They reduce duplicate risk **within the engine's scope**, yet do not protect:

- An endpoint issuing multiple DB commands outside one transaction.
- A new request carrying a different business ID.
- Payments, emails, search, or external systems.
- Message redeliveries outside the driver session.
- App-level callback retries triggering different side effects.
- Idempotency contracts spanning days or months.

To guarantee "reserve once for R1001," business keys and durable outcomes are required independently of driver-level retries.

## 20. HTTP Methods and Safe Retries

| Method | Common Semantics | Notes |
|---|---|---|
| `GET` | Read without intended business side effects | Distinguish tracking/logging |
| `PUT` | Set representation at URI | Designed to be idempotent in target effect |
| `DELETE` | Request deletion | Must not refund quota twice on repeat calls |
| `POST` | Create/process a command | Not idempotent by default; needs key if retried |
| `PATCH` | Partial modification | `set` differs from `increment` in repeatability |

~~~http
POST /v1/reservations
Idempotency-Key: R1001
Content-Type: application/json

{
  "poolId": "pool-SKU-A",
  "quantity": 2
}
~~~

`DELETE /reservations/R1001` can be called twice. If the first transitions `HELD→CANCELLED` and restores 2 units, the second must not restore again. An idempotent HTTP method cannot save an internal handler doing unconditional `stock += 2`.

Similarly, two `PUT` calls with the same representation may leave the same product state, yet if each sends an email or bumps `version` unconditionally, clarify whether those side effects are permitted or must deduplicate by business intent.

## 21. Inbox: Handling Redelivered Messages

If a broker delivers `OrderConfirmed(evt-101)`, the consumer updates a projection, and the ACK drops, the broker redelivers:

~~~text
Broker -> Consumer: evt-101
Consumer -> DB: apply projection
Consumer -> Broker: ACK (lost)
Broker -> Consumer: evt-101 again
~~~

An **Inbox** stores the event ID in the same transaction as the projection update:

~~~text
BEGIN LOCAL TRANSACTION
  INSERT Inbox(evt-101) IF ABSENT
  UPDATE projection
COMMIT
ACK broker
~~~

If Inbox and projection live in systems without a shared transaction, a crash window remains; use idempotent target operations or a recovery protocol. ACKing after commit prevents losing effects, yet never prevents broker redeliveries. **Consumers must tolerate redelivery.**

Distinguish:

| Identifier | Role |
|---|---|
| Event ID | Identifies an already-processed event |
| Aggregate ID | Identifies the Order/Product entity |
| Aggregate version | Guards update ordering |
| Business intent ID | Identifies the customer's request |
| Trace ID | Traces one attempt; may change on retries |

A distinct Event ID does not guarantee a newer version. If the projection already reached version 12, a late version 11 event must not roll state backward. For snapshot events, a version guard may suffice; for delta events needing every step, buffer or replay missing sequences rather than dropping lower versions arbitrarily.

## 22. Outbox: Writing Business Changes and Events Together

If a service commits `Order CONFIRMED` and crashes before publishing the event, consumers miss the update. **Transactional Outbox** solves this:

~~~text
BEGIN LOCAL TRANSACTION
  UPDATE Order -> CONFIRMED
  INSERT OutboxEvent(
    eventId=evt-order-1001-v3,
    aggregateId=ord-1001,
    version=3
  )
COMMIT

Publisher reads outbox and sends to broker.
Consumer uses Inbox/event ID and version guard.
~~~

If publishing succeeds and the publisher loses the ACK, the event can republish. Thus an outbox does not guarantee single delivery on its own; **idempotent consumers** are part of the design. Also handle outbox backlogs, poison messages, retention, and replays.

Never call email or payment providers directly inside a retryable DB transaction callback. External effects need their own IDs and idempotency mechanisms.

## 23. Payments: Outside the Database Transaction

Example:

~~~text
1. paymentAttemptId = pay-1001-1
2. Call payment provider authorize with stable ID
3. Provider authorizes
4. Response times out before app receives it
~~~

Resending with a new ID risks creating a second authorization/charge. When the provider supports idempotency keys, preserve **the exact same ID and payload** per provider contract; note provider key retention limits.

~~~mermaid
flowchart TD
    A["PAYMENT_PENDING"] --> B["AUTHORIZING"]
    B --> C{"Provider outcome?"}
    C -->|Authorized| D["AUTHORIZED"]
    C -->|Declined| E["DECLINED"]
    C -->|Unknown| F["RECONCILING"]
    F --> G["Query by paymentAttemptId / webhook"]
    G --> C
~~~

Principles: persist `paymentAttemptId` durably before calling, reconcile on timeouts, deduplicate webhooks by provider event ID, verify amount/currency/order, and use distinct action IDs for capture/refund/void. Never infer end-to-end exactly-once solely from database idempotency.

## 24. Cancel, Expire, and Confirm Must Contend Safely

A reservation holding 2 units can transition:

~~~text
HELD -> CONFIRMED: do not release
HELD -> CANCELLED: release 2 once
HELD -> EXPIRED: release 2 once
~~~

If Cancel and Expire run together, both must never restore 2 units. Enforce current-status conditions and business effects inside one consistency boundary:

~~~text
IF reservation.status == HELD:
    transition to CANCELLED
    stock.available += quantity
    stock.held -= quantity
ELSE:
    return existing/current outcome
~~~

If Stock and Reservation sit in two documents without transactions, use a release ledger or recoverable state machine—not two uncoordinated updates without reconciliation.

**TTL does not automatically restore quotas.** TTL deletes records under DB mechanics and may lag. An Expire worker should execute conditional transitions, restore stock once, and only then clean records per retention. Early TTL deletion can erase the quantity needed to restore or trigger duplicate notifications.

## 25. Last-Write-Wins Does Not Understand Business Order

~~~text
10:00 Order HELD
10:01 Order CONFIRMED
10:02 Stale HELD event replays with a newer timestamp
~~~

If the handler executes an unconditional `SET status`, the Order reverts to `HELD`. **Last-write-wins (LWW)** is a storage conflict-resolution rule that does not understand payment or fulfillment state.

Use allowed transitions, version/state CAS, aggregate sequences, and out-of-order rules. Never treat a replay's fresher wall-clock timestamp as proof of a newer business event.

## 26. Idempotency Key Retention and Late Replay Risks

If a ledger expires keys after 5 minutes while a queue replays events 2 hours later, the old key looks brand new. Retention must account for:

- HTTP client, load balancer, and job worker retries.
- Queue retention, replay archives, and disaster recovery.
- Lifecycles of Reservations, Orders, Cancellations, Expirations, and Refunds.
- Provider idempotency windows and delayed webhooks.
- Whether unique resource IDs persist or can be reused.
- Security, legal, and personal data requirements.

No single TTL fits every system. If retaining ledgers indefinitely is infeasible, use stable business resource identities, sufficiently long retention, or explicit version/epoch namespaces to block stale replays.

## 27. Two Kinds of Contention Must Be Tested Separately

**Same intent ID:**

~~~text
Worker A: R1001 quantity=2
Worker B: R1001 quantity=2
Expected: only one stock hold
~~~

**Different intent IDs, same stock pool:**

~~~text
Available=10
Worker A: R1001 quantity=7
Worker B: R1002 quantity=7
Expected: not both accepted
~~~

**Same intent ID, different payload:**

~~~text
Worker A: R1001 quantity=2
Worker B: R1001 quantity=7
Expected: one fingerprint wins, other conflicts
~~~

Unique dedup keys prevent repeating the same intent; conditional stock updates protect inventory across distinct intents. Neither replaces the other.

## 28. Classifying Errors Before Retrying

| Observation | Certain effect did not occur? | Handling |
|---|---|---|
| Pre-write validation failure | Usually yes | Fix input |
| Conditional check failed | That command applied no effect | Read state/result |
| Duplicate key, same fingerprint | Record exists for same key | Look up outcome |
| Duplicate key, different payload | Conflict | Reject |
| Confirmed transaction abort | Transaction uncommitted | Bounded retry |
| Network timeout before ACK | **Uncertain** | Query outcome / commit protocol |
| Broker redelivery | May already be processed | Inbox + version |
| Provider timeout | May already have charged | Reconcile by attempt ID |
| Crash amid non-atomic writes | Possible partial state | Durable workflow / repair |
| Retry budget exhausted | Outcome may remain unknown | Pending / reconciliation |

Never treat `timeout` as proof of transaction rollback. Model unknown outcomes explicitly rather than guessing "failed" or "succeeded."

Transient conflict retries require **exponential backoff, jitter, and total attempt/time bounds**. Business rejections like out-of-stock or unauthorized must never retry endlessly.

## 29. Replay the Old Outcome or Return the Latest State?

Three valid choices when explicitly documented:

1. **Stored response:** return the first attempt's status/body.
2. **Stored business decision:** return `HELD`/`REJECTED` tied to the intent, optionally with fresh metadata.
3. **Current resource state:** retrying Reserve returns current state, which might now be `CONFIRMED`.

For example, Reserve `HELD` at 10:00, paid at 10:01, Reserve retried at 10:02. Returning either the old `HELD` or current `CONFIRMED` can satisfy idempotency **provided stock is not deducted again** and the API contract is explicit.

When storing old responses, consider sensitive data, tenant authorization, API schema evolution, headers, trace IDs, and retention. Idempotency is not simply caching raw HTTP responses forever.

## 30. Operational Observability: Count Intents, Not Just Requests

| Metric | Explanation |
|---|---|
| New intents/sec | Rate of distinct new intents |
| Attempts per intent | Retry/redelivery intensity |
| Dedup hit rate | Fraction of requests recognized as repeats |
| Key/payload conflicts | Misuse/collision of IDs |
| Pending intent age | Requests still in ambiguous state |
| Business effects | Actual holds/charges/releases applied |
| Conditional conflicts | Different intents contending on resources |
| Transaction aborts | Infrastructure/concurrency conflicts |
| Inbox/Outbox lag | Event synchronization delay |
| Reconciliation backlog | Undecided intents awaiting resolution |
| p50/p95/p99 new vs duplicate | Latency impact on fresh vs. replayed paths |
| Ledger retention/TTL | Risk of replay past cleanup window |

One intent taking 5 HTTP attempts and producing one stock hold is desired behavior, not "low efficiency because only one succeeded." Log business/correlation IDs safely without exposing sensitive fields. Never lump out-of-stock business rejections together with technical DB aborts.

## 31. Runbook When an Intent Is Stuck PENDING or UNKNOWN

Suppose `reservationId=R1001` stays `PENDING` too long. Never fix it by "resending all commands," since the prior effect may already have occurred.

1. **Identify:** tenant, operation, intent ID, payload fingerprint, timestamp, and attempt IDs.
2. **Read authoritative sources:** intent ledger, Reservation, stock movements, Order, and payment provider if applicable.
3. **Classify:** committed, rejected, validly in-progress, partially applied, or unknown.
4. If **committed**, record/restore the outcome and ensure retries cause no second effect.
5. If **not yet executed**, continue using the same business key and a safe protocol.
6. If **partial**, run conditional compensation/recovery with its own action ID.
7. If **payment UNKNOWN**, query by `paymentAttemptId` and reconcile—never charge or refund blindly.
8. After remediation, verify invariants: non-negative available, consistent held/released counts, zero duplicates.
9. Record root cause: lost ACK, race, short dedup TTL, legacy code, or non-atomic writes.
10. Add alerts on pending age, retry budgets, and fault-injection regression tests.

Never manually add stock back just because `available` looks "lower than expected": other valid Reservations may hold it. Use movement/intent ledgers and designated operators when outcomes cannot be verified automatically.

## 32. Experiment A — 100 Attempts for One Intent

In a test database, initialize a pool with `available=100`, then fire 100 concurrent requests with identical payload:

~~~json
{
  "tenantId": "t01",
  "reservationId": "R1001",
  "poolId": "pool-SKU-A",
  "quantity": 2
}
~~~

Expected after all tasks settle/reconcile:

~~~text
holds applied for R1001 = 1
stock.available = 98
stock.held increased by 2
one durable business outcome for R1001
every repeated attempt creates no further stock effect
~~~

All 100 HTTP responses do not have to be 200; some may be pending, transient conflict, or timeout. What matters are **the business effect and authoritative state**.

Next send 20 requests with the same `R1001` but `quantity=7`. They must receive fingerprint conflict—never holding an extra 7 or reporting 7 held when only 2 were held.

### 32.1. Response Lost After Commit

Simulate DB commit succeeding while dropping the connection before ACK. Retry with the same key. Read ledger, Reservation, and Stock; verify zero extra deductions. If you cannot tell whether commit happened, your design lacks outcome tracking/recovery.

## 33. Experiment B — 100 Distinct Intents on 10 Items

Create 100 distinct reservation IDs, each holding 1 item, with initial stock 10:

~~~text
for i = 1..100 concurrently:
    reserve(
      reservationId = "R-" + i,
      poolId = "pool-SKU-A",
      quantity = 1
    )

after settlement:
    assert availableStock >= 0
    assert totalHeldAndConfirmed <= 10
    assert each reservationId has at most one effect
~~~

Unlike Experiment A, a unique dedup key per intent **is not enough to stop overselling**. The stock source must enforce availability via atomic updates, transactions, or a proven quota model.

Measure offered load, achieved throughput, p50/p95/p99, business rejections, transaction aborts, retries, and duplicate rate. Running out of stock is a valid business result; write conflicts/timeouts are technical issues to handle separately.

## 34. Experiment C — Fault Injection and Out-of-Order Events

| Scenario | Invariant to Verify |
|---|---|
| HTTP response lost after DB commit | Retry applies no second effect |
| Worker crashes after marker before effect | Recovery does not drop intent |
| Worker crashes after effect before outcome | Can detect applied effect and repair ledger |
| Two workers, same ID and payload | Single unique outcome |
| Two workers, same ID, different payload | One fingerprint wins, other conflicts |
| Broker redelivers `OrderConfirmed` | No duplicate confirm/fulfill |
| Event version 12 arrives before version 11 | Projection does not regress |
| Cancel races with Expire | Releases at most once |
| Payment provider times out after success | No duplicate charge |
| Dedup cache evicted / TTL expired | Durable source still blocks replays |
| Replica failover or restore | Outcomes/effects match published RPO |
| V1 worker processes old message post-deploy | Never rolls back newer state |

Fault injection belongs in an interruptible, recoverable test environment—never run ad hoc in production. Assert against authoritative sources, not just HTTP status codes.

## 35. Design Exercise: Ticket Holds and Payment

**Context:** A platform sells 1,000 tickets; each buyer holds 1–4 tickets for up to 5 minutes. There are two ticket tiers, an external payment provider, and a message broker for notifications.

### A. Identity and Response Contract

1. Design `reservationId`, `paymentAttemptId`, `releaseId`, and `eventId`.
2. Scope idempotency keys across tenant/event/operation.
3. Define fingerprinting and handling ticket lists in varying order.
4. Define responses when an existing key receives a different payload.
5. Decide whether to persist `OUT_OF_STOCK` as a fixed outcome.

### B. Invariants and Atomic Boundaries

1. Write the invariant relating capacity, available, held, and confirmed.
2. Design conditional decrements preventing overselling.
3. Analyze crash windows if dedup markers and stock effects are separated.
4. Design ledger + effect inside an appropriate transaction/aggregate.
5. If the two ticket tiers live in separate databases, pick Saga/reconciliation and describe intermediate states.

### C. Cancel / Expire / Payment

1. Sketch transitions `REQUESTED → HELD → CONFIRMED/CANCELLED/EXPIRED`.
2. Run Cancel and Expire concurrently; prove stock releases once.
3. Design stable `paymentAttemptId` usage when the provider times out.
4. Deduplicate webhooks and handle out-of-order events.
5. When the provider captured funds yet Order hasn't confirmed, describe reconciliation/void/refund.

### D. Testing and Operations

1. Run 100 attempts with the same key and 100 distinct keys on a small pool.
2. Measure idempotency hit rate, pending age, and actual business effects.
3. Determine ledger retention from queue replay windows and business lifecycles.
4. Write a runbook for Reservations stuck `PENDING` past deadline.
5. Build a fault-injection test for commit succeeded with lost response.

## 36. Common Misconceptions

| Misconception | Issue | Prevention |
|---|---|---|
| Driver retryable writes make the API idempotent | Doesn't cover multi-command flows or external side effects | Business keys + durable outcomes |
| `SET` same value is enough | Can emit duplicate events/emails | Define full business outcomes |
| Having a unique marker eliminates races | Effects on other records still have crash windows | Atomic boundaries / recovery |
| `GET` missing then `INSERT` is safe | Two workers can both see missing | Unique / conditional inserts |
| Conditional decrements cannot repeat | One intent can deduct multiple times while stock remains | Deduplicate by intent |
| Identical payloads mean the same intent | Could be two distinct orders | Stable intent IDs |
| Returning success for old key with new payload | Hides quantity/content conflicts | Fingerprint checks |
| Timeout means rollback | Write may have committed | Query / reconcile |
| Event ID also serves as ordering sequence | Dedup doesn't stop old events overwriting newer state | Aggregate versions |
| Outbox gives exactly-once delivery | Publisher can redeliver | Inbox / idempotent consumers |
| TTL deleting a hold restores stock | No business compensation ran | Conditional transitions |
| Redis atomic scripts survive all crashes durably | Persistence/replication differ from atomicity | Verify durability contracts |
| Lease TTL eliminates stale workers | Old workers can still write | Source-side fencing/CAS |
| LWW protects paid states | Timestamps don't understand business rules | State machines / versions |
| A few minutes of dedup TTL covers all replays | Events can replay hours later | Lifecycle-based retention |
| HTTP `DELETE` refunds quota once automatically | Internal handler might credit repeatedly | Release ledgers |
| Payment inside transaction rolls back with DB | Provider isn't in the DB transaction | Separate workflows/idempotency |

## 37. Self-Check Questions

1. How does state idempotency differ from returning identical response bytes?
2. Why don't two requests with identical payloads necessarily represent the same intent?
3. Why must keys scope by tenant and operation?
4. How should fingerprints use canonical representations?
5. Why does non-atomic check-then-act cause races?
6. Unique keys stop duplicates, so why don't they stop overselling?
7. How do `$set` and `$inc` differ under retries?
8. CAS/versions prevent lost updates, but do they prevent duplicate intents automatically?
9. Why might a result ledger need to persist `REJECTED` too?
10. What state does a crash between a `PENDING` marker and a decrement leave behind?
11. What risk arises when a Redis dedup key's TTL expires?
12. Does Cassandra `IF NOT EXISTS` create multi-partition atomicity?
13. How do driver transaction tokens differ in lifecycle from business IDs?
14. How do Inbox and Outbox solve different parts of messaging?
15. What distinct goals do Event IDs and aggregate versions serve?
16. Why must `paymentAttemptId` stay stable across timeouts?
17. How do Cancel and Expire avoid releasing twice?
18. Is TTL an exact business timer?
19. Does a network timeout prove commit didn't happen?
20. Should an API return the stored decision or current state on replay?
21. Why does testing the same key differ from testing many keys on one pool?
22. Which metrics track intents vs. attempts?
23. Why separate business rejections from transaction aborts?
24. When is it safe to purge old idempotency ledgers?
25. Which sources must an `UNKNOWN`-handling runbook inspect?

## 38. Summary

**Idempotent operations** mean the same **business intent** never creates extra effects beyond the contract even if requests, messages, or workers execute multiple times. Achieving this requires stable intent IDs, payload fingerprints, uniqueness and state guards, plus durable outcomes separating **not executed, executed, and unknown**.

Key principles:

- **Idempotency key + fingerprint** separates retries from new requests or altered payloads.
- **Conditional updates/CAS** protect invariants when distinct intents contend on the same resource.
- **Result ledgers and effects** need a shared consistency boundary for once-only decisions; otherwise use durable workflows, compensation, and reconciliation.
- **State machines, aggregate versions, Outbox/Inbox** defend against replays and reordering.
- **Payments/external providers** need dedicated keys and must stay outside retryable transaction callbacks.
- **Retention** must span retry/replay windows and business lifecycles.
- **Concurrency tests and fault injection** must verify committed effects, not just HTTP statuses.

Good design is not one that never receives duplicate requests. It is one that **tolerates repetition while preserving invariants, returns consistent decisions, never deducts/refunds/charges twice, and recovers cleanly from failures**.
