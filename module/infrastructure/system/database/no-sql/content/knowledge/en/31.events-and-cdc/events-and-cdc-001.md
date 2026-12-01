# Distinguishing State Data, Business Events, and Change Records

An e-commerce system stores orders in MongoDB. When a buyer completes a payment, the order document transitions to **PAID**. The development team wants to send an email, award loyalty points, update revenue reports, and sync to a search index. During the design review, three proposals emerge:

- “Reading the current document with status=PAID tells us the customer just paid.”
- “Just capture every UPDATE to the status field and emit PaymentCaptured.”
- “Enabling CDC already gives us all business events out of the box.”

All three assumptions can cause bugs. The **current document** shows the state that was persisted, not necessarily the full history and cause. **CDC (Change Data Capture)** shows how stored data changed, without automatically verifying the business cause. A **business event** represents a fact confirmed according to domain rules, not just a new name slapped onto an UPDATE statement.

For example, the status field might be changed to PAID because a payment was genuinely captured, because of post-incident reconciliation, because of a data migration, or because a staff member was allowed to edit it manually. The same database mutation does not carry the same meaning. Conversely, a single **OrderPlaced** operation might create an order, write a reservation, deduct quota, and save an event in the outbox: **one business operation creates multiple change records**.

This lesson belongs to the **Events and CDC** chapter, **NoSQL Database** module. The goal is to clearly distinguish **state data**, **business/domain events**, and **change records (CDC records)**; from there, you will learn when to use each, and how to combine them with transactional outbox, event sourcing, CQRS, snapshots, replay, ordering, idempotency, DELETE, schema evolution, and real-world NoSQL engines.

## 1. Three Different Questions

| Data | Question | Example | What it does not prove on its own |
|---|---|---|---|
| **Current state** | What is the object's state right now? | Order 101 is currently PAID, version 7 | Why it is PAID, how many payment attempts occurred |
| **Business event** | What meaningful fact occurred? | PaymentCaptured, OrderCancelled | The full state of every table at read time |
| **CDC record** | What mutation did the storage source record? | UPDATE orders/101 from version 6 to 7 | Whether the mutation was the result of PaymentCaptured |

A helpful mnemonic:

~~~text
STATE:
  order-101.status = PAID

BUSINESS EVENT:
  PaymentCaptured(paymentId=pay-101, amount=500000 VND)

CDC RECORD:
  UPDATE orders/order-101
    status: PENDING_PAYMENT -> PAID
    version: 6 -> 7
~~~

The three representations are often related, yet there is **no one-to-one mapping**.

## 2. An Illustrative Timeline

~~~text
10:00:00  Customer creates a checkout intent.
10:00:01  Order service commits order-101.
10:02:00  Payment provider reports a successful result.
10:02:01  Payment service verifies and commits.
10:02:02  Change stream forwards the committed writes.
10:02:03  Relay publishes the domain event from the outbox.
10:02:04  Search, loyalty, and analytics update.
~~~

Diagram of one architectural option:

~~~mermaid
flowchart TD
    P["Verified payment"] --> H["Business handler"]
    H --> TX["Business atomic commit"]
    TX --> S["Order/Payment state"]
    TX --> O["Outbox: PaymentCaptured"]
    S --> C1["CDC state changes"]
    O --> C2["CDC outbox changes"]
    C1 --> R["Search / state projection"]
    C2 --> B["Broker: domain event"]
    B --> L["Loyalty / notifications / analytics"]
~~~

In this setup:

- The Order document serves queries for the **current state**.
- The PaymentCaptured event serves reactions to a **recognized payment milestone**.
- The CDC record serves **change detection/transport** according to the source protocol.

Not every system needs this exact architecture; this is an example to distinguish roles.

## 3. What Is State Data?

A state document describes an object at a given point:

~~~json
{
  "_id": "order-101",
  "tenantId": "shop-a",
  "customerId": "customer-9",
  "status": "PAID",
  "totalAmount": 500000,
  "paidAmount": 500000,
  "currency": "VND",
  "version": 7,
  "updatedAt": "2026-11-14T10:02:01Z"
}
~~~

It can answer: which order, which tenant, total amount, current status, and current version.

It **does not necessarily** answer:

- How many failed payment attempts happened previously?
- When was the payment authorized, captured, and settled?
- Was there ever a partial refund that was later adjusted?
- Who changed the status: customer, admin, or reconciliation worker?
- Which emails have already been sent?

If that information is embedded in the document, it must be because **the schema intentionally stores it**, not because of a default property of state.

## 4. State Is More Like a Current Snapshot Than the Whole Story

An order has a history:

~~~text
OrderCreated -> PaymentAuthorized -> PaymentCaptured
             -> OrderPacked -> OrderShipped
~~~

The final document might simply be:

~~~json
{
  "_id": "order-101",
  "status": "SHIPPED",
  "version": 5
}
~~~

The current state is the outcome of previous steps, but **you cannot uniquely reverse-engineer the history** from the outcome alone.

In the general model:

\[
S_n = \operatorname{apply}(S_{n-1}, \Delta_n)
\]

In an event-sourced system:

\[
S_n = \operatorname{fold}(S_0, E_1,\ldots,E_n)
\]

However, a CRUD system that only stores state **may no longer retain** the events \(E_1,\ldots,E_n\). Therefore, you cannot “replay the past” from the current document without a separately designed history.

## 5. State Can Reside in One or Multiple Documents

For example:

**Embedded in one document:**

~~~json
{
  "_id": "order-101",
  "status": "PAID",
  "payment": {
    "paymentId": "pay-101",
    "status": "CAPTURED"
  }
}
~~~

**Split across collections:**

~~~text
orders/order-101: status=PAID
payments/pay-101: status=CAPTURED
ledger/txn-900: amount=500000
~~~

A single **PaymentCaptured** fact may need to modify one or multiple state records depending on the consistency boundary and data model.

Therefore:

~~~text
Number of state mutations != number of business events
Number of CDC records != number of business operations
~~~

Do not treat the number of record changes as the number of orders placed or financial transactions executed.

## 6. A Business Event Is a Domain-Meaningful Fact

Example of an event:

~~~json
{
  "eventId": "evt-payment-900",
  "eventType": "PaymentCaptured",
  "eventVersion": 1,
  "aggregateType": "Payment",
  "aggregateId": "pay-101",
  "tenantId": "shop-a",
  "occurredAt": "2026-11-14T10:02:00Z",
  "recordedAt": "2026-11-14T10:02:01Z",
  "payload": {
    "orderId": "order-101",
    "amount": 500000,
    "currency": "VND"
  }
}
~~~

A useful event answers:

- **What happened?** The payment was captured.
- **To which entity?** Payment pay-101, Order order-101.
- **By what rule?** The producer verified an accepted capture.
- **In what scope?** Tenant shop-a.
- **Can retries be recognized?** A stable eventId.

**A past-tense name is not enough to prove an event is true.** The producer must define the commit point and business invariants before emitting it.

## 7. Commands Differ from Events

~~~text
Command:
  CapturePayment(order-101, amount=500000)

Outcome:
  SUCCESS or DECLINED or UNKNOWN

Business event after recognition:
  PaymentCaptured(paymentId=pay-101, amount=500000)
~~~

| Concept | Role | Can it be rejected? |
|---|---|---|
| **Command** | Request to perform an action | Yes |
| **Business event** | Fact recognized by the producer | A consumer may fail while processing it, but the fact is not a request |
| **State** | Persisted current value | Can change in the next step |
| **CDC record** | Representation of a mutation from the storage source | Relayed/re-read, does not generate business meaning by itself |

