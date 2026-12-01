# Guarantee Boundaries When Applications Interact With External Systems

In a NoSQL cluster, a consensus algorithm can help nodes agree on **who holds write authority, which records commit, and which order is accepted**. For example, a replica set can elect a new primary after a failure and continue confirming qualifying operations. Yet right after persisting an order to the database, the application may also have to **charge a card via a payment gateway, reserve stock in another service, generate a shipping label, send an email, update a search index, or upload a file to object storage**.

Those external systems **do not participate in the NoSQL database's consensus protocol**. A transaction committed in the database does not mean the payment gateway captured funds. An HTTP request timing out does not prove the external service did nothing. A worker holding a lock/lease in the database does not guarantee the old worker stops calling external APIs after its lease expires.

You must therefore distinguish two promises:

- **Internal guarantees:** what the database commits regarding atomicity, isolation, durability, log ordering, leader election, and quorums **within the resources it manages**.
- **End-to-end business guarantees:** what is allowed to happen as an operation crosses **database + message broker + external services + the real world**, amid network faults, retries, and failovers.

This lesson belongs to the **Consensus and Write Authority** chapter of the **Distributed NoSQL Databases** module and focuses on consensus boundaries when applications perform *external side effects*. We will establish patterns using **transactional outboxes, idempotency, inboxes, sagas, reconciliation, and fencing tokens** to bridge systems without pretending they belong to a single transaction.

> **Core principle:** consensus establishes **a valid decision inside the consensus boundary**. Ensuring an external action executes properly per business rules requires **coordination protocols and deduplication at the exact boundary where that action executes**.

---

## 1. A Real Business Transaction Crosses Many Boundaries

Suppose a customer buys a product:

```text
Application
   |
   +--> Orders DB (NoSQL replica set)
   |
   +--> Inventory Service
   |
   +--> Payment Provider
   |
   +--> Shipping API
   |
   +--> Email Service
   |
   +--> Search / Analytics
```

Each system may maintain its own database, quorums, logs, transactions, and retries. Never assume they commit together simply because the application writes:

```text
saveOrder();
reserveInventory();
chargeCard();
sendEmail();
```

### 1.1. Three Facts That Must Be Separated

1. **The order was persisted in Orders DB:** a fact about internal database state.
2. **The payment provider accepted a charge request:** a fact from the payment system.
3. **The customer actually received the email or parcel:** a fact in the mail system and the physical world.

The first fact does not prove the other two. Even an HTTP `200 OK` from an email service may confirm only **request acceptance**, not delivery to the recipient's inbox.

### 1.2. Classifying Side Effects

| Operation type | Example | Fully reversible? |
| --- | --- | --- |
| Internal write | Update order status | Can use transactions / new state writes |
| Write to another database | Create reservation in Inventory DB | Needs coordination protocol; not atomic by default |
| Payment API call | Capture funds | A refund is a **new action**, not erasing capture history |
| Email / SMS | Send order confirmation | Cannot "recall" an already-delivered message |
| Shipment dispatch | Create shipment / pick stock | Can cancel before dispatch, hard to undo once shipped |
| Object storage write | Upload file and store metadata | Can delete file, yet must handle orphans/disconnects |
| Cache / search update | Sync read model | Usually rebuildable, yet lags and sees out-of-order events |

Reversibility determines whether to use transactions, reservations, sagas, reconciliation, or manual workflows.

---

## 2. What Does Consensus Guarantee—and Where Does It Stop?

Protocols like Raft/Paxos or database-specific replication/election mechanisms let participating members agree on decisions or write histories under their own models.

A system may provide:

- A **valid leader/primary** during a point in time or tenure per protocol.
- **Log ordering** of accepted mutations.
- **Commit / majority acknowledgments** under configured rules.
- **Failover** enforcing rules that never accept histories violating the protocol.
- **Recovery** from valid logs/snapshots.
- Defined read consistency and transaction isolation levels.

Not every NoSQL system provides all of these or uses the same mechanics. Read the exact contract per API and version.

### 2.1. Scope of a Committed Decision

```mermaid
flowchart LR
    A[Client] --> B[Orders DB leader]
    B --> C[Replica 1]
    B --> D[Replica 2]
    B --> E{Quorum commit}
    E --> F[Order saved in DB]
    F --> G[Payment API]
    F --> H[Shipping API]
```

**Orders DB**'s quorum includes only the members of Orders DB's protocol. `Payment API` and `Shipping API` do not become voters in the order transaction merely because they run after the commit step.

### 2.2. Four Questions to Ask Separately

| Question | Relevant mechanism |
| --- | --- |
| Who has authority to write to Orders DB? | Elections, leader leases/terms, consensus |
| Which writes does the database declare committed? | Replication protocol, write concern, transactions |
| Did the payment gateway execute the request? | Provider API, idempotency keys, webhooks/lookups |
| Did the overall workflow reach its final business state? | Saga/state machine, outbox, inbox, reconciliation |

**No single `w: "majority"` or `QUORUM` setting answers all four questions.**

---

## 3. What Counts as an "External System"?

A system lies **outside the transaction boundary** whenever the database running the transaction cannot **atomically commit/abort it under the same protocol**.

Examples:

- Another microservice with its own database.
- A message broker or event bus not enlisted in Orders DB's transaction.
- A payment gateway accessed over HTTP.
- A search engine maintaining a separate index.
- Object storage and CDNs.
- Email/SMS/push providers.
- Legacy systems, ERPs, or accounting software.
- Physical devices: receipt printers, door locks, vending machines.
- Blockchains or other distributed networks, when the app submits a transaction and awaits confirmation there.

**"Same company" does not mean "same transaction."** Two MongoDB collections inside one deployment supporting transactions differ completely from two independent MongoDB deployments owned by separate services.

### 3.1. Adding an HTTP Call Already Crosses the Boundary

```java
// Illustrates the idea; not a safe transaction example.
@Transactional
public void checkout(Order order) {
    orderRepository.save(order);
    paymentClient.charge(order.paymentRequest());
}
```

A transaction annotation controls database writes configured by the framework; it **does not automatically enlist an HTTP payment provider**.

If the provider captures funds and the DB transaction then rolls back, money **may still have been charged**.

---

## 4. "Dual Write" Is the Core Problem

A *dual write* occurs when one business operation must write or trigger effects across **two independent systems**, such as DB and broker, DB and payment, or DB and search index.

A natural-looking plan:

```text
1. Write DB
2. Send event to broker
```

Yet a failure window sits between the two steps:

```text
DB commit succeeded
        |
        X process crashes before publishing event
```

Result: DB holds the order, while the broker knows nothing about it.

Reversing the order:

```text
1. Publish event
2. Write DB
```

opens a different window:

```text
Event publish succeeded
        |
        X DB commit failed
```

Consumers receive an event for an order whose source state was never committed.

### 4.1. Two-Step Failure Matrix

| Step A | Step B | Consequence |
| --- | --- | --- |
| DB commit OK | Broker publish OK | Temporarily reaches goal |
| DB commit OK | Broker publish FAIL/crash | **Missing event** |
| Broker publish OK | DB commit FAIL | **Orphan event** |
| Both time out | Unclear what happened | Must look up and deduplicate |
| Duplicate publish on retry | Consumers receive multiple events | Requires idempotency/inbox |

### 4.2. Adding Replicas Does Not Close the Failure Window

Orders DB having three or five replicas does not make an independent message broker **automatically know** an order committed. Likewise, the broker's own replication does not guarantee Orders DB's commit.

This is not just "the database isn't consistent enough"; it is **missing a protocol bridging two transaction boundaries**.

---

## 5. Why Not Call External APIs Inside a Long Transaction?

One attempt to fix dual writes:

```text
BEGIN DB TRANSACTION
  Save order
  Call payment provider over HTTP
  Update order status
COMMIT DB TRANSACTION
```

This still **does not create atomicity with the payment provider**.

### 5.1. Failure Cases That Remain

- Provider captures funds, DB commit fails.
- Provider captures funds, connection times out so client thinks it failed.
- Provider takes 30 seconds, holding transaction resources/versions/locks open.
- Network partition causes transaction timeout or abort.
- Transaction retry re-executes code and **charges a second time** without idempotency.
- A provider callback arrives before the transaction commits and cannot find the order.

### 5.2. Operational Cost

Long transactions increase:

- Lock contention or write conflicts.
- MVCC snapshot/transaction history retention.
- Held connections and memory.
- Timeout/abort probability.
- Tail latency for unrelated requests.

**A DB transaction should stay focused on changes within DB scope.** External side effects belong to durable state and workers unless a genuine distributed transaction protocol is supported.

---

## 6. Timeouts Create an "Unknown Outcome" State

Suppose an application sends `POST /payments/capture`:

```text
App -----------------> Payment Provider
    request captured       |
                           v
                      Capture succeeded
                           |
App <------- X -------- response lost on network
```

The app sees a timeout, yet the provider **may have captured the funds**.

Never infer:

```text
Timeout => charge did not occur
```

Similarly, a NoSQL write-concern timeout does not always prove a write **failed to apply**. Distinguish:

- **Definite failure:** request rejected before any effect, backed by a trustworthy signal.
- **Definite success per contract:** valid confirmation received.
- **Unknown outcome:** request may have executed without a confirmed reply.

### 6.1. Business State Should Reflect Uncertainty

```text
PAYMENT_PENDING
     |
     +----> PAYMENT_CONFIRMED
     |
     +----> PAYMENT_REJECTED
     |
     +----> PAYMENT_UNKNOWN -> reconciliation/lookup
```

`UNKNOWN` is not "failed." Failing to separate them leads to double charges or wrongful refunds.

### 6.2. Retry Rule

For operations with side effects, **never resend as a new operation**. Use a **stable idempotency key**, query status, or call the provider's lookup API if available.

---

## 7. Do Not Promise "Exactly Once" Solely Because of Consensus

Messaging systems generally provide one or more of these delivery models:

| Model | General meaning | Risk |
| --- | --- | --- |
| **At-most-once delivery** | May drop messages, avoids redelivering | Missing required side effects |
| **At-least-once delivery** | Redelivers until ACK conditions hold | Consumers may receive duplicates |
| **Exactly-once within supported scope** | Protocol/transaction guarantees inside bounded pipelines | Does not automatically extend to external HTTP/providers |

If a broker advertises **exactly-once processing** between its input log and its own output topic/state, that does not mean **an email can never be sent twice**.

### 7.1. "One Event" Can Still Have Multiple Executions

```text
Worker receives event E
        |
        v
Calls provider -> succeeds
        |
        X worker dies before ACKing event
        |
        v
Broker redelivers event E
        |
        v
Another worker calls provider again
```

At-least-once delivery is a sound design to avoid dropping work, yet **must pair with duplicate-safe side-effect handling**.

### 7.2. Exactly-Once Business Effects Need More Conditions

Separate:

1. **One logical request** identified by a stable ID.
2. **Multiple deliveries/attempts** permitted to happen.
3. **Provider** enforcing deduplication within a suitable scope.
4. **Application** learning the final outcome, even when responses drop.

If a provider **supports neither idempotency nor outcome lookup**, you cannot unconditionally promise external effects happen exactly once across all network faults.

---

## 8. Idempotency: The Most Important Tool at External Boundaries

An operation is **idempotent** when repeating the same logical request causes no additional unintended side effects beyond the first execution.

### 8.1. Identifying the Logical Operation

Suppose a customer clicks "Pay" once:

```text
orderId = order-1001
paymentAttemptId = pay-order-1001-capture-1
idempotencyKey = pay-order-1001-capture-1
```

If the request times out, retries **keep using that exact `idempotencyKey`**. A genuinely new payment attempt must receive a distinct identity per domain rules.

### 8.2. Idempotency Keys Must Propagate Across Layers

```text
HTTP client request
      |
      v
Order API: requestId
      |
      v
Outbox event: eventId + paymentAttemptId
      |
      v
Worker retry: same paymentAttemptId
      |
      v
Payment provider: same idempotencyKey
```

Never generate a new random ID on each retry, as that turns one logical operation into multiple distinct charges for the provider.

### 8.3. Define Key Scope Explicitly

A key may need scoping by:

- Tenant / merchant account.
- Operation type: authorize, capture, refund.
- Order / payment attempt.
- Payload fingerprint or amount/currency.
- Provider's key retention duration.
- Behavior after both successes and failures.

If the same key arrives with a different amount, **detect the conflict** rather than silently treating two differing requests as the same valid charge.

### 8.4. Providers Have Retention Limits

Some APIs retain idempotency records only for a bounded window. Retries after that window expires may no longer deduplicate.

Thus provider-side idempotency **does not replace** internal ledgers/transaction IDs, reconciliation, and bounded retry policies.

---

## 9. Idempotency Does Not Mean Every Side Effect Is Reversible

Some effects are straightforward to make idempotent:

- `PUT object` to the same key with appropriate version preconditions.
- Creating a resource with a unique `externalRequestId`.
- Advancing state from version N to N+1 via compare-and-set.
- Consumers skipping already-processed event IDs.

Others are much harder:

- Sending real SMS/emails to users.
- Actuating physical hardware.
- Issuing bank transfers over rails lacking operation keys.
- Dispatching a parcel already handed to a courier.

For hard cases, you may need:

- Reducing duplicate risk via local guards.
- Supplying correlation/external IDs for lookup.
- Manual verification states when outcomes are unclear.
- Compensation policies or corrective notifications.
- Never advertising absolute guarantees when infrastructure cannot enforce them.

**Idempotency must be supported where the side effect happens**, or a single authoritative source must prevent duplicate invocations.

---

## 10. Transactional Outbox: Writing Decision and Send Intent Together

**Transactional outbox** closes the "DB committed yet event never published" gap by writing **business state and an outbox intent record** inside **the same local transaction**.

```mermaid
sequenceDiagram
    participant App as Order API
    participant DB as Orders NoSQL
    participant Relay as Outbox relay
    participant Broker as Message broker
    participant Worker as External worker
    App->>DB: Transaction: save order + outbox event
    DB-->>App: Commit
    Relay->>DB: Read pending outbox
    Relay->>Broker: Publish event E
    Broker-->>Relay: Ack
    Relay->>DB: Mark E published
    Broker->>Worker: Deliver E (may repeat)
```

The goal is **zero gap between committing the order and persisting the intent to emit an event**, within the transaction scope supported by the database.

### 10.1. What an Outbox Guarantees

- If the DB transaction aborts, **no outbox event commits** for that order.
- If the transaction commits, **the publish intent persists durably alongside the order** per chosen durability.
- If the relay crashes before publishing, the next run still finds the event to retry.
- If the relay crashes after publishing yet before marking sent, the event may **publish again**.

Hence outboxes normally produce **at-least-once publishing**, not automatic end-to-end exactly-once.

### 10.2. What an Outbox Does Not Guarantee

- That the broker never delivers duplicates.
- That the payment provider never charges twice.
- That all consumers process in order.
- That events finish within SLO if the relay stops.
- That transactions span multiple databases.
- That external side effects roll back alongside Orders DB.

**Outboxes close the lost-intent gap; they do not eliminate idempotency needs at consumers and providers.**

---

## 11. Designing Outbox Records

Sample document:

```json
{
  "_id": "event-order-1001-created-v1",
  "aggregateType": "Order",
  "aggregateId": "order-1001",
  "aggregateVersion": 1,
  "type": "OrderCreated",
  "status": "READY",
  "payload": {
    "orderId": "order-1001",
    "tenantId": "tenant-a",
    "totalMinorUnits": 125000
  },
  "attempts": 0,
  "createdAt": "2026-11-14T08:00:00Z",
  "nextAttemptAt": "2026-11-14T08:00:00Z"
}
```

### 11.1. Essential Fields

| Field | Role |
| --- | --- |
| `eventId/_id` | Unique identifier for event deduplication |
| `aggregateId` | Owning order/resource |
| `aggregateVersion` | Tracks per-aggregate change order |
| `type` | Classifies consumer action |
| `payload` | Minimal data needed by consumers |
| `status` | `READY`, `IN_FLIGHT`, `SENT`, `RETRY`, `DEAD`… |
| `attempts` | Tracks retry count |
| `nextAttemptAt` | Backoff and delayed retry scheduling |
| `leaseUntil` | Allows work reclamation if a worker dies |
| `correlationId` | Traces the entire request flow |
| `idempotencyKey` | Identifies logical external effect (may differ from event ID) |

### 11.2. Event Versioning and Schema Evolution

Events sitting in an outbox may be consumed after an application upgrade. Consumers need schema versions, backward compatibility, or migration rules.

Never pack sensitive card numbers or secrets into payloads merely to "make events self-contained."

### 11.3. Outbox Retention and Cleanup