Do not emit PaymentCaptured merely because CapturePayment was received: the provider may decline, remain incomplete, or time out with an unknown outcome.

If failure needs to be reported, you can define PaymentCaptureDeclined or a domain-specific outcome record, rather than turning a **transient network error** into an unproven final failure fact.

## 8. Domain Events Differ from Technical Audit Records

An audit record:

~~~json
{
  "actorId": "admin-4",
  "action": "UPDATE_DOCUMENT",
  "resourceId": "order-101",
  "field": "status",
  "before": "PENDING_PAYMENT",
  "after": "PAID",
  "requestId": "req-900",
  "recordedAt": "2026-11-14T10:02:01Z"
}
~~~

Audit logs answer: which actor/tool modified which field, via which request, and when.

However, UPDATE_DOCUMENT is not synonymous with PaymentCaptured. An administrator could have edited it after reconciliation or migration.

Three sources may be needed:

~~~text
Business event history -> business timeline.
Technical audit logs   -> operations, access, configuration changes.
CDC change stream      -> storage mutations.
~~~

Each source has a different schema, retention, access permissions, and reliability.

## 9. Business Events Do Not Necessarily Carry Full State

**Event notification:**

~~~json
{
  "eventId": "evt-1",
  "eventType": "OrderPaid",
  "orderId": "order-101"
}
~~~

The consumer needs to query the source for additional data.

**Event-carried state transfer:**

~~~json
{
  "eventId": "evt-1",
  "eventType": "OrderPaid",
  "orderId": "order-101",
  "orderVersion": 7,
  "amount": 500000,
  "currency": "VND"
}
~~~

The second approach reduces source lookups, but:

- Increases payload size and coupling to the producer schema.
- Risks leaking PII to places that do not need it.
- Some fields carry transient state rather than an immutable fact.
- Requires versioning/compatibility when events are retained long-term.

Include **fields guaranteed by the contract**, rather than copying the entire document by default.

## 10. What Is CDC Actually?

**Change Data Capture** tracks changes recorded at the source:

- INSERT/CREATE.
- UPDATE/PATCH/REPLACE.
- DELETE.
- Some metadata related to transactions and log positions depending on the engine.

CDC can rely on the transaction log, oplog, write-ahead log, an official service stream, or a connector; some applications use polling as a fallback mechanism with its own limitations.

CDC serves:

- Building read models and search indexes.
- Syncing state to a warehouse/analytics.
- Cache invalidation.
- Updating projections.
- Transporting outbox records.
- Contract-based data replication.

**CDC records what storage does; it does not automatically infer every business cause.**

## 11. What Does a CDC Envelope Look Like?

A conceptual example, **not the exact schema of every connector**:

~~~json
{
  "source": {
    "database": "commerce",
    "collection": "orders"
  },
  "operation": "UPDATE",
  "documentKey": {
    "_id": "order-101"
  },
  "before": {
    "status": "PENDING_PAYMENT",
    "version": 6
  },
  "after": {
    "status": "PAID",
    "version": 7
  },
  "sourcePosition": "opaque-position-9001",
  "capturedAt": "2026-11-14T10:02:02Z"
}
~~~

Fields that may or may not be present:

- Before image.
- After image.
- Changed fields.
- Transaction identifiers.
- Commit timestamp.
- Opaque resume token/log position.
- Connector metadata.

Do not design consumers to depend on **before** if the source/options only provide the **new image**.

## 12. CDC Does Not Know the Business Cause

Example statement:

~~~javascript
db.orders.updateOne(
  { _id: "order-101" },
  { $set: { status: "PAID" } }
);
~~~

A change record can tell that the status field changed to PAID, but it cannot automatically tell:

- Which payment was captured?
- What amount/currency?
- Was there a payment retry?
- Was it post-error reconciliation?
- Was it a manual operator edit?
- Was it a status-changing migration?

Do not automatically emit PaymentCaptured from the condition **status=PAID** unless the domain contract truly guarantees that **every way of writing that status** corresponds to that fact, while also guarding against duplicates/corrections.

## 13. One Business Operation Creates Multiple CDC Records

A single OrderPlaced operation might execute:

~~~text
Atomic unit:
  INSERT orders/order-101
  UPDATE inventory/sku-42
  INSERT reservations/res-900
  INSERT outbox/evt-order-101
COMMIT
~~~

CDC may observe:

~~~text
1. INSERT orders/order-101
2. UPDATE inventory/sku-42
3. INSERT reservations/res-900
4. INSERT outbox/evt-order-101
~~~

**Four storage mutations do not mean four orders were placed.** A single business fact can write multiple records, and the number of designed business events does not equal the number of storage writes.

If a consumer counts CDC records as the number of orders, analytics will be wrong.

## 14. One CDC Record May Reflect Multiple Facts or No Fact

For example, updating simultaneously:

~~~json
{
  "_id": "order-101",
  "status": "PAID",
  "couponRedeemed": true,
  "loyaltyEligible": true
}
~~~

The application might need to emit:

~~~text
PaymentCaptured
CouponRedeemed
OrderEligibleForLoyalty
~~~

Or a single consolidated domain business event.

Conversely:

~~~text
UPDATE lastViewedAt
UPDATE denormalizedSearchText
UPDATE schemaVersion
UPDATE retryCounter
~~~

may be technical operations requiring no new domain event.

**Domain event granularity must be decided by the domain**, not by the number of fields in an UPDATE.

## 15. Do Not Name Every Event OrderUpdated

The name OrderUpdated could encompass:

~~~text
Shipping address changed.
Payment captured.
Order cancelled.
Order packed.
Internal note changed.
Technical migration.
~~~

Consumers struggle to determine the right behavior when only seeing OrderUpdated.

Names reflecting business facts are clearer:

~~~text
OrderPlaced
OrderShippingAddressChanged
PaymentCaptured
OrderCancelled
OrderShipmentDispatched
~~~

Yet you do not necessarily split every single field into its own event type. Choose **semantics, aggregate boundaries, and stable granularity**, rather than merely multiplying event types.

## 16. The Relationship Between State, Outbox, and CDC

~~~mermaid
flowchart TD
    CMD["Business command"] --> V["Validate domain invariants"]
    V --> TX["Transaction / recovery protocol"]
    TX --> STATE["Persist authoritative state"]
    TX --> EVENT["Persist domain event in outbox"]
    STATE --> CDC1["CDC state records"]
    EVENT --> CDC2["CDC outbox records"]
    CDC1 --> SEARCH["Search / state projections"]
    CDC2 --> RELAY["Broker publisher"]
    RELAY --> CONSUMER["Domain event consumers"]
~~~

CDC on a **business collection** is appropriate when consumers want to maintain a replica of the state.

CDC on an **outbox collection** is appropriate when consumers need a business event that the producer **explicitly defined, verified, and recorded**.

The outbox record lives in the database, so CDC still observes an **INSERT outbox record** operation. However, the **event content** comes from the domain, not generated by CDC itself.

## 17. What Problem Does Transactional Outbox Solve?

An unsafe code flow:

~~~text
1. Commit order status=PAID to MongoDB.
2. Publish OrderPaid to broker.
~~~

If a crash happens after 1 and before 2, the PAID state exists without an event.

Reversing the order is also wrong:

~~~text
1. Publish OrderPaid.
2. DB transaction rollback.
~~~