Do not purge `SENT` records too early if consumers, deduplication, or audits reference them. Conversely, keeping every payload forever increases storage and security exposure. Set retention per SLAs, replay needs, and data governance.

---

## 12. MongoDB Hands-On: Saving Order and Outbox in One Transaction

This example uses **`mongosh` on a replica set or sharded cluster supporting transactions**. Never run in production; database `nosql_external_effect_lab` is solely for lab practice.

### 12.1. Preparing Collections and Indexes

```javascript
const lab = db.getSiblingDB("nosql_external_effect_lab");

lab.orders.createIndex(
  { tenantId: 1, clientRequestId: 1 },
  { unique: true }
);

lab.outbox.createIndex({
  status: 1,
  nextAttemptAt: 1,
  createdAt: 1
});
```

A unique index on `(tenantId, clientRequestId)` prevents a logical order from being created twice under the same key in this example scope.

### 12.2. Writing Both Order and Event in One Transaction

```javascript
const conn = db.getMongo();
const session = conn.startSession({
  causalConsistency: false
});
const sdb = session.getDatabase("nosql_external_effect_lab");

const requestId = "req-1001";
const orderId = "order-1001";
const eventId = "event-order-1001-created-v1";
const now = new Date();

try {
  session.startTransaction({
    readConcern: { level: "snapshot" },
    writeConcern: { w: "majority" }
  });

  sdb.orders.insertOne({
    _id: orderId,
    tenantId: "tenant-a",
    clientRequestId: requestId,
    status: "PENDING_PAYMENT",
    totalMinorUnits: 125000,
    createdAt: now,
    version: 1
  });

  sdb.outbox.insertOne({
    _id: eventId,
    aggregateType: "Order",
    aggregateId: orderId,
    aggregateVersion: 1,
    type: "OrderCreated",
    status: "READY",
    attempts: 0,
    nextAttemptAt: now,
    createdAt: now,
    payload: {
      tenantId: "tenant-a",
      orderId: orderId,
      totalMinorUnits: 125000
    }
  });

  session.commitTransaction();
  print("Order + outbox committed");
} catch (error) {
  print("Transaction needs resolution: " + error.message);
  // Abbreviated example: real applications must handle
  // TransientTransactionError and UnknownTransactionCommitResult
  // per driver/version docs; never blind-retry side effects.
  try { session.abortTransaction(); } catch (_) {}
} finally {
  session.endSession();
}
```

**Both inserts execute inside one MongoDB transaction.** If an operation aborts validly, half of the transaction is never committed.

### 12.3. Inspecting Lab Data

```javascript
printjson(
  lab.orders.findOne({ _id: "order-1001" })
);

printjson(
  lab.outbox.findOne({
    _id: "event-order-1001-created-v1"
  })
);
```

Once the transaction commits, both the order and the outbox event appear together under matching read concerns.

### 12.4. Unknown Commit Results

If `commitTransaction()` fails with an `UnknownTransactionCommitResult` label, **never assume the transaction definitely failed**. Follow driver guidance for commit retries and reconciliation.

If the client retries checkout, `clientRequestId` must remain identical. The unique index prevents creating a second order for the same logical request; the app should read the existing outcome by that key and verify payload equality rather than "catching `DuplicateKey` and assuming success."

---

## 13. Outbox Relay: Claiming Work Does Not Mean Exactly Once

A relay typically:

1. Picks an event in `READY`.
2. Marks it `IN_FLIGHT` with a lease.
3. Publishes or calls an external worker.
4. Receives an ACK.
5. Marks `SENT`.
6. On failure, sets `RETRY` or lets the lease expire so another worker can reclaim it.

### 13.1. Illustrative Atomic Claim

```javascript
const lab = db.getSiblingDB("nosql_external_effect_lab");

const now = new Date();
const workerId = "relay-01";

const claimed = lab.outbox.findOneAndUpdate(
  {
    $or: [
      {
        status: { $in: ["READY", "RETRY"] },
        nextAttemptAt: { $lte: now }
      },
      {
        status: "IN_FLIGHT",
        leaseUntil: { $lt: now }
      }
    ]
  },
  {
    $set: {
      status: "IN_FLIGHT",
      claimedBy: workerId,
      leaseUntil: new Date(now.getTime() + 30000)
    },
    $inc: {
      attempts: 1,
      claimVersion: 1
    }
  },
  {
    sort: { createdAt: 1 },
    returnDocument: "after"
  }
);

printjson(claimed);
```

This is a **single-collection claim pattern**, omitting actual publishing and ACKs. Production relays also handle lease duration, clock skew, visibility timeouts, monitoring, retries, and per-tenant outbox fairness.

### 13.2. Duplicate Publish Window Still Exists

```text
Relay calls Payment API -> SUCCESS
Relay crashes before writing SENT
Lease expires
Another relay claims event
Another relay calls Payment API again
```

An atomic local claim **does not prevent duplicate external effects** if the provider lacks idempotency.

### 13.3. Guarding Status Updates With claimVersion

A worker should mark `SENT` only while still holding the matching claim:

```javascript
lab.outbox.updateOne(
  {
    _id: claimed._id,
    status: "IN_FLIGHT",
    claimVersion: claimed.claimVersion,
    claimedBy: workerId
  },
  {
    $set: {
      status: "SENT",
      sentAt: new Date()
    }
  }
);
```

The version guard prevents an old worker from overwriting **internal** progress after work was reclaimed. Yet it **does not stop the old worker from calling external APIs**: destination-side idempotency or fencing is still needed.

### 13.4. What Does `SENT` Mean?

Define statuses precisely:

- `PUBLISHED_TO_BROKER`: broker acknowledged receipt.
- `ACCEPTED_BY_PROVIDER`: provider accepted the request.
- `EXTERNAL_EFFECT_CONFIRMED`: evidence confirms the external effect completed.
- `BUSINESS_CONFIRMED`: all business preconditions satisfied.

Lumping all of these into `SENT` misleads operators into thinking an order was paid just because the broker accepted a message.

---

## 14. Inbox and Consumer Idempotency

On the consumer side, an **inbox/deduplication record** tracks whether an event was already processed within a scope.

Example key:

```text
(processorName, eventId)
```

Document:

```json
{
  "_id": "inventory-worker|event-order-1001-created-v1",
  "processor": "inventory-worker",
  "eventId": "event-order-1001-created-v1",
  "status": "DONE",
  "processedAt": "2026-11-14T08:01:00Z"
}
```

### 14.1. Atomic Inbox + Local State Change

If the consumer updates **its own database** and that DB supports transactions, write:

```text
BEGIN LOCAL TRANSACTION
  IF inbox key already exists -> return prior result
  Apply inventory reservation
  Insert inbox key/result
COMMIT
```

Redelivering the event will not create **an extra internal reservation** within that transaction boundary, provided the key/constraint check executes atomically.

### 14.2. Write Inbox Before or After External Calls?

Writing `DONE` **before** calling the provider and then crashing drops the work entirely.

Calling the provider **before** writing `DONE` and then crashing risks duplicate calls.

This is the dual-write problem again. An inbox deduplicates **inside the consumer's database**, whereas external calls still need idempotency, correlation lookups, or coordination protocols.

### 14.3. Inbox Retention

If a broker replays old messages after inbox keys expire, consumers can reprocess them. Align retention with replay horizons, audits, and key scope—never assume infinite deduplication with a few-hour TTL.

---

## 15. Can CDC and Log Tailing Replace an Outbox?

**Change Data Capture (CDC)** observes committed mutations from a database log/change stream and emits events downstream.

Two common patterns:

1. **Transactional outbox + CDC:** business data and outbox commit together; CDC turns outbox rows/documents into events.
2. **Direct CDC from business collections:** observes changes on orders/customers to build projections or events.

### 15.1. Advantages

- Application processes do not publish immediately post-commit.
- Reuses log pipelines and checkpoints.
- Reduces polling queries.

### 15.2. Limitations

- CDC connectors can lag or restart, emitting duplicate events.
- Log retention and resume tokens require management.
- Schema changes can break connectors or consumers.
- Raw data mutations do not always carry full **business intent** (e.g., distinguishing `OrderCancelledByUser` from `OrderCancelledByFraud`).
- Reading events and checkpointing offsets still face crash/replay races.
- CDC does not automatically make HTTP providers idempotent.

### 15.3. Polling Outbox vs. CDC Outbox

| Criterion | Polling | CDC |
| --- | --- | --- |
| Event source | Query `outbox` collection | Committed change log/stream |
| Cost | Queries/indexes and worker scheduling | Log connector and checkpoints |
| Latency | Depends on polling interval/load | Depends on pipeline and lag |
| Reprocessing | Leases/statuses/retries | Offsets/resume/replay |
| Shared risk | Duplicate publishes, worker crashes | Duplicate deliveries, log retention |
| External side effects | Still need idempotency | Still need idempotency |

Neither option turns a local DB and an external provider into one atomic transaction.

---

## 16. Event Ordering and Aggregate Versions

Suppose an order transitions through:

```text
v1: CREATED
v2: STOCK_RESERVED
v3: PAYMENT_AUTHORIZED
v4: CANCELLED
```

Because consumers run concurrently, `v4` can arrive before `v3`. A consumer blindly applying whichever event arrived last could "revert" the order from `CANCELLED` back to `PAYMENT_AUTHORIZED`.

### 16.1. Monotonic Versioning

A projection can store `lastAppliedVersion` and accept events only when they **respect order**.

```javascript
// CAS concept for a per-aggregate projection.
db.orderViews.updateOne(
  {
    _id: "order-1001",
    version: 3
  },
  {
    $set: {
      status: "CANCELLED",
      version: 4
    }
  }
);
```

If `v2` arrives after the projection reached `v4`, never overwrite with `v2` data.

### 16.2. Checking `>` Alone Is Not Always Enough

If a projection must apply **every step** to maintain inventory deltas, accepting only the highest version can skip critical intermediate effects.

Two approaches:

- **State replacement projections:** apply the latest full state snapshot with a version guard.
- **Event-sourced delta projections:** require strict ordering, gap detection, and replay/repair when versions are missing.

Know whether your consumer handles **state snapshots** or **delta events**.

### 16.3. Global Ordering Is Expensive and Rarely Needed

Most business logic only requires ordering per **order, account, tenant, or resource**. Pick broker partition/ordering keys per aggregate and combine with version checks.

Enforcing a single global order across all events creates a bottleneck.

---

## 17. Sagas: Coordinating a Business Process Across Systems

When an ACID transaction across services is impossible, a **saga** splits the workflow into explicit stateful steps with **compensating actions** when needed.

Order example:

```text
CREATE_ORDER
     |
     v
RESERVE_STOCK
     |
     v
AUTHORIZE_PAYMENT
     |
     v
CONFIRM_ORDER
```

If authorization fails, the system **releases stock** and transitions the order to `PAYMENT_FAILED`, rather than pretending the whole flow rolled back like a DB transaction.

### 17.1. Choreography vs. Orchestration

| Approach | Characteristics | Cost / risk |
| --- | --- | --- |
| **Choreography** | Services listen to events and trigger next steps | Harder to see full flow; risk of cycles or out-of-order steps |
| **Orchestration** | A central coordinator/state machine drives steps | Coordinator must be durable, recoverable, and non-bottlenecked |
| **Hybrid** | Coordinator for core steps, events for read models | Requires clear ownership contracts |

### 17.2. Sagas Do Not Make Everything Atomic

While `STOCK_RESERVED` and `PAYMENT_PENDING`, services may observe intermediate states. That is **valid** when business rules define the state machine and forbid shipping before valid payment.

### 17.3. Compensation Does Not Turn Back Time

`refund(payment)` is a new transaction that can fail or incur fees; it does not erase the original capture. `sendCorrectionEmail()` does not unsend the earlier email.

Therefore sagas must define **completion states, failed compensations, and final reconciliation**, not arbitrary `undo()` calls.

---

## 18. Case Study: Orders and Payments

Suppose the system includes:

- Orders DB (MongoDB replica set).
- Inventory Service with its own database.
- Payment Provider over HTTPS.
- Shipping Service.
- Event broker and outbox relay.

### 18.1. A Verifiable State Machine

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> STOCK_PENDING
    STOCK_PENDING --> STOCK_RESERVED
    STOCK_PENDING --> OUT_OF_STOCK
    STOCK_RESERVED --> PAYMENT_PENDING
    PAYMENT_PENDING --> PAYMENT_AUTHORIZED
    PAYMENT_PENDING --> PAYMENT_UNKNOWN
    PAYMENT_PENDING --> PAYMENT_REJECTED
    PAYMENT_UNKNOWN --> PAYMENT_AUTHORIZED
    PAYMENT_UNKNOWN --> PAYMENT_REJECTED
    PAYMENT_AUTHORIZED --> CONFIRMED
    PAYMENT_REJECTED --> RELEASING_STOCK
    RELEASING_STOCK --> FAILED
    CONFIRMED --> SHIPPING_PENDING
    SHIPPING_PENDING --> SHIPPED
```

This is an illustrative model; real systems also handle cancellations, timeouts, partial captures, fraud reviews, authorization releases, and additional compensations.

### 18.2. Core Invariants

1. One `clientRequestId` creates at most **one logical order**.
2. Never confirm beyond available inventory.
3. One `paymentAttemptId` is never captured twice unintentionally.
4. Never mark `PAID` just for successfully sending a message to the broker.
5. Never ship without a valid payment state.
6. Retrying after timeouts never creates uncontrolled new resources.
7. Every `UNKNOWN` state has a reconciliation path.
8. Stale events and callbacks never regress state.

### 18.3. `PENDING` Can Be a Valid Response

If the payment API disconnects, checkout need not immediately return `FAILED`. It can return:

```json
{
  "orderId": "order-1001",
  "status": "PAYMENT_PENDING",
  "message": "Request is being verified"
}
```

Claiming `CONFIRMED` before valid payment/inventory proof creates false promises.

---

## 19. Happy Path With Outbox and Provider Idempotency

A suggested flow:

```text
1. Client sends checkout(requestId=R).
2. Order API transaction:
      - create order PENDING_STOCK
      - write outbox ReserveStockRequested with eventId E1.
3. Outbox relay sends E1 via broker.
4. Inventory worker holds stock with stable reservationId.
5. Inventory saves result and emits StockReserved.
6. Order coordinator transitions state, writes PaymentRequested (E2).
7. Payment worker calls provider with fixed paymentAttemptId.
8. Provider confirms authorize/capture per contract.
9. Coordinator saves PaymentAuthorized/PaymentCaptured.
10. Order transitions to CONFIRMED and writes notification outbox.
11. Email/shipping consumers run asynchronously.
```

### 19.1. Transaction Boundaries

Each local step runs its own transaction in its owning database. Cross-service state is maintained via **events, messages, idempotency, state transitions, and reconciliation**, not a single local transaction stretching from step 1 to 11.

### 19.2. Customer Confirmation Point

Product and engineering must agree whether the API returns `ORDER_CREATED`, `STOCK_RESERVED`, `PAYMENT_AUTHORIZED`, or `CONFIRMED` at each point.

Never label a call "succeeded" if it merely **queued an event** while promising the customer **payment succeeded**.

---

## 20. When Payment Fails: Compensation and Recovery

Scenario:

```text
Stock reserved OK
Payment declined
```

Flow:

```text
PaymentRejected
   |
   v
ReleaseStockRequested
   |
   v
StockReleased
   |
   v
Order = FAILED
```

### 20.1. Compensation Itself Can Fail

If Inventory Service is temporarily offline, `ReleaseStockRequested` waits and the reservation remains held.

Use states like `RELEASE_PENDING`, retries, deadlines, and reconciliation instead of marking `FAILED_CLEAN` before stock is actually released.

### 20.2. Already-Captured Funds Cannot Simply "Roll Back"

If funds were captured yet stock allocation failed, a refund is needed. Refunds need their own **`refundAttemptId`** and outcome tracking:

```text
PAYMENT_CAPTURED
STOCK_FAILED
REFUND_PENDING
REFUND_CONFIRMED
```

If the refund times out, `REFUND_UNKNOWN` triggers lookup/reconciliation. Never blindly create a brand-new refund.

### 20.3. Not Everything Auto-Compensates

Irreversible side effects may require **human intervention**—such as dispatched parcels, legal emails already sent, or disputed charges. Workflows need exception-handling branches instead of infinite retries.

---

## 21. Reservations and TCC: Holding Resources Before Confirming

Another technique is **Try–Confirm–Cancel (TCC)**:

1. **Try:** temporarily reserve resources under a reservation ID.
2. **Confirm:** transition the reservation to committed.
3. **Cancel:** release if the workflow fails.

Seat example:

```text
AVAILABLE
   |
   v
HELD(reservationId=R, expiry=T)
   |
   +--> CONFIRMED
   |
   +--> EXPIRED / CANCELLED