Consumers receive a fact about an order that was never accepted.

**Transactional outbox** persists the state mutation and event intent within the **same atomic unit** of the source:

~~~text
BEGIN ATOMIC UNIT
  UPDATE orders/order-101 -> PAID
  INSERT outbox/evt-900 -> OrderPaid
COMMIT

Relay:
  publish evt-900
  retry when ACK is lost
~~~

The transaction scope must be supported by the engine. If state and outbox live in two places without shared atomicity, an equivalent recovery protocol is required.

## 18. Conceptual MongoDB Transaction Example

~~~javascript
const session = client.startSession();

try {
  await session.withTransaction(async () => {
    const result = await db.collection("orders").updateOne(
      {
        _id: "order-101",
        tenantId: "shop-a",
        status: "PENDING_PAYMENT",
        version: 6
      },
      {
        $set: { status: "PAID" },
        $inc: { version: 1 }
      },
      { session }
    );

    if (result.matchedCount !== 1) {
      throw new Error("STATE_TRANSITION_NOT_APPLIED");
    }

    await db.collection("outbox").insertOne(
      {
        _id: "evt-order-paid-900",
        tenantId: "shop-a",
        aggregateId: "order-101",
        aggregateVersion: 7,
        eventType: "OrderPaid",
        eventVersion: 1,
        payload: { orderId: "order-101" }
      },
      { session }
    );
  });
} finally {
  await session.endSession();
}
~~~

This is a **conceptual example, not a production handler**. You still need:

- A transaction-capable deployment and proper driver/configuration.
- Authentication/authorization checks and verification that the payment fact was confirmed.
- A stable event ID, idempotency key/unique constraints.
- Commit retry handling when the outcome is UNKNOWN.
- Not calling email/payment providers inside a callback that the driver might retry.
- Confirming sharding/transaction scope and required write concern.

Only when the order transition is actually applied should the OrderPaid event be written; if the conditional update does not match, handle the business outcome instead of committing a fake event.

## 19. Comparing Direct CDC and Outbox CDC

| Factor | CDC business collection | CDC outbox |
|---|---|---|
| Source | Orders/Payments documents | Documents containing domain events |
| Natural content | Mutation/field change | Predefined event payload |
| Suitable for | State replication, search, cache invalidation | Business reactions, domain integrations |
| DB schema coupling | Usually higher | Contract can be decoupled from schema |
| DELETE | Usually a DELETE/soft-delete change | Business event with declared semantics |
| Business audit | Not sufficient on its own | Can be useful if designed for audit needs |
| Retry | Needs checkpoint/idempotency | Needs checkpoint/idempotency |
| Replay | Depends on log retention/snapshot | Depends on outbox/broker retention and event history |

**Outbox does not turn CDC into exactly-once delivery.** It prevents losing the intent to emit an event upon a business commit; relays and consumers must still tolerate duplicate delivery.

## 20. Event Sourcing Differs from CDC

In **state-centric CRUD**:

~~~text
Authoritative source:
  orders/order-101 status=PAID

Event:
  optional history/outbox.
~~~

In **event sourcing**:

~~~text
Authoritative event stream:
  seq1 OrderCreated
  seq2 PaymentAuthorized
  seq3 PaymentCaptured
  seq4 OrderConfirmed

State document:
  projection of events.
~~~

State is built as:

\[
S_n=\operatorname{fold}(S_0,E_1,\ldots,E_n)
\]

In event sourcing, **the business event log is the authoritative source**, while current state is a projection/snapshot.

**Enabling CDC on a CRUD database does not create event sourcing.** CDC records storage mutations, which may lack sufficient domain facts and semantics to reconstruct history accurately.

## 21. Event Sourcing Is Not Storing Every JSON Patch

Two sequences:

~~~text
Business:
  PaymentAuthorized
  PaymentCaptured
  RefundIssued
~~~

and:

~~~text
Storage:
  set payment.status=AUTHORIZED
  set payment.status=CAPTURED
  set payment.refundedAmount=100000
~~~

are not necessarily equivalent.

Event sourcing requires:

- Aggregate boundaries and business invariants.
- Domain event contracts with stable semantics.
- Ordering/expected aggregate version.
- Deterministic projection/replay semantics.
- Event schema migration/upcasting.
- Snapshots for long histories.
- Separating state replay from firing external side effects.
- Correction/compensation mechanisms rather than arbitrarily editing history.

If you only store field changes, when the schema changes or when you need to know why state changed, that history may fall short.

## 22. State Snapshots in Event Sourcing

An aggregate has 10,000 events; reading every event on every GET can be expensive.

Snapshot:

~~~json
{
  "aggregateId": "order-101",
  "lastAppliedSequence": 9500,
  "state": {
    "status": "SHIPPED",
    "paidAmount": 500000
  }
}
~~~

Read:

~~~text
Load snapshot at seq 9500.
Apply events seq 9501 ... 10000.
Return current state.
~~~

A snapshot is a **read optimization**; if the system treats the event log as the authority, the snapshot does not replace history. The sequence/checkpoint must be stored accurately to avoid skipping or re-applying events.

A **database backup snapshot** in a CRUD system serves recovery, and is not automatically an event-sourcing snapshot.

## 23. CQRS Can Be Independent of Event Sourcing and CDC

**CQRS** separates the command/write model from the query/read model when needed:

~~~text
Command model:
  Order service + MongoDB.

Query model:
  Search index / materialized view.
~~~

The read model can be updated using CDC or business events.

Crucially:

- CQRS **does not require** event sourcing.
- Event sourcing **does not require** complex CQRS.
- CDC **is not synonymous with** CQRS.

The three choices solve three different problems: **authoritative data semantics**, **query model separation**, and **change detection**.

## 24. An Event ID Is Not the Same as a Broker Offset

Example:

~~~text
Domain event:
  eventId = evt-900.

Publish 1:
  Kafka partition 2, offset 120.

Publish retry:
  Kafka partition 2, offset 125.
~~~

Two broker records can contain the same **evt-900** if the publisher retries after a lost ACK.

Distinguish:

| Identifier | Purpose |
|---|---|
| Business eventId | Logical fact, used for dedup |
| AggregateId | Business entity/stream |
| AggregateVersion | Ordering within an aggregate per contract |
| Command/idempotency key | One business intent across retries |
| CDC source position/resume token | Read point in change log |
| Broker partition/offset | Message position in broker log |
| Trace/request ID | Tracing an attempt/flow |

**Using a broker offset as the business eventId** is usually wrong if the same event can be republished at another offset.

## 25. Consumers Must Be Idempotent

Timeline:

~~~text
1. Outbox evt-900 commits.
2. Relay publishes evt-900.
3. ACK is lost.
4. Relay republishes evt-900.
5. Loyalty consumer receives two copies.
~~~

If the consumer adds 10 points twice, the balance is wrong.

One design:

~~~text
Atomic consumer unit:
  IF inbox[(consumerName, evt-900)] absent:
      create ledger record earn-evt-900
      apply/project +10 points
      mark inbox processed
  ELSE:
      ignore duplicate
~~~

If the inbox and business effect live in two systems without a shared transaction, appropriate recovery/ledger design is required. Non-atomic check-then-insert does not stop two concurrent workers.

**At-least-once delivery with idempotent effects** is usually the practical choice; do not promise single-delivery from the broker under all failure schedules.

## 26. Producer Idempotency Matters Just as Much as Consumer Idempotency

A client calls CapturePayment with the same idempotency key twice because an HTTP response was lost.

Correct:

~~~text
Attempt 1:
  Commit PaymentCaptured evt-900.

Attempt 2:
  Lookup saved operation outcome.
  Return same result.
  Do not create evt-901.
~~~

If each retry generates a new eventId, consumers may treat them as two independent facts. Store results and event identities by **logical intent**, not per HTTP attempt.

For financial operations, stable payment provider identities, external reconciliation, and business uniqueness are also needed.

## 27. Event Ordering: Within What Scope?

An order:

~~~text
OrderCreated v1
PaymentCaptured v2
OrderConfirmed v3
OrderCancelled v4
~~~

Ordering **within aggregate order-101** can matter.

However, there does not necessarily exist a global total order between order-101 and order-102 or across multiple regions.

| Scope | Example | What to verify |
|---|---|---|
| Aggregate | Order 101 v1 then v2 | Producer version contract |
| Partition | Kafka messages in the same partition | Key routing/consumer semantics |
| Transaction | Multiple mutations in the same commit | CDC transaction metadata, if supported |
| Global | All writes across all regions | Do not assume implicitly |
| Wall-clock | Earlier/later timestamps | Clock skew, retries, and concurrency |

Do not treat the **time a consumer received a message** as the order of business facts if replication delay, retries, or partitions exist.

## 28. Full-State Replacement Differs from Incremental Delta

**Full state:**

~~~json
{
  "orderId": "order-101",
  "version": 7,
  "status": "PAID",
  "totalAmount": 500000
}
~~~

**Delta:**

~~~json
{
  "eventId": "evt-points-900",
  "type": "PointsEarned",
  "delta": 10
}
~~~

With full state, a consumer can pick the record with the newest sourceVersion if the contract permits.

With a delta, missing one message can make the point total wrong; you cannot simply jump to the latest message without another authoritative snapshot/ledger.

A CDC patch is also not necessarily full state. Consumers must know whether to **replace**, **patch**, or **apply a business transition**, because each requires different replay/gap handling.

## 29. Version Guards for Projections

Suppose the source already has:

~~~text
order-101 version 7, status PAID.
~~~

The search index stores version 7, then receives an event for version 6:

~~~text
incoming.version = 6
indexed.version = 7

=> discard stale record.
~~~

Pseudocode:

~~~text
if incoming.version <= indexed.version:
    ignore duplicate/stale
else:
    apply conditionally with new version
~~~

Comparison and application must be atomic in the sink or under an equivalent protective protocol. If the consumer needs to apply every consecutive domain event, a gap at version 6 cannot be skipped; **replaying missing events** or rebuilding from an appropriate snapshot is needed.

Do not use the same guard for every message without considering full-state vs. delta semantics.

## 30. Each Mutation in a Transaction Can Be a Separate CDC Record

Example:

~~~text
Transaction T:
  UPDATE orders/order-101
  UPDATE inventory/sku-42
  INSERT outbox/evt-900
COMMIT
~~~

CDC transport may emit multiple records with the same transaction context depending on the engine. A consumer seeing UPDATE order before UPDATE inventory **does not prove the source transaction only half-committed**: it may simply be the transport ordering of multiple messages from the same commit.

If a consumer needs **one complete fact**, an outbox business event is usually clearer than waiting for a set of mutations whose schema might later change.

If the NoSQL database does not support transactions across related partitions, the producer needs a workflow/saga; events must state clearly **which step completed**, rather than falsely claiming the entire operation succeeded.

## 31. MongoDB Change Streams

MongoDB Change Streams allow observing inserts, updates, replaces, deletes, and several other event types on supported deployments/configurations.

Node.js example:

~~~javascript
const stream = db.collection("orders").watch([], {
  fullDocument: "updateLookup"
});

for await (const change of stream) {
  console.log(change.operationType, change.documentKey);
  // Persist the resume token durably per consumer protocol.
}
~~~

Notes:

- You can receive **operationType**, **documentKey**, and a **resume token** on each event.
- **updateDescription** typically gives changed fields for an UPDATE, not full before/after images by default.
- **fullDocument: updateLookup** fetches the document with lookup semantics; it is not necessarily an immutable after-image from the exact moment of the UPDATE if other writes have occurred since.
- **Pre-images** require explicit configuration support and appropriate retention.
- A resume token only works while sufficient source history remains; a consumer offline for too long may have to rebuild.
- Change Streams **do not automatically know** that a PAID update means PaymentCaptured.

An application can use Change Streams to transport outbox records, where the domain event payload was already constructed by the producer.

## 32. DynamoDB Streams

DynamoDB Streams capture item changes according to the configured view type, such as:

- **KEYS_ONLY**: item keys.
- **NEW_IMAGE**: new item.
- **OLD_IMAGE**: old item.
- **NEW_AND_OLD_IMAGES**: both.

Example:

~~~text
PutItem ORDER#101.
UpdateItem ORDER#101 status=PAID.
DeleteItem ORDER#101.
~~~

Stream records do not automatically verify a payment workflow.

You must understand:

- Finite stream retention.
- Ordering and transaction semantics within the scope guaranteed by the service.
- Idempotent consumers and failover.
- Payloads containing sensitive data when old/new images are enabled.
- A business operation spanning multiple items does not automatically appear as a single stream record.

If accurate domain events are needed, you can create an **event/outbox item** within the transaction scope supported by DynamoDB and use the Stream to relay it.

## 33. Cassandra CDC

Apache Cassandra has a CDC mechanism tied to the commit log at the engine/configuration level; exposing changes as a consumable stream typically requires dedicated connectors, checkpointing, retention, and failure recovery.

Notes:

- There is no automatic mapping between a table write and a business event.
- A single logical order may be denormalized across multiple tables.
- TTL/tombstones, repair, and write semantics must be properly understood.
- Node failures, segment lifecycle, disk pressure, and replay create operational overhead.
- Changes across multiple partitions do not automatically form a shared business transaction.

Do not take “CDC is enabled” as proof that a consumer can emit OrderPlaced without duplicates, with complete fields, and honoring domain invariants.

## 34. CouchDB _changes Feed

Apache CouchDB provides the **_changes feed** to support replication/synchronization of document revisions and deletion information.

Conceptual example:

~~~text
doc note-42 changed at sequence S1.
doc note-42 deleted at sequence S2.
~~~

It is useful for:

- Offline-first synchronization.
- Detecting document changes.
- Updating read models.
- Propagating deletion/revision information per the protocol.

However:

- Sequences/checkpoints are not automatically a global business order.
- Conflict revisions/winning revisions do not automatically define a business merge policy.
- `_deleted`/purge have distinct semantics.
- `_changes` does not automatically emit DocumentApproved, PaymentCaptured, or CollaboratorInvited.

Those facts belong to the application domain.

## 35. Redis Keyspace Notifications Are Not an Event Store

Redis supports notifications for certain key-related operations via **keyspace notifications/Pub/Sub** when configured.

However:

- This is not a persistent log for offline consumer replay by default.
- An expired event is not guaranteed to fire at the exact second TTL hits 0.
- Connection loss/restarts can cause gaps under Pub/Sub semantics.
- Key SET/DEL does not inherently carry domain semantics.

Do not use a key expiration notification as sole proof that **ReservationExpired** has been recognized by the business.

Redis Streams is a separate capability for storing/consuming messages, with retention, consumer groups, ACKs, and recovery semantics; using Streams still does not automatically turn key changes into business events.

## 36. Comparing Several Change Sources