```

### 21.1. Safety Conditions

- No two active valid reservations claim the same resource.
- Confirm/cancel runs conditionally against state/version.
- Retries with the same ID return consistent results.
- Expiry uses an appropriate time/authority source.
- Confirming after hold expiry must fail or follow explicit policy.
- Stale callbacks must not confirm a superseded reservation.

### 21.2. TCC Is Not Free

Every participant must **expose Try, Confirm, and Cancel APIs**, persist state, and handle expiration. If a provider only offers "send email now" or "wire funds now," you cannot turn it into TCC simply by renaming functions.

### 21.3. Consensus Still Applies Per Participant

Inventory may use quorums to grant a unique reservation; Orders DB may use quorums to persist coordinator state. Yet TCC **does not become an atomic transaction spanning both clusters**.

---

## 22. Should You Use Two-Phase Commit (2PC)?

**Two-phase commit** coordinates transactions across participants **capable of preparing and committing/rolling back**.

Concept:

```text
Coordinator
   |
   +--> Participant A: PREPARE?
   +--> Participant B: PREPARE?
   |
   +--> If all YES:
   |        COMMIT
   |
   +--> If any NO:
            ABORT
```

### 22.1. When to Consider It

- Participating systems genuinely support a compatible distributed transaction protocol.
- The coordinator is durable with a recovery log.
- Latency and availability fit the workload.
- The transaction excludes irreversible external effects.

### 22.2. Limitations

- Can hold locks/resources open longer.
- Coordinator failure can leave participants in-doubt awaiting recovery.
- Network partitions stall transactions.
- Requires handling heuristic outcomes and platform constraints.
- Most HTTP/SaaS APIs lack `PREPARE`/`COMMIT`/`ABORT`.

### 22.3. Consensus Does Not Replace 2PC

Consensus can **replicate the coordinator's decisions or logs** for fault tolerance, yet participants still have to participate in the commit protocol.

Orders DB reaching majority does not make a Payment Provider accept `PREPARE`.

### 22.4. Do Not Overuse Distributed Transactions

Across microservices and third-party APIs, outbox + saga + idempotency are usually far more practical. Even so, do not claim 2PC is "always wrong": where resources support it and requirements demand strict atomicity, a distributed transaction protocol can fit a bounded scope.

---

## 23. Internal Leaders/Leases Cannot Stop Stale Workers From Acting Externally

Suppose worker A acquires a lease to process an order at 10:00. A pauses for GC or loses network; the lease expires; worker B acquires authority and continues.

```text
T0: Worker A acquires lease
T1: A pauses
T2: A's lease expires
T3: Worker B acquires new lease and writes state
T4: A wakes up, calls Shipping API with stale command
```

Database consensus guarantees only B holds authority **at T4**, yet it cannot **stop code already running inside process A from firing an HTTP request** if the Shipping API checks no ownership.

### 23.1. Why Distributed Locks Are Usually Insufficient

A lock/lease in Redis, MongoDB, or a coordination service can expire while its holder is paused. The old holder does not always learn in time that it lost the lease.

Never rely on:

```text
"Only one worker holds the lock, so there cannot be two side effects"
```

for unguarded external side effects.

---

## 24. Fencing Tokens: Write Authority Must Be Checked at the Target

A **fencing token** is a **monotonically increasing** ownership/order number issued per grant. Target systems reject requests carrying a token older than the highest token accepted for that resource.

Example:

```text
A receives fence=41
A pauses

A's lease expires
B receives fence=42
B sends write(resource=X, fence=42) -> ACCEPT

A wakes up
A sends write(resource=X, fence=41) -> REJECT
```

### 24.1. Mandatory Conditions

- Tokens come from a mechanism that **never duplicates or regresses** within the chosen fault model.
- Each resource/side effect **persists and checks tokens atomically**.
- Targets reject tokens lower than the highest accepted token.
- Separate ownership **fencing tokens** from business idempotency keys.
- Never check tokens solely inside the client process before calling the target.

### 24.2. External Resource Pseudocode

```text
function applyCommand(resourceId, token, commandId, payload):
    atomically at authoritative resource:
        if commandId already processed:
            return priorResult
        if token < lastAcceptedFencingToken(resourceId):
            reject STALE_OWNER
        validate business preconditions
        apply command
        persist lastAcceptedFencingToken(resourceId) = token
        persist commandId -> result
        return result
```

Token validation and effect must run inside the same **atomic boundary at the target**.

### 24.3. What If the Provider Lacks Fencing Token Support?

A typical email API has no `fencingToken` field and tracks no `lastAcceptedToken`. Database-only fencing then **cannot fully protect** the external side.

Rely on:

- Stable idempotency keys if supported by the provider.
- An authoritative service gateway enforcing deduplication and managing side effects.
- Avoiding concurrent workers when preventable.
- Reconciliation and manual resolution for unknown outcomes.
- Explicitly acknowledging risks that cannot be completely eliminated.

### 24.4. Fencing vs. Idempotency

| Tool | Solves |
| --- | --- |
| **Idempotency key** | Same logical operation submitted multiple times |
| **Fencing token** | Old worker/leader acting after newer ownership took over |
| **Optimistic version** | Overwriting newer state with stale state |
| **Lease** | Time-bounded authority; reduces normal-case contention |
| **Unique constraint** | Prevents duplicate records within defined scope |

A critical workflow may need **all of these mechanisms** at different layers.

---

## 25. Compare-and-Set Example When Completing Work

A worker processes event `E1` with `claimVersion=7`. Mid-API call, its lease expires and another worker claims `claimVersion=8`.

The old worker must never update the outbox matching `_id` alone:

```javascript
// Ownership bug: can overwrite the state of a newer claim.
db.outbox.updateOne(
  { _id: "E1" },
  { $set: { status: "SENT" } }
);
```

Instead:

```javascript
db.outbox.updateOne(
  {
    _id: "E1",
    claimVersion: 7,
    claimedBy: "worker-A",
    status: "IN_FLIGHT"
  },
  {
    $set: {
      status: "SENT",
      sentAt: new Date()
    }
  }
);
```

Once the claim moved to version 8, this update matches zero documents.

**Boundary:** this compare-and-set only stops A from **mutating state in MongoDB**. If A already called the Payment API and the provider lacks idempotency/fencing, the external effect can still occur. That is the boundary of internal consensus/transaction guarantees.

---

## 26. Webhooks/Callbacks: External Results Coming Back Are Tricky Too

Payment/shipping providers can deliver webhooks multiple times, out of order, or after the initial API timed out.

Example:

```text
T0: payment request P sent
T1: API timeout -> application stores UNKNOWN
T2: webhook PAYMENT_SUCCEEDED
T3: webhook PAYMENT_SUCCEEDED redelivered
T4: stale webhook PAYMENT_PROCESSING arrives late
```

### 26.1. Required Rules

1. **Authenticate webhooks:** signatures, secrets, timestamp/replay windows, and trusted channels per provider.
2. **Deduplicate event IDs** if supplied and stable.
3. **Correlate** with internal `paymentAttemptId`/`orderId`.
4. **Validate legal transitions** via state machines and versions.
5. Never let stale callbacks move state "backward."
6. When events look contradictory, **query provider state** if the API allows.
7. Return webhook ACKs per provider contract only after safe durable handling.
8. Persist audits for reconciliation and investigation.

### 26.2. Do Not Equate Arrival Order With Actual Event Order

A webhook arriving later may describe **an earlier event**. Order processing by provider event sequence/version or valid state transitions—not `receivedAt` alone.

### 26.3. Local Inbox for Callbacks

An Orders DB transaction can persist webhook inbox + order update together, preventing one callback from applying twice internally.

If the callback triggers sending another email, emit it via outbox/idempotency rather than calling directly inside the transaction.

---

## 27. Email and SMS: What Does "Send Exactly Once" Mean?

Email/SMS pass through distinct stages:

```text
Queued -> Accepted by provider -> Sent -> Delivered -> Read
```

Not every provider exposes all states or supports idempotency.

### 27.1. Acknowledgments Can Carry Narrow Meanings

`HTTP 202 Accepted` may confirm only **the provider accepted the request**, not that the user received the email.

Recording `emailDelivered=true` upon receiving 202 misrepresents state.

### 27.2. Reducing Duplicates With Notification IDs

Example:

```text
notificationId =
    order-1001|order-confirmed|v1