| Technology | Common source | Suitable for | Not provided by default |
|---|---|---|---|
| MongoDB | Change Streams/oplog-backed | Syncing collections, outbox relay | Domain meaning from UPDATE |
| DynamoDB | DynamoDB Streams | Item changes, state projections | Permanent business history |
| Cassandra | CDC/commit-log ecosystem | Data changes via connector | Cross-table business transactions |
| CouchDB | _changes/revisions | Document replication | Business conflict policy |
| Redis | Keyspace notifications or app-defined Streams | Cache telemetry / custom transport | Durable domain facts from key notifications |

Exact behavior also depends on engine version, deployment mode, retention, connector, and actual configuration. Do not carry assumptions from one system's guarantees over to another.

## 37. Event Envelopes Should Have Identity and Context

Example:

~~~json
{
  "eventId": "evt-900",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "tenantId": "shop-a",
  "aggregateType": "Order",
  "aggregateId": "order-101",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-14T10:02:00Z",
  "recordedAt": "2026-11-14T10:02:01Z",
  "correlationId": "checkout-551",
  "causationId": "command-capture-100",
  "payload": {
    "paymentId": "pay-101",
    "amount": 500000,
    "currency": "VND"
  }
}
~~~

Meaning:

- **eventId**: logical fact identity.
- **aggregateId**: business entity.
- **aggregateVersion**: ordering per aggregate if guaranteed by the producer.
- **schemaVersion**: message contract version, distinct from aggregateVersion.
- **correlationId**: links a workflow.
- **causationId**: the operation/event that directly caused this event.
- **occurredAt**: when the fact occurred per the domain definition.
- **recordedAt**: when the producer recorded it.

It is not mandatory to use every field if not required; in particular, do not fabricate timestamps or ordering guarantees that the producer cannot uphold.

## 38. Different Timestamps

~~~text
businessOccurredAt
sourceCommittedAt
connectorCapturedAt
brokerPublishedAt
consumerProcessedAt
~~~

| Timestamp | Role |
|---|---|
| occurredAt | When the business fact occurred per contract |
| committedAt | When the source accepted the mutation |
| capturedAt | When the connector observed the change |
| publishedAt | When the broker received the message |
| processedAt | When the consumer finished processing |

There is usually latency between milestones. A **newer capturedAt** does not prove a **newer business payload**; an old event might be replayed today.

To measure freshness, distinguish **commit-to-capture**, **capture-to-publish**, **publish-to-process**, and **end-to-end** latency.

## 39. CorrelationId and CausationId

A checkout flow:

~~~text
correlationId=checkout-551

PlaceOrder command-1
  -> OrderPlaced evt-1
  -> StockReserved evt-2 (causation=evt-1)
  -> PaymentAuthorized evt-3 (causation=evt-1)
  -> OrderConfirmed evt-4 (causation=evt-3)
~~~

CDC may carry source transaction metadata or application fields, but **cannot automatically deduce an accurate correlation graph** if the producer never stored those IDs.

Distinguish the request/trace ID of each HTTP attempt from a **business operation ID** that stays stable across retries.

## 40. DELETE from Three Perspectives

**State tombstone:**

~~~json
{
  "_id": "doc-42",
  "deleted": true,
  "revision": 19
}
~~~

**Business event:**

~~~json
{
  "eventId": "evt-delete-900",
  "eventType": "DocumentDeleted",
  "documentId": "doc-42",
  "revision": 19,
  "actorId": "user-11"
}
~~~

**CDC record:**

~~~json
{
  "operation": "DELETE",
  "documentKey": {"_id": "doc-42"},
  "sourcePosition": "opaque-901"
}
~~~

If an application uses soft deletes, CDC may record an **UPDATE** rather than a DELETE.

A CDC DELETE alone does not tell you:

- Did a user intentionally delete it or did TTL/cleanup delete it?
- Was a shared object deleted or only hidden from one user?
- Is the data subject to erasure under a privacy requirement?
- Have all caches/projections/backups been deleted?

The business event and deletion lifecycle must define scope alongside explicit semantics.

## 41. Preventing Resurrection of Stale Data Due to Out-of-Order Delivery

Timeline:

~~~text
v18: DocumentUpdated.
v19: DocumentDeleted.

Consumer receives:
  DELETE v19.
  UPDATE v18 (arrives late).
~~~

If the consumer merely does:

~~~text
DELETE search document.
UPSERT v18.
~~~

then the deleted document can **reappear**.

A tombstone or version floor is needed:

~~~text
projection[doc-42].maxAppliedVersion=19
projection[doc-42].deleted=true

incoming v18:
  ignore.
~~~

If revision metadata is completely deleted on DELETE, event v18 might be interpreted as a CREATE. Tombstone garbage collection must account for how long the source/consumers could still replay old events.

## 42. Why a DELETE Event Differs from a Data Erasure Request

~~~text
Command:
  EraseUserPersonalData(user-11)

Business event:
  UserDataErasureRequested(user-11)

CDC:
  DELETE users/user-11
~~~

A single CDC DELETE must not be treated as **erasure complete**.

Data may still remain in:

- Search index.
- Redis cache.
- Analytics projections.
- Object attachments.
- Backups.
- Offline devices.

If the product emits **UserDataErasureCompleted**, the producer must define completion proof and scope boundaries, rather than emitting it just because deleting one row succeeded.

## 43. Schema Evolution Has Three Layers

1. **Persistence schema:** field/collection names in the source.
2. **Business event schema:** domain event contract.
3. **CDC envelope schema:** format of the engine/connector.

Example:

~~~text
MongoDB:
  rename status -> paymentState.

Domain event:
  OrderPaid still has orderId + amount + currency.

CDC direct consumer:
  must update mapping to paymentState.
~~~

Decoupling domain events from the storage schema reduces coupling, yet event schemas **still require versioning/compatibility**.

Do not use the same version number for persistence, aggregate, and event schemas if they evolve independently.

## 44. Event Versioning and Backwards Compatibility

Event v1:

~~~json
{
  "eventType": "PaymentCaptured",
  "eventVersion": 1,
  "amount": 500000
}
~~~

Event v2:

~~~json
{
  "eventType": "PaymentCaptured",
  "eventVersion": 2,
  "amount": 500000,
  "currency": "VND"
}
~~~

Adding currency looks simple, yet an older consumer might default amount to a different currency unit.

Principles:

- Declare required/optional fields.
- Make additive changes with compatible semantics when possible.
- Do not reuse a field name for a new meaning.
- Use schema contract tests or a schema registry where appropriate.
- Use an upcaster/migration if consumers need to read older event history.
- Ensure replaying v1 is not misinterpreted under v2 rules.

**Event schema version differs from aggregate version**, and differs from CDC connector version.

## 45. Correction Events Instead of Silently Editing History

Suppose:

~~~text
PaymentCaptured amount=500000.
Reconciliation discovers settled amount is 450000.
~~~

You should not silently edit historical events, leaving consumers with inconsistent histories.

Instead, you can emit:

~~~text
PaymentCaptureCorrected
ReconciliationAdjustmentRecorded
RefundIssued
~~~

depending on the business reality. A correction event references the prior fact and states the reason/changed amount.

**A past event can be wrong and need correction**, but a correction is an event with its own meaning; it is not identical to a CDC UPDATE modifying an old payload.

## 46. Initial Snapshot and CDC Catch-Up

A new search index needs to backfill 100 million documents while the source continues receiving writes.

Process:

~~~text
1. Establish snapshot/checkpoint S.
2. Backfill data as of logical point S.
3. Capture changes occurring from S per the protocol.
4. Apply with version guards/idempotency.
5. Reconcile source and projection.
6. Cutover.
~~~

Do not do:

~~~text
Scan all documents.
Then enable CDC starting from the current time.
~~~

because writes occurring during the scan can be lost.

Considerations:

- Snapshot consistency across multiple pages.
- Events occurring during the backfill.
- DELETE/tombstone propagation.
- Cursor retention.
- Records scanned twice.
- Source load/rate limiting and checkpointing.

## 47. CDC Retention Is Usually Finite

Example:

~~~text
Consumer checkpoint=900.
Consumer is offline for too long.
Log containing position 901 has been purged.
Consumer cannot resume from 900.
~~~

Correct response:

- Detect **expired/invalid resume token**.
- Do not blindly reset position=latest and assume it is in sync.
- Re-bootstrap state via snapshot + catch-up.
- Reconcile deletes and versions.
- Plan log/broker retention according to offline SLAs.

**A CDC stream is not a permanent event store/audit log by itself.**

If multi-year history is required, a dedicated store with its own schema and compliance policy is needed.

## 48. Retention Differs Across State, Outbox, CDC, and Event Log

~~~text
Order state:
  retained per business/legal requirements.

Outbox:
  retained long enough to publish/recover per policy.

Source CDC log:
  bounded by engine/configuration.

Broker event log:
  retention/compaction policy.

Business ledger/audit:
  retained per separate requirements.
~~~

Do not promise a one-year replay if the outbox/broker only retains a few days and there is no event archive.

Do not delete the outbox too early before consumers have an independent recovery mechanism. At the same time, do not retain payloads containing PII indefinitely without a requirement and proper safeguards.

## 49. Log Compaction Differs from Storing Complete Domain History

A state-oriented compacted log:

~~~text
key=order-101, value=CREATED
key=order-101, value=PAID
key=order-101, value=SHIPPED
~~~

After key-based compaction, only the latest value may remain within policy limits.

This works well for bootstrapping **near-current state**.

However, if the domain needs the complete sequence:

~~~text
OrderCreated
PaymentCaptured
OrderShipped
~~~

then PaymentCaptured cannot be discarded simply because a newer OrderShipped arrived.

**State compaction and append-only business history have different retention semantics.**

## 50. Replay Must Avoid Side Effects

When rebuilding the search index:

~~~text
Reprocess OrderPaid event -> update search projection.
~~~

This **should not simultaneously**:

~~~text
Re-send receipt email.
Capture payment again.
Award loyalty points again.
~~~

Safeguards:

- Separate projection replay from external actions.
- Idempotent inbox/ledger on consumers.
- Distinguish rebuild mode from live mode when necessary.
- Trigger side effects only if the contract genuinely requires them and protections are in place.
- Reuse the same eventId rather than generating a new ID during replay.

A domain event is a historical fact, not permission to re-execute every past side effect.

## 51. Case Study: Revenue

A flawed report:

~~~text
Whenever CDC sees order.status become PAID:
  revenue += order.totalAmount
~~~

Fails when:

- An order is updated/reconciled multiple times.
- There are refunds and partial captures.
- A migration updates status.
- CDC messages are redelivered.
- Current amount differs from settled amount.
- An order has multiple payment attempts.

A proper design depends on the domain:

- A financial ledger with stable transaction identities.
- Recognized PaymentCaptured/RefundIssued/SettlementRecorded events.
- Unique business keys to avoid double counting.
- Clear gross/net/currency/settlement rules.
- Reconciliation against the authoritative financial source.

**The PAID state is not the entire payment collection history, and a CDC UPDATE is not a financial transaction voucher.**

## 52. Case Study: Customer Loyalty Points

If the Loyalty consumer listens to every status=PAID CDC UPDATE and adds 10 points, duplicate delivery or a migration can inflate points incorrectly.

One design:

~~~text
Producer:
  OrderPaid eventId=evt-900.

Consumer:
  IF inbox[(loyalty,evt-900)] absent:
      INSERT loyalty ledger event
      APPLY/project points
      SAVE inbox marker
~~~

If the business rule only awards points **once per order**, add a unique key:

~~~text
(tenantId, orderId, rewardType)
~~~

because even two different valid eventIds could contend on the same business invariant.

## 53. Case Study: Search Index Synchronization

The search index needs:

~~~text
tenantId
orderId
status
createdAt
productNames
sourceVersion
~~~

Here, **state CDC** may be more appropriate than forcing consumers to understand dozens of business events.

Pipeline:

1. Bootstrap snapshot.
2. Capture INSERT/UPDATE/DELETE.
3. Decode patch or full image per source.
4. Write with a sourceVersion guard.
5. Reconcile missing/stale/extra IDs.
6. Manage schema mapping and backfills.
7. Block queries across the wrong tenant/permissions.
8. Recover when the CDC cursor expires.

Do not create a dedicated domain event just to say “the updatedAt field changed” if search only needs current state.

## 54. Case Study: Access Permissions and Data Deletion

Access to a document is revoked:

~~~text
Business:
  DocumentAccessRevoked(user-B, doc-42)

State:
  ACL no longer contains user-B.

CDC:
  UPDATE documents/doc-42 or ACL collection.
~~~

Search/caches may sync asynchronously. If revocation must take effect immediately, the **read authorization path** must not rely solely on a stale projection.

Similarly, **DocumentDeleted** is not necessarily **DataErasureCompleted**. Replicas, backups, and offline clients have their own handling scopes.

## 55. Multi-Region Requires Controlling the Event Origin

Suppose MongoDB or another NoSQL database has state replication across regions.

Consumers in region A and B might both observe a replicated change. If both turn that change into an OrderPaid domain event, the fact may be emitted twice.

You must determine:

- Which region/leader/aggregate owner is authorized to create domain events.
- Whether a stable eventId is preserved across replication/replay?
- Could replica application be mistaken for a new business action?
- Do transaction versions/generations remain valid upon failover?
- How does multi-region conflict resolution affect state/events?

Do not infer from a wall-clock timestamp that one region always holds fresher business truth than another.

## 56. CDC and PII

CDC with before/after images may contain:

~~~text
Old and new email addresses.
Shipping addresses.
User profile information.
Payment metadata.
Document content.
~~~

Every new stream/broker/topic can become a **copy of sensitive data**.

Required measures:

- Field classification/allowlisting.
- Payload minimization as needed.
- Encryption and access controls.
- Tenant isolation.
- Retention/replay policy.
- Access auditing and incident response.
- Checking data deletion/erasure scope across event history and backups.

**An immutable log does not exempt you from obligations to protect or delete personal data.** Depending on requirements, use tokenization, encryption/crypto-shredding, bounded retention, or an architecture separating PII from long-lived facts.

## 57. Technical Audit, Business History, and Backups Differ

| Purpose | Typically appropriate source |
|---|---|
 Recovering a service after an incident | Backup/snapshot + logs |
 Tracing a business timeline | Domain events/ledger |
 Tracking who edited a field/read a record | Technical audit |
 Syncing read models | CDC/change streams |
 Checking duplicate operations | Idempotency/inbox/ledger |

A backup taken at 10:00 does not necessarily tell who captured a payment at 09:50 if history was not recorded.

A short-retention CDC stream is insufficient for long-term auditing.

A domain event log also does not replace full database backups, infrastructure/configuration, and recovery plans.

## 58. Observability for the Event Pipeline