```

Workers send the same logical notification under one ID, deduplicating at the gateway/provider where supported. The application tracks `PENDING`/`SENT`/`UNKNOWN` and audit logs.

### 27.3. What If a Crash Happens Right After Sending?

If a provider lacks idempotent sends and message-ID lookup, crashing right after sending leaves the system unable to distinguish:

- Sent successfully, failed to record result.
- Not sent yet, failed to record result.

At that point there is a **real tradeoff** between missed notifications and duplicate notifications. Never promise "exactly-once email" backed only by a local `sent=true` flag.

---

## 28. Shipping and Irreversible Side Effects

Shipping APIs can:

- Create shipping labels.
- Schedule pickups.
- Dispatch warehouse fulfillment.
- Advance parcel tracking states.
- Notify third-party carriers.

A label may be voidable, yet a parcel handed to a carrier cannot simply be "undone."

### 28.1. Separate Commands From Real-World State

```text
SHIPPING_REQUESTED
SHIPPING_ACCEPTED
PICKED_UP
IN_TRANSIT
DELIVERED
```

Never transition to `SHIPPED` merely because an HTTP request was sent.

### 28.2. Reservation / Idempotency

Use a stable `shipmentRequestId` and persist the external tracking ID. Retries for the same request should look up already-created shipments before creating a new one.

### 28.3. Reconciliation Beats Infinite Retries

If a provider stays indeterminate for too long, querying status and moving to `MANUAL_REVIEW` is far safer than dispatching a duplicate parcel.

---

## 29. Object Storage: Two Places Storing One Resource

An application stores:

1. The actual file in object storage.
2. A metadata document in NoSQL.

No ordinary local transaction spans both `PUT object` and `INSERT metadata`.

### 29.1. PUT First, Metadata Second

```text
PUT object succeeded
DB insert failed
```

Result: **orphan object** with no metadata.

### 29.2. Metadata First, PUT Second

```text
DB metadata succeeded
PUT object failed
```

Result: metadata pointing to a **non-existent object**.

### 29.3. State Machine Pattern

```text
UPLOAD_REQUESTED
  |
  v
OBJECT_UPLOADED
  |
  v
METADATA_CONFIRMED
  |
  v
AVAILABLE
```

Derive deterministic object keys from stable upload IDs, persist `PENDING` states, and run jobs to clean orphans or recover missing objects.

### 29.4. Check Versions / Checksums

If a key can be overwritten, metadata can point to mismatched bytes. For critical data, persist object version/ETag/checksum per provider semantics and verify before marking `AVAILABLE`.

**Orders DB replication does not atomically synchronize object storage versions.**

---

## 30. Caches and Search Indexes: Are Eventual Projections Valid?

Updating an order in the DB and then updating a cache/search index separately is a dual write.

### 30.1. A Lagging Projection Is Not Necessarily a Business Bug

If search displays an old order status for a few seconds within SLO, that may be acceptable. However, **charging decisions** must never rely on stale search state to decide whether to collect payment.

### 30.2. Versioning Against Out-of-Order Events

Caches/projections can store `version`. Older events must never overwrite newer versions.

### 30.3. Permission Revocation Is a Critical Exception

If access to a document is revoked in the canonical DB while search still exposes it to unauthorized users, that is a security flaw. Enforce authorization gates at read time or strong suppression markers rather than trusting eventual reindexing alone.

### 30.4. Do Not Use Outboxes as a Substitute for Cache Invalidation Strategy

Outboxes prevent losing emit intents; you still need cache TTLs, invalidation, duplicate/out-of-order handling, and fallbacks during projection lag.

---

## 31. External Consistency and Stale Reads

An external dependency may itself be distributed and return stale data:

```text
Inventory primary: reserved=true
Inventory replica: reserved=false (lag)
```

Order service reads the lagging inventory replica, sees "unreserved," and submits another reservation. Without a conditional command at inventory's authority, duplicate allocations happen.

### 31.1. Each Service Must Guard Its Own Invariants

- Inventory service protects uniqueness/stock.
- Payment service/provider protects payment attempts.
- Orders DB protects order state transitions.
- Coordinators never publish states beyond verified evidence.

### 31.2. Do Not Expect Automatic Cross-Service Read-Your-Writes

An Orders DB session token usually **means nothing** to Inventory DB. If business workflows require cross-service causal visibility, pass correlation/event versions, watermarks, or use APIs with explicit guarantees.

### 31.3. Causal Order in Sagas

If `PaymentRequested` is valid only after `StockReserved`, the coordinator must persist that dependency. Brokers delivering messages out of order must never execute later steps against violated preconditions.

---

## 32. Retries, Backoff, and Circuit Breakers Must Be Business-Aware

A retry policy typically defines:

- Maximum retry attempts/duration.
- Exponential backoff with jitter.
- Concurrency limits.
- Circuit breakers during systematic provider outages.
- Dead-letter queues / quarantine for unprocessable messages.
- Reconciliation / triage paths.

### 32.1. Classifying Errors

| Error type | Handling |
| --- | --- |
| Definite validation error | Never blind-retry; fix payload/logic |
| Resolvable conflict | Re-read state, retry conditionally |
| HTTP 429 / rate limit | Backoff/jitter and retry budget |
| Transient HTTP 5xx | Retry with same idempotency key per contract |
| Timeout after side-effect request | **Unknown outcome**, lookup or idempotent retry |
| Provider final decline | Do not retry as a network error |
| Duplicate callback | Deduplicate, return ACK per protocol |
| Unsupported payload/schema | Quarantine / DLQ with controlled handling |
| Webhook auth/signature failure | Reject side effect, log/alert |

### 32.2. Never Retry Unboundedly at Every Layer

If the HTTP client retries 3 times, the worker 5 times, and the broker redelivers 4 times, total attempts multiply rapidly. Design **one primary retry-orchestration layer** sharing a budget and stable operation ID.

### 32.3. Circuit Breakers Do Not Replace Idempotency

Circuit breakers stop new requests to failing providers, yet **already-sent timed-out requests still hold unknown outcomes**. Once the breaker closes, resume with lookups or idempotent retries.

### 32.4. Dead-Letter Does Not Mean Done

An event moved to a DLQ needs investigation and resolution. Never mark an order `CONFIRMED` just because "no pending events remain in the main queue."

---

## 33. State Transitions Must Be Monotonic and Guarded by CAS

A state machine should enforce valid transitions, e.g.:

```text
PENDING_PAYMENT -> PAID
PENDING_PAYMENT -> PAYMENT_FAILED
PENDING_PAYMENT -> PAYMENT_UNKNOWN
PAYMENT_UNKNOWN -> PAID
PAYMENT_UNKNOWN -> PAYMENT_FAILED
```

Never let a stale callback transition `REFUNDED` back to `PAID` if business rules forbid it.

### 33.1. MongoDB Conditional Transition

```javascript
const lab = db.getSiblingDB("nosql_external_effect_lab");

const result = lab.orders.updateOne(
  {
    _id: "order-1001",
    status: "PENDING_PAYMENT",
    version: 1
  },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
);

printjson({
  matched: result.matchedCount,
  modified: result.modifiedCount
});
```

This is an illustrative document-level guard; real applications also verify payment proof from the provider, amount/currency, idempotency, and emit state-change events transactionally if needed.

### 33.2. Never Use Late-Arriving Events as an Unconditional Source of Truth

A `PaymentAuthorized` event can arrive late after an order was canceled and authorization voided. Check current business state and define how late events are handled rather than reviving canceled orders automatically.

---

## 34. Observability: Track Both Kinds of Progress

A system can have a healthy Orders DB with low replication lag while outbox backlogs pile up and payments stall.

### 34.1. Internal Database Metrics

- Primary/leader roles and election events.
- Replication lag.
- Quorum / write-concern errors.
- Transaction aborts / write conflicts.
- Database read/write latency.
- Engine durability/commit positions.
- Disk capacity and errors.

### 34.2. External Workflow Metrics

| Metric | Meaning |
| --- | --- |
| Outbox pending count and oldest event age | How long emit intents are backed up |
| Time-to-publish p95/p99 | DB commit to broker |
| Consumer lag and redelivery count | Consumer delay and duplicate deliveries |
| Provider request/error/timeout rates | External dependency health |
| Unknown outcome count/age | Transactions lacking confirmed results |
| Idempotency conflicts | Same key with differing payloads or unusual retries |
| Saga stuck duration | Workflows stalled in intermediate states |
| Compensation pending/failures | Incomplete compensations |
| Reconciliation mismatches | Divergence between internal and external state |
| Webhook duplicates/out-of-order | Callback quality and ordering |
| External effect completion latency | End-to-end time to real effect, not just broker ACK |

### 34.3. Cross-Service Correlation

A trace/audit record should carry:

```text
clientRequestId
orderId
outboxEventId
paymentAttemptId
providerTransactionId
sagaId
aggregateVersion
workerClaimVersion
traceId
```

Never dump full card details, secret tokens, or sensitive PII into logs merely for traceability.

### 34.4. User-Meaningful SLOs

An SLO like "99% of outbox events publish within 1 second" is helpful, yet does not replace "99% of paid orders confirm within the product's target window."

Measure **from business request to terminal state**, alongside acceptable thresholds for `PENDING`/`UNKNOWN`.

---

## 35. Reconciliation: Always Keep an External Verification Path

A reliable payment integration runs reconciliation jobs:

```text
Orders DB: payment=UNKNOWN
            |
            v