| Metric | Question |
|---|---|
| cdc_capture_lag | How long from source commit to connector? |
| cdc_checkpoint_age | How far behind the source is the consumer? |
| outbox_backlog_age | How long have committed events waited unpublished? |
| event_publish_retry_total | Are ACKs being lost or timing out? |
| duplicate_event_delivery_total | How much redelivery is occurring? |
| consumer_processing_lag | How long from event to effect? |
| dead_letter_count | Are consumers failing on payload/schema? |
| schema_incompatibility_total | Are event versions compatible? |
| projection_version_gap | Is the read model behind the source? |
| delete_propagation_lag | How long from DELETE to search/cache? |
| reconciliation_mismatch_total | Are source and projection out of sync? |
| snapshot_backfill_progress | How far has the bootstrap progressed? |
| stream_retention_headroom | How much time remains for the consumer to resume? |

Do not turn every eventId/orderId into an unbounded-cardinality metric label. Use protected tracing/logs to investigate specific events.

## 59. Runbook: State Is PAID but Consumer Has No Event

1. Identify the authoritative order/payment state and business operation ID.
2. Check whether the producer confirmed the event and wrote it to the outbox.
3. If the outbox entry is missing while state committed, inspect transaction boundaries, retries, and producer bugs.
4. If the outbox entry exists, check relay checkpoint, lag, publish retries/ACKs.
5. Check broker retention/consumer subscription.
6. Check dead-letter queues, schema incompatibility, and retries.
7. Check the inbox/ledger: the consumer may have processed it, then lost the ACK.
8. If replaying, use **the same logical eventId**, do not invent a new fact.
9. Reconcile business uniqueness so points/emails are not issued twice.
10. Fix the root cause, add alerts and fault tests.

Do not patch the issue by emitting a new OrderPaid with a new ID before knowing whether the original effect already occurred.

## 60. Runbook: Source and Projection Out of Sync

~~~text
Source:
  order-101 status=PAID version=7

Search:
  order-101 status=PENDING_PAYMENT version=6
~~~

Check:

1. Did CDC observe the v7 change?
2. Has the consumer checkpoint moved past the v7 position?
3. Was there a schema decode error or dead-letter entry?
4. Did an out-of-order v6 overwrite v7?
5. Does the version guard compare and write atomically?
6. Did an expired cursor cause v7 to be lost?
7. Was a DELETE/tombstone dropped by mistake?
8. Did the rebuild from source apply rate limiting and catch-up?
9. Have endpoints converged after repair?
10. Is automated reconciliation in place to detect drift early?

**Rebuilding a projection from state** differs from **replaying business events**; avoid triggering external side effects when only repairing a read model.

## 61. Fault Testing Matrix

| Scenario | Expected outcome |
|---|---|
| DB commits, app crashes before broker publish | Outbox preserves event intent |
| Broker publishes, ACK lost | Consumer deduplicates |
| One domain fact writes multiple collections | Not counted as multiple events |
| Migration updates status to PAID | Does not emit fake PaymentCaptured |
| Consumer receives v8 before v7 | Proper version/gap policy applied |
| DELETE v9 followed by UPDATE v8 | Does not resurrect projection |
| Snapshot scan during concurrent UPDATE | No missed records between snapshot and CDC |
| Resume token expires | Full rebuild/catch-up |
| Event schema v2 appears | Consumers handle compatibly or fail clearly |
| History replay | No extra charges/emails |
| Consumer crashes after effect before checkpoint | Inbox/effect recovery |
| Multi-region replay/replication | Does not multiply domain facts |
| CDC contains PII | Proper access/retention controls |
| Backfilling many records | Source SLO remains protected |

Fault tests must check source state, event identity, consumer business effects, and checkpoints; simply seeing a broker message arrive is insufficient.

## 62. Choosing a Source by Purpose

~~~mermaid
flowchart TD
    A["What does the consumer need?"] --> B{"Near-current state?"}
    B -->|"Yes"| C["State API / CDC / projection"]
    B -->|"No"| D{"Business fact?"}
    D -->|"Yes"| E["Business events / outbox / event store"]
    D -->|"No"| F{"Mirror mutations?"}
    F -->|"Yes"| G["CDC / change feed"]
    F -->|"No"| H["Clarify use case"]
    C --> I["Version, DELETE, snapshot, freshness"]
    E --> J["Event meaning, ID, ordering, replay"]
    G --> K["Source position, retention, before/after"]
    I --> L["Idempotency + recovery + security"]
    J --> L
    K --> L
~~~

Design steps:

1. Write down the question the consumer needs to answer.
2. Determine whether it needs **current state**, **a fact that occurred**, or **storage mutations**.
3. Choose the authoritative source of data.
4. Define the event contract if domain reactions are needed.
5. Choose CDC if projections/mirrors are needed.
6. Choose transactions/outbox or an event store as required for correctness.
7. Design event IDs, source versions, ordering, and idempotency.
8. Handle DELETE, schema evolution, and PII.
9. Define snapshot/replay/retention/recovery policies.
10. Build metrics, reconciliation, and fault tests.

## 63. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
|---|---|---|
| “Order PAID means just paid” | State may come from migration/reconciliation | Fact must be verified by domain |
| “CDC UPDATE is a domain event” | Storage does not know every cause | Domain contract |
| “One business op = one CDC record” | Multiple writes per transaction | Different granularity |
| “One CDC record = one business op” | Technical writes also exist | Select explicit business facts |
| “CapturePayment command = PaymentCaptured” | Commands can fail | Event follows recognized fact |
| “Event name proves the fact” | Producers can emit erroneously | Commit/invariants |
| “Event must contain full document” | Coupling and PII | Contract-driven payload |
| “Current state is full history” | Drops past states | Separate event/audit history |
| “CDC = event sourcing” | CDC reflects writes | Event sourcing treats facts as authority |
| “CQRS forces event sourcing” | Two independent choices | Understand exact scope |
| “Two API calls in a Java method are atomic” | Crash between DB and broker | Outbox |
| “Outbox guarantees broker delivers once” | Relay can retry | Idempotent consumer |
| “Broker offset = eventId” | Republish creates new offset | Logical event ID |
| “Timestamp gives global order” | Clock skew/retry/partition | Aggregate version/scope |
| “CDC always has before image” | Sources/configs differ | Check contract |
| “MongoDB updateLookup is an immutable commit after-image” | Distinct lookup timing semantics | Do not assume exact before/after |
| “DynamoDB Streams store forever” | Stream retention is finite | Separate history store |
| “Cassandra CDC creates business events automatically” | Commit log changes lack domain context | Outbox/event producer |
| “CouchDB _changes resolves domain conflict automatically” | Revision replication differs from business | Application policy |
| “Redis keyspace notifications are durable history” | Pub/Sub has gaps | Appropriate transport |
| “CDC DELETE = erasure complete” | Backups/caches remain | Deletion lifecycle |
| “Deleting search row finishes the job” | Stale UPDATE can re-upsert | Version floor/tombstone |
| “Snapshot then enable CDC from latest” | Misses writes during scan | Snapshot + catch-up |
| “Rebuilding index requires replaying emails” | Side effects get duplicated | Separate projection replay |
| “Event schema and DB schema share a version” | They evolve independently | Versioned contracts |
| “Immutable events cannot fix mistakes” | Correction is a new fact | Compensating/correction events |
| “Change stream suffices for multi-year audit” | Limited retention/meaning | Separate audit/event ledger |
| “CDC captured means consumer processed” | Multi-stage transport | End-to-end metrics |

## 64. Hands-on Exercises

### Exercise 1 — Classify Three Records

Given:

~~~text
A. orders/order-101 status=PAID, version=7.
B. PaymentCaptured(paymentId=pay-101, amount=500000).
C. UPDATE orders/order-101 PENDING_PAYMENT -> PAID.
~~~

Classify each as state, domain event, or CDC; state what each one does not prove on its own.

### Exercise 2 — Command and Event

Distinguish PlaceOrder, OrderPlaced, CapturePayment, PaymentCaptureDeclined, and RefundIssued by command/fact/outcome semantics.

### Exercise 3 — One Fact, Many Writes

OrderPlaced creates an order, inventory reservation, payment intent, and outbox record. Sketch the number of CDC records vs. business facts; why must CDC records not be counted as orders?

### Exercise 4 — One UPDATE, Multiple Meanings

A document changes status, couponRedeemed, and loyaltyEligible simultaneously. Propose domain events and explain how to verify them.

### Exercise 5 — Migration Triggering Fake Events

A migration updates every status PAYMENT_DONE to PAID. If a consumer emits PaymentCaptured from the status UPDATE, what risks arise?

### Exercise 6 — State Does Not Keep History

An order is currently SHIPPED, and you want to measure the duration between PaymentAuthorized and PaymentCaptured. What additional data needs to be stored?

### Exercise 7 — Event Envelope

Design OrderPaid v1 containing eventId, aggregateId/version, amount/currency, occurredAt, and correlationId. Which fields should be omitted to minimize PII?

### Exercise 8 — Notification vs. Carried State

A search consumer needs the full current state, while Notification only needs to know OrderShipped. Should you use event notification, state transfer, or CDC?

### Exercise 9 — DB Commit Before Publish

State commits, but the process crashes before publishing to the broker. Design a transactional outbox so the event is not lost.

### Exercise 10 — Publish Before Commit

The broker receives OrderPlaced before the DB rolls back. What erroneous side effects could consumers trigger? Why does reversing the two operations fail to achieve atomicity?

### Exercise 11 — MongoDB Transaction

Write pseudocode for a conditional update on expected version and an outbox insert; explain why `matchedCount` must be checked.

### Exercise 12 — CDC Business Collection vs. Outbox

Choose sources for the Search index and Loyalty consumer, specifying schema, event IDs, and replay strategy.

### Exercise 13 — Event Sourcing

Construct an event stream with OrderCreated, PaymentAuthorized, PaymentCaptured, and OrderShipped; create a snapshot after seq3 and apply seq4.

### Exercise 14 — CDC Is Not Event Sourcing

20 CDC records include 15 technical metadata changes. Why is simply labeling all of them OrderUpdated insufficient to build a domain timeline?

### Exercise 15 — MongoDB Change Streams

Explain operationType, documentKey, updateDescription, fullDocument updateLookup, pre-image, and resume token. Which fields require explicit configuration?

### Exercise 16 — DynamoDB Streams

Compare KEYS_ONLY, NEW_IMAGE, OLD_IMAGE, and NEW_AND_OLD_IMAGES when building a state projection.

### Exercise 17 — Cassandra CDC

An order is denormalized across three tables; why must three row changes not emit three OrderPlaced events?

### Exercise 18 — CouchDB _changes

An offline client syncs documents and DELETEs. What does _changes solve? Why doesn't it determine DocumentApproved on its own?

### Exercise 19 — Redis Keyspace Notifications

A team uses expired notifications as the source for ReservationExpired. Analyze the retention/durability/timing limitations.

### Exercise 20 — Snapshot + CDC

Ingest 100 million documents while the source continues accepting writes. Design checkpoints, consistent snapshots, catch-up, DELETE handling, and cutover.

### Exercise 21 — Expired Cursor

A connector was offline longer than the log retention window. Why does resuming from latest cause data loss and require a full bootstrap?

### Exercise 22 — Duplicate Events

evt-900 is published twice due to a lost ACK. Design an inbox/ledger so that 10 points are awarded only once.

### Exercise 23 — Broker Offsets

evt-900 has offsets 120 and 125 after republishing. What should the consumer deduplicate on, and what role does the offset play?

### Exercise 24 — Out-of-Order

A search consumer receives v8 before v7. Propose a version guard for full-state replacement and gap handling for a delta stream.

### Exercise 25 — DELETE Resurrection

A consumer receives DELETE v19 followed by UPDATE v18. Design a tombstone/version floor.

### Exercise 26 — Schema Evolution

MongoDB renames the field status to paymentState, while the OrderPaid event must remain stable. Analyze the impacts on CDC consumers and event consumers.

### Exercise 27 — Correction

PaymentCaptured amount=500000, but settlement was only 450000. Design a correction event and audit trail.

### Exercise 28 — Revenue Analytics

A report counts every UPDATE status=PAID. Analyze double-counting, refunds, partial captures, and migration cases.

### Exercise 29 — Multi-Region

Two regions both emit OrderPaid upon receiving replication changes. Design a single event producer authority and stable IDs.

### Exercise 30 — PII

CDC before/after images contain emails and addresses. Design field minimization, ACLs, encryption, retention, and deletion policies.

### Exercise 31 — Observability

Propose a dashboard for CDC capture lag, outbox backlog, publish retries, consumer processing lag, dead-letters, version gaps, and delete propagation.

### Exercise 32 — Debugging a Missing Event

Order state is PAID, but Loyalty did not receive OrderPaid. Write a runbook spanning DB, outbox, connector, broker, inbox, and effect ledger.

### Exercise 33 — Designing a Complete Architecture

A platform uses MongoDB for orders/payments, DynamoDB for user preferences, Redis cache, a search index, and Kafka. Requirements include shipping emails, loyalty points after payment, search by status, revenue analytics, and per-tenant deletion. Describe:

1. Authoritative state and read models.
2. Business events per workflow.
3. Changes suitable for direct CDC consumption.
4. Transactional outbox and idempotent inbox.
5. Snapshot/backfill/catch-up for search.
6. Event IDs, aggregate versions, ordering.
7. DELETE/tombstones and preventing out-of-order resurrection.
8. Security/PII/retention.
9. Recovery when a resume token is lost.
10. Fault tests, reconciliation, and metrics.

### Exercise 34 — Identifying Flawed Designs

A team proposes:

~~~text
Every MongoDB UPDATE -> one BusinessEvent.
Event name derived from the changed field.
Broker offset as the idempotency key.
If cursor is lost, resume from latest.
DELETE only removes the search doc without keeping a version.
Replaying events will re-send all emails.
~~~

Identify each flaw, its consequence, and the alternative design.

---

**Conclusion:** **State data** describes what an object looks like at a given version; a **business event** is a meaningful fact recognized by the producer according to the domain; and a **CDC record** describes a mutation at the storage source. One business operation can create many writes, one write can carry multiple or zero business meanings, and the same state can originate from multiple causes. Use **state/CDC** when syncing current values, **domain events/outbox** when reacting to business truths, and **event sourcing** only when event history has been chosen as the authoritative source with dedicated replay semantics. Every pipeline must define **identity, transaction boundaries, idempotency, ordering, versioning, snapshot/catch-up, DELETE, schema evolution, retention, privacy, and recovery**. Properly distinguishing these three kinds of data makes NoSQL integration more accurate, preventing technical changes from turning into business transactions or duplicating effects when networks and consumers fail.