Query provider by paymentAttemptId
            |
       +----+----+
       |         |
       v         v
   CONFIRMED   NOT_FOUND/FAILED
       |         |
       v         v
  Update DB   Retry or resolve
```

### 35.1. Do Not Always Infer "Not Found" Means Unprocessed

Providers may have eventual consistency where lookups do not immediately reflect just-processed requests. Respect provider visibility/idempotency contracts and apply appropriate retries/backoff.

### 35.2. Two-Way Reconciliation

Do not check only DB-pending orders that succeeded at the provider. Also detect:

- Provider captured funds not recorded in DB.
- DB marked `PAID` without a provider capture.
- Two captures for one logical order.
- Refunds requested yet unexecuted.
- Unexpectedly created shipments.
- Processed broker events lacking valid terminal order state.

### 35.3. Audits and Manual Resolution

Some discrepancies require human review and manual refunds/adjustments per policy. Retain audit evidence and never repeatedly trigger uncertain financial actions automatically.

---

## 36. Failure Testing: Exercise Every Crash Window

A workflow passing only when all services are healthy proves very little about safety.

### 36.1. Fault-Injection Matrix

| Failure point | Test scenario | What to verify |
| --- | --- | --- |
| Before DB commit | Process crash | No half-committed orders |
| After DB commit, before publish | Relay/app crash | Outbox retains event for later delivery |
| After publish, before mark `SENT` | Relay crash | Publish may repeat; consumer deduplicates |
| After external effect, before ACK | Network timeout | No duplicate side effects |
| After receiving webhook, before DB commit | Handler crash | Callback redelivers or reconciles |
| Two workers processing together | Lease expires | CAS/fencing/idempotency hold |
| Leader failover | Orders DB primary changes | Contract-covered commits preserved; safe retries |
| Broker partition | Delayed event delivery | Workflow stays `PENDING`, never premature `DONE` |
| Out-of-order callbacks | `v4` arrives before `v3` | State never regresses |
| Reconciliation failure | Provider unavailable | `UNKNOWN` state and alert, never guessed |
| Compensation failure | Refund/stock-release timeout | Compensation stays pending and retries/triages |
| Provider 429/5xx | Throttling/outage | Backoff, circuit breaker, no retry storm |

### 36.2. Testing With Logical IDs

Send concurrent requests sharing `clientRequestId` and verify at most **one logical order** is created.

Have multiple workers process the same event and verify **one external effect within provider idempotency scope**. If a test double does not enforce idempotency, model that behavior or explicitly note the untestable boundary.

### 36.3. Verify at Authoritative Sources

Do not just count HTTP `200` responses from Order API. Inspect:

- Orders DB state.
- Reservation state in Inventory.
- Payment state at the provider.
- Number of outgoing shipment creations.
- Outbox/inbox/audit records.
- Idempotency results after retries.
- Remaining `UNKNOWN` states.

### 36.4. Test Longer Than Retention Windows

A retry arriving days later may exceed provider idempotency windows and inbox TTLs. Test retention schedules, replays, DLQs, and policies for expired requests.

---

## 37. Common Mistakes

### 37.1. "We used majority writes, so payment definitely succeeded."

False. Majority covers DB commits/replication per protocol, not provider-side execution.

### 37.2. "Putting an HTTP call inside a DB transaction makes it atomic."

False unless the HTTP provider participates in the same distributed transaction.

### 37.3. "Timeout means no money was charged."

False. The request may have executed; this is an unknown outcome.

### 37.4. "Retrying with a new key is still retrying the same operation."

False. Providers treat distinct keys as separate payment attempts.

### 37.5. "An outbox guarantees events are sent once."

False. Relays can crash after publishing before marking complete.

### 37.6. "A consumer inbox guarantees an external provider never runs twice."

Not when provider calls and inbox writes span two non-atomic systems.

### 37.7. "Broker exactly-once means at most one email."

False. Broker/stream exactly-once guarantees have **bounded scopes** and do not cover external side effects.

### 37.8. "A distributed lock prevents stale workers absolutely."

False. Leases can expire during pauses while old workers still fire requests.

### 37.9. "Checking fencing tokens before sending is enough."

False. Targets must enforce guards atomically with side effects; source-side checks leave TOCTOU windows.

### 37.10. "Sagas roll back cleanly like ACID."

False. Compensations are new operations that can fail and cannot erase real-world actions.

### 37.11. "2PC works with every HTTP API."

False. Participants must implement prepare/commit/abort under a compatible protocol.

### 37.12. "A later-arriving callback represents newer state."

Not necessarily. Webhooks can repeat and arrive out of order.

### 37.13. "Checking webhook signatures handles deduplication."

False. Origin authentication and duplicate suppression are distinct concerns.

### 37.14. "DB order success is enough to mark SHIPPED."

False. Shipments pass through accepted, picked-up, in-transit, and delivered milestones.

### 37.15. "Sending an event to the DLQ means we're done."

False. DLQs require triage, replay, or manual resolution.

### 37.16. "Using a 1-hour inbox TTL while allowing replays anytime."

Expired dedup records allow old events to re-apply.

### 37.17. "More replicas mean less need for reconciliation."

False. Database replicas never verify truth in external systems.

### 37.18. "Monitoring database health alone suffices."

False. Outbox backlogs, unknown payments, stuck sagas, and callback failures are essential end-to-end signals.

### 37.19. "Retry all external errors forever."

Final validation errors and unknown side-effect outcomes exist. Blind retries cause duplicates or overload providers.

### 37.20. "Marking DONE before external calls prevents duplicates."

That risks **dropping side effects completely** if a worker crashes between marking `DONE` and calling out.

---

## 38. Practice Exercises

### Exercise 1 — Identify Guarantee Boundaries

Orders DB uses three replicas and majority writes. The Payment API belongs to another company.

**Question:** What does Orders DB's majority write guarantee on the Payment API?

**Hint:** It does not guarantee payment processed; the two systems share no commit protocol.

### Exercise 2 — Dual Write: DB First

The app commits an order and crashes before publishing the message.

**Question:** How does an outbox change this?

**Hint:** Publish intent commits with the order, letting a relay retry later.

### Exercise 3 — Dual Write: Broker First

The app publishes `OrderCreated` and then the DB commit fails.

**Question:** What can consumers experience?

**Hint:** An event describing an order that never committed; avoid non-atomic separation.

### Exercise 4 — Unknown Charge

Provider captured funds, yet the network dropped the response.

**Question:** May you send a new request with a fresh idempotency key?

**Hint:** No; look up or retry using the stable key per provider contract.

### Exercise 5 — Duplicate Outbox Delivery

Relay publishes E and crashes before marking `SENT`. What happens on restart?

**Hint:** It may publish E again; consumers/providers must deduplicate.

### Exercise 6 — Inbox and HTTP

Consumer writes inbox `DONE` before calling the shipping API and crashes.

**Question:** What happens?

**Hint:** Shipping is skipped because the event appears processed.

### Exercise 7 — Idempotency Key Scope

Two requests share a key yet carry different amounts.

**Question:** Should they be treated as the same payment?

**Hint:** Check payload fingerprints and raise a conflict.

### Exercise 8 — Provider Retention

Provider stores idempotency keys only for a bounded window. A very old job retries.

**Question:** What is the risk?

**Hint:** The provider no longer recognizes the earlier operation; reconcile before retrying.

### Exercise 9 — Leases and GC Pauses

Worker A acquires a lease and pauses; B acquires a new lease; A wakes up.

**Question:** Is an internal lock/lease enough to stop A from calling external APIs?

**Hint:** No; target-side fencing or idempotency is needed.

### Exercise 10 — Fencing Tokens

B sends `fence=42`, stale A sends `fence=41`.

**Question:** How must the external resource handle this?

**Hint:** Reject older tokens once newer tokens are accepted via an atomic guard.

### Exercise 11 — Fencing Unsupported by Provider

An email API accepts neither fencing tokens nor idempotency keys.

**Question:** Can you promise strictly one email across all failures?

**Hint:** No; minimize duplicates, track outcomes, and document the boundary.

### Exercise 12 — Event Ordering

Order event `v4 CANCELLED` arrives before `v3 PAID`.

**Question:** Why must events not be applied in arrival order?

**Hint:** State can regress; use versions, state machines, and gap handling.

### Exercise 13 — Stock + Payment Saga

Stock is reserved yet payment is declined.

**Question:** Which states are needed?

**Hint:** `PAYMENT_REJECTED`, `RELEASE_PENDING`, `STOCK_RELEASED`/`FAILED`, and compensation retry paths.

### Exercise 14 — Refunds Are Not Rollbacks

An order cancels after capture.

**Question:** Why is a refund a new operation?

**Hint:** Capture already occurred; refunds have separate IDs, outcomes, fees/errors, and audits.

### Exercise 15 — 2PC

Someone proposes `BEGIN` in MongoDB, then `POST /capture`, then `COMMIT`.

**Question:** Is that a 2PC transaction with the provider?

**Hint:** No, unless the provider acts as a prepare/commit/abort participant.

### Exercise 16 — Duplicate Webhooks

Provider delivers `PaymentSucceeded` twice.

**Question:** Which two mechanisms are required?

**Hint:** Signature verification and event-ID deduplication / conditional state transitions.

### Exercise 17 — Out-of-Order Webhooks

After `RefundSucceeded`, an old `CaptureSucceeded` callback arrives.

**Question:** Should `REFUNDED` change back to `PAID`?

**Hint:** Not under normal state machines; verify versions/provider state.

### Exercise 18 — Object Storage

A file uploaded yet the metadata DB write failed.

**Question:** How do you recover?

**Hint:** Stable object keys, `PENDING` records, or orphan cleanup/reconciliation.

### Exercise 19 — Search Index

DB records an order `CONFIRMED`, yet search lags 10 seconds.

**Question:** May search decide whether to charge again?

**Hint:** No; keep source of truth and idempotency in the payment workflow.

### Exercise 20 — Local Transaction + Outbox

Design order and outbox documents inside one MongoDB transaction.

**Question:** If the transaction aborts, should the event exist?

**Hint:** No, when both writes share a supported transaction boundary.

### Exercise 21 — Deduplication With TTL

Inbox retains event IDs for 24 hours, while the broker can replay a week later.

**Question:** What must change?

**Hint:** Align retention/key strategy with replay horizons or reconcile aged events.

### Exercise 22 — Reclaimed Worker

Worker A has `claimVersion=9`, B has `claimVersion=10`; A tries to write `SENT`.

**Question:** Which query filter blocks A?

**Hint:** Match `_id`, `claimVersion=9`, `claimedBy=A`, and valid active status.

### Exercise 23 — Measuring SLOs

Orders DB looks healthy while customers wait 30 minutes for payments.

**Question:** Which alerts are missing?

**Hint:** Oldest outbox event age, `PAYMENT_UNKNOWN` age, stuck sagas, provider timeouts, and reconciliation lag.

### Exercise 24 — Retry Storms

Client retries 3 times, worker 4 times, broker redelivers 5 times.

**Question:** Why coordinate retry budgets?

**Hint:** Multiplicative attempts create overload and duplicates; use a single orchestration tier and idempotency.

### Exercise 25 — Fault Injection

Design a test crashing the worker after provider `SUCCESS` and before DB `SENT`.

**Hint:** Verify the provider creates one logical effect across redelivery, or document the gap if unsupported.

### Exercise 26 — Webhook Security

An attacker sends JSON mimicking a `PaymentSucceeded` callback.

**Question:** Why is checking `orderId` inside the payload insufficient?

**Hint:** Verify origin/signatures, prevent replays, validate correlation, and reconcile with the provider.

### Exercise 27 — External Contracts

An email provider returns `202 Accepted`.

**Question:** Can you record `emailDelivered=true`?

**Hint:** No; Accepted, Sent, and Delivered are distinct milestones.

### Exercise 28 — Real-World System Design

A hotel-booking system uses Availability DB, Payment Provider, Email API, and Orders DB. Write out:

1. No-double-booking invariant.
2. Idempotency keys for checkout, payment, and reservation.
3. Order state machine.
4. Core outbox events.
5. Compensation when payment fails.
6. Webhook inbox and version guards.
7. Unknown-outcome handling.
8. Cases requiring manual review.
9. Alerting metrics.
10. Two mandatory fault-injection tests.

**Hint:** Never say "we have consensus" as a substitute for bridging boundaries.

---

## 39. Workflow for Designing NoSQL + External Integrations

### Phase A — Define Boundaries

1. List all databases, brokers, providers, and devices in the workflow.
2. Identify which system owns each business fact.
3. Mark the **true transaction scope** of each participant.
4. Classify side effects as reversible, compensable, or irreversible.

### Phase B — Protect Decisions

5. State invariants: no double-booking, no double-charging, no fulfillment before payment.
6. Place unique/conditional guards at the source of truth.
7. Choose matching transactions/isolation/consensus for local mutations.
8. Define `PENDING`, `UNKNOWN`, `CONFIRMED`, and `FAILED` states unambiguously.

### Phase C — Communicate Reliably

9. Persist business mutations + outbox intent in one local transaction where supported.
10. Pick CDC or a retry-capable polling relay.
11. Include event IDs and aggregate versions.
12. Add inbox/deduplication at consumers.
13. Use one **fixed idempotency key per logical external effect**.
14. Use claim versions/fencing for lease/leader transfers.
15. Document provider idempotency, lookup, callback, and retention behavior.
16. Use sagas/TCC/2PC where participants genuinely meet requirements.

### Phase D — Failures and Operations

17. Define retries/backoff/circuit breakers and timeout budgets.
18. Provide reconciliation paths for every unknown outcome.
19. Store correlation IDs and audits without leaking secrets.
20. Monitor outbox age, provider lag, stuck sagas, and compensations.
21. Test crashes at every dual-write and callback window.
22. Test duplicate/out-of-order events and returning old leaders.
23. Drill provider outages, DB failovers, and broker partitions.
24. State end-to-end guarantees based on **enforced mechanisms**, not consensus algorithm names.

### Quick Selection Table

| Requirement | Core mechanism | Limit to remember |
| --- | --- | --- |
| Valid leader for NoSQL writes | Internal consensus/elections/fencing | Does not stop HTTP calls from stale workers |
| Order and emit intent commit together | Transactional outbox | Events can still publish twice |
| Consumer applies DB mutation at most once | Inbox + local transaction/unique key | Does not cover external providers |
| Payment retries avoid double-charging | Stable attempt ID + provider idempotency | Provider retention/scope limits apply |
| Multi-service workflow | Saga / state machine / outbox | Intermediate states and compensation exist |
| Hold resources before confirming | TCC / reservations | All participants must support hold states |
| Atomic commit across compatible resources | 2PC / transaction coordinator | Most SaaS/HTTP APIs do not participate |
| Block stale writers at destination | Destination-side fencing tokens | Target must enforce atomically |
| Duplicate / out-of-order callbacks | Signature check + inbox/version/state machine | Callback ACK ≠ workflow done |
| Timeout after external request | Unknown state + lookup/reconciliation | Cannot infer zero effect |
| Irreversible email/shipping | State evidence + audit/manual resolution | Never promise perfect rollback |
| Eventual cache/search | Outbox/CDC + versioned projections | Never make critical decisions on stale projections |

**Conclusion:** In NoSQL, consensus and quorums establish **internal write authority and commit histories**, yet they stop at **the boundary of protocol participants**. The moment an application emits messages, calls HTTP APIs, or triggers external actions, crash, timeout, and retry windows appear that the database cannot lock or roll back on its own. Reliable systems **persist intent via outboxes, enforce idempotency at side-effect boundaries, block stale workers via target-side fencing where supported, model workflows with sagas/reservations, track `UNKNOWN` states, and reconcile with external systems**. End-to-end guarantees hold only when **every link in the chain enforces its matching safeguard**—never inferred from a majority ACK or a single component's "exactly-once" label.
