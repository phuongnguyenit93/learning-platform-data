# Synchronizing a Derived Data Store and Handling Duplicate Events

When an application stores business data in MongoDB but needs to query by customer in DynamoDB, search in OpenSearch, and accelerate reads with Redis, data across those systems **does not synchronize automatically**. A change committed at the source may arrive late at the derived store, be delivered multiple times, arrive out of order, or be applied successfully while the consumer loses the ACK. If the design assumes "every event is processed exactly once," a single retry can increment a counter twice, regress a booking state, or resurrect a deleted record.

**"Synchronizing a Derived Data Store and Handling Duplicate Events"** belongs to the **Integrated Practice** chapter of the **NoSQL Database** module. This is an end-to-end workshop: from identifying the **authoritative data source**, publishing changes via a **transactional outbox**, consuming over **at-least-once** delivery, applying **revision-conditional** updates to the read model, through **backfill, CDC catch-up, observability, and fault injection drills**.

A running example throughout this lesson is a car rental system:

- **MongoDB** is the authoritative source for `Booking`.
- An **outbox** stores change events in the same transaction as the booking update.
- A **relay/broker** delivers events to consumers and may redeliver them.
- **DynamoDB** is the derived store `bookings_by_customer` optimized for reads.
- Java 17 runs the projector, checks for duplicates/out-of-order events, and performs reconciliation.
- Redis and OpenSearch are discussed as extension targets, not as the source holding booking invariants.

The lesson has two practice levels: a **standalone Java 17 simulation** to observe the exact logic, and **implementation sketches with real NoSQL APIs** to replace the adapters. The simulation code does not pretend to provide the durability, distributed transactions, or exactly-once guarantees of a production system.

## Learning Objectives

After completing this lesson, you will be able to:

1. Diagram the flow: source change → outbox → relay/broker → projector → read model.
2. Explain **why an event can be delivered multiple times** even when both publisher and consumer are written correctly.
3. Design events with **full state needed to reconstruct projection state** and a reliable `aggregateRevision`.
4. Apply **conditional writes/CAS on the derived store itself** to prevent duplicates and out-of-order regressions.
5. Retain **versioned tombstones** so an old event does not resurrect a deleted booking.
6. Distinguish **state projection idempotency** from **business side-effect idempotency**.
7. Write a Java 17 projector that handles an intentionally faulted event stream.
8. Design a **snapshot + CDC handoff** that does not drop changes during backfill.
9. Measure lag, watermarks, mismatches, and `applied / duplicate / stale / conflict` outcomes.
10. Choose ACK/retry/DLQ/reconciliation policies and test them with failure injection.

> **Core Principle:** **At-least-once delivery + conditional, idempotent updates** can produce **a final state effect equivalent to applying each event once** within a proven scope; that is **not synonymous with exactly-once delivery**, nor does it automatically guarantee that side effects in payments, emails, or multiple data stores occur only once.

---

# Part I — Problem Statement, Data, and Contracts

## 1. Why Have a Derived Data Store?

A business query:

```text
GET /customers/{customerId}/bookings?status=CONFIRMED
```

may need to view a customer's bookings over multiple months, paginated chronologically and filtered by status. The canonical data in MongoDB may be optimized by `bookingId`, while the read API needs a read model keyed by `tenantId + customerId`.

Instead of forcing every query to scan or re-aggregate the source, we build a projection containing only the fields required by the read path.

### 1.1. Canonical Store vs. Derived Store

| Attribute | Canonical store | Derived store |
| --- | --- | --- |
| Purpose | Preserve business state/invariants | Serve specific read queries |
| Authority to decide valid bookings | Yes | No |
| Update method | Authoritative command/transaction | From changes/events |
| Rebuildable from source? | Not by default | Must have a rebuild plan |
| Latency | Driven by command API | Driven by lag/freshness contract |
| Handling accidental deletes | Backup/PITR and business recovery | Rebuild from clean source |
| Triggering side effects | Per controlled workflow | Not by default |

### 1.2. Do Not Use the Read Model to Confirm Vehicle Availability

The DynamoDB read model or OpenSearch might not reflect a new booking for several seconds. If `reserve()` relies on a stale read model to decide whether a vehicle is available, the system can double-book. Commands must use an appropriate authoritative/conditional reservation protocol.

---

## 2. Practice Architecture

```mermaid
flowchart LR
    API[Java Booking API] --> SRC[(MongoDB bookings)]
    API --> OUT[(MongoDB outbox)]
    SRC -. same local transaction .- OUT
    OUT --> RELAY[Outbox relay / CDC]
    RELAY --> BROKER[At-least-once broker]
    BROKER --> CONSUMER[Java projector]
    CONSUMER --> DST[(DynamoDB read model)]
    CONSUMER --> OBS[Metrics and retry / DLQ]
    DST --> READ[Customer booking query API]
```

In the diagram, **Booking and Outbox must commit within the same transactional scope supported by the source technology**, not as two separate writes across two services.

### 2.1. When Duplicates Can Occur

- The relay publishes an event but crashes before marking the outbox item as sent.
- The broker delivers an event, and the consumer crashes before ACKing.
- The consumer writes to DynamoDB successfully, but the ACK response times out.
- The broker redelivers because the lease/visibility timeout expires.
- The consumer intentionally replays from an older checkpoint.
- Snapshot backfill and CDC both emit updates for the same booking.
- An operator replays the DLQ to reprocess failed events.

### 2.2. When Data Loss Can Occur

- Source update succeeds, but a separate event publish fails.
- The outbox is purged before the relay/consumer finishes reading it.
- The CDC resume token expires or the change log is truncated.
- The consumer ACKs before writing durably to the destination.
- The DLQ is treated as a place to "ignore" events without reconciliation.

The design must handle **both duplicate delivery and potential missing events**, not just one of them.

---

## 3. Concrete Data Problem

A canonical booking document:

```json
{
  "_id": "booking-1001",
  "tenantId": "rental-a",
  "customerId": "customer-42",
  "vehicleId": "vehicle-77",
  "status": "CONFIRMED",
  "totalMinorUnits": 790000,
  "currency": "VND",
  "revision": 12,
  "createdAt": "2026-11-14T08:00:00Z",
  "updatedAt": "2026-11-14T08:05:00Z"
}
```

Read model optimized by customer:

```json
{
  "pk": "TENANT#rental-a#BOOKING#booking-1001",
  "gsi1pk": "TENANT#rental-a#CUSTOMER#customer-42",
  "gsi1sk": "2026-11-14T08:00:00Z#booking-1001",
  "bookingId": "booking-1001",
  "status": "CONFIRMED",
  "totalMinorUnits": 790000,
  "currency": "VND",
  "projectionRevision": 12,
  "deleted": false
}
```

These keys and fields are an **illustrative model** only; GSI/PK design must be validated against access patterns, load distribution, limits, and security.

### 3.1. Copy Only What Is Needed

Do not copy full customer details, PII, payment credentials, or internal notes into the read model by default. Every projection creates an additional copy where access control and deletion policies must be enforced.

### 3.2. One Booking Maps to One Projection Row

In this lesson, **the destination row identity is stable by `(tenantId, bookingId)`**. If `customerId` changes, the GSI attributes update on the same row instead of deleting and inserting two independent rows. That keeps conditional revision protection intact on a single item.

### 3.3. A System May Need Multiple Projections

`bookings_by_vehicle`, `bookings_by_customer`, and `search_bookings` may require different sinks. Each sink must have its own checkpoint, idempotency, error budget, and rebuild capability.

---

## 4. Versioned Event Contract

A complete state-change event:

```json
{
  "eventId": "evt-4c6f7e",
  "schemaVersion": 1,
  "eventType": "BookingSnapshotChanged",
  "tenantId": "rental-a",
  "bookingId": "booking-1001",
  "aggregateRevision": 12,
  "operationId": "api-req-1009",
  "occurredAt": "2026-11-14T08:05:00Z",
  "deleted": false,
  "after": {
    "customerId": "customer-42",
    "vehicleId": "vehicle-77",
    "status": "CONFIRMED",
    "totalMinorUnits": 790000,
    "currency": "VND",
    "createdAt": "2026-11-14T08:00:00Z"
  }
}
```

### 4.1. Role of Each Field

| Field | Role |
| --- | --- |
| `eventId` | Distinguishes a specific event; supports logging/dedupe/tracing |
| `operationId` | Groups attempts belonging to the same logical business command |
| `schemaVersion` | Indicates how to decode/upcast the payload |
| `tenantId`, `bookingId` | Aggregate identity and authorization scope |
| `aggregateRevision` | Authoritative ordering **within one aggregate** |
| `occurredAt` | Audit/observability; does not replace commit ordering |
| `deleted` | Tombstone flag for deleted state |
| `after` | Full minimal state required to reconstruct the projection |

### 4.2. `schemaVersion` Is Not `aggregateRevision`

`schemaVersion=2` means the event format has been upgraded. `aggregateRevision=12` means the booking has reached its 12th state according to the source protocol. Do not compare these two kinds of versions against each other.

### 4.3. Timestamps Are Not a Safe Overwrite Condition

If clients across two regions have clock skew, a larger `occurredAt` does not prove an event is newer. The projection update condition must use the revision/commit position **issued by the source authority**.

---

## 5. Choosing Full-State Events for This Lab

There are two event styles:

**Delta:**

```json
{
  "bookingId": "booking-1001",
  "aggregateRevision": 13,
  "delta": {"status": "CANCELLED"}
}
```

**Full-state snapshot:**

```json
{
  "bookingId": "booking-1001",
  "aggregateRevision": 13,
  "deleted": false,
  "after": {
    "customerId": "customer-42",
    "status": "CANCELLED",
    "totalMinorUnits": 790000,
    "currency": "VND"
  }
}
```

### 5.1. Why Choose Full-State?

If event revision 13 is delivered before revision 12, a projector storing only **the latest state** can apply rev13 and discard rev12, provided rev13 genuinely contains all state needed for the projection. With deltas, skipping rev12 can leave other fields or counters missing an update.

### 5.2. Conditions Allowing Revision Skipping

- Revision is monotonic per booking.
- Full-state events represent **post-commit** state.
- The projector is a pure state projection with no transition-dependent side effects.
- Required fields are never inferred from older skipped events.
- Delete tombstones carry a revision and are retained long enough.
- No parallel writers generate two histories with the same revision.

### 5.3. When Every Event Must Be Processed

For ledgers, increments, booking audits, or email notifications, **you must not skip rev12 just because rev13 arrived first**. You must detect gaps, preserve ordering, dedupe `eventId`, and ensure separate side-effect idempotency.

---

## 6. Three Different Meanings of "Duplicate"

### 6.1. Delivery Duplicate

The broker redelivers the same `eventId` because an ACK was lost.

```text
evt-12 -> consumer -> destination applied
          ACK lost
evt-12 -> consumer again
```

### 6.2. Business Duplicate

The application resends a command with a new `operationId` even though the previous request already committed.

```text
reserve(vehicle-77) -> timeout, but committed
reserve(vehicle-77) -> new request ID -> second booking created
```

Projector deduplication cannot fix a double-booking created **at the source**. The source must enforce idempotent commands and uniqueness invariants.

### 6.3. Semantic Duplicate

Two events have different `eventId`s but the same `aggregateRevision` and payload:

```text
evt-a: booking-1001 rev12 CONFIRMED
evt-b: booking-1001 rev12 CONFIRMED
```

This can happen when a publisher regenerates an event. For a **full-state projection**, both yield the same result. However, if the same revision carries **different payloads**, that indicates a source protocol violation requiring an alert, not silently picking the last arrival.

---

## 7. At-Most-Once, At-Least-Once, and Exactly-Once

| Delivery semantic | Property | Common consequence |
| --- | --- | --- |
| At-most-once | A message may be lost; no redelivery | Avoids duplicates but can drop events |
| At-least-once | Retries until acknowledged per protocol | Can deliver duplicates |
| Exactly-once *within a bounded scope* | A system guarantees internal transaction/dedupe per contract | Does not automatically span multiple databases and external APIs |

### 7.1. "Exactly Once" Must Not Be Stated Broadly

A broker with a transactional API still is not automatically atomic with a DynamoDB write and an HTTP payment API. You must define the boundaries: broker log, consumer offset, destination item, and side effects.

### 7.2. Practical Target

**At-least-once + idempotent sink updates + properly timed ACK + reconciliation.**

This satisfies many read-model workflows without requiring a distributed transaction across MongoDB, the broker, and DynamoDB.

---

## 8. Four Invariants to Preserve

**Invariant A — Source authority**

For any booking, only the canonical store/command protocol decides business state; a stale projection is never used as the source of truth.

**Invariant B — Revisions never regress**

\[
r_{\mathrm{projection}}(b)
\leq r_{\mathrm{source}}(b)
\]

and successful projections must never decrease `r_projection(b)` within the same epoch.

**Invariant C — Retries do not multiply effects**

If the same event is delivered \(n\) times, the final projected state equals the state produced by applying it once (under the defined preconditions).

**Invariant D — Deletes are never resurrected**

A `DELETE(rev=13)` persisted as a tombstone must not be overwritten by `UPSERT(rev=12)`.

### 8.1. Note on Source Revisions

The invariant `projection ≤ source` can only be compared when both share the same data epoch/lineage and the source issues authoritative revisions. After a source restore, you need a **new epoch/rebuild** plan rather than blindly mixing old and new revision numbers.

---

# Part II — Source Writes and the Transactional Outbox

## 9. Direct Dual-Write Has an Event-Loss Window

A naive design:

```java
saveBookingToMongoDB(booking);
publishEventToBroker(event);
```

One failure mode:

```text
MongoDB commit OK
JVM crash
Broker publish never happened
```

The booking exists, but the derived table never learns about it.

Reordering does not solve it either:

```text
Broker publish OK
MongoDB commit fails
```

The projection can reflect a state that never committed.

### 9.1. Atomicity Within the **Same Source**

Write the mutation and the outbox record in **one transaction** or the same durable atomic unit supported by the engine. Afterward, a relay can safely retry publishing.

### 9.2. An Outbox Does Not Prevent Duplicates by Itself

It eliminates the lost-change window, but the relay can resend an event after a crash. The consumer must still be idempotent.

---

## 10. Designing the Outbox Document

Example:

```json
{
  "_id": "evt-4c6f7e",
  "aggregateType": "Booking",
  "aggregateId": "booking-1001",
  "tenantId": "rental-a",
  "aggregateRevision": 12,
  "schemaVersion": 1,
  "type": "BookingSnapshotChanged",
  "payload": {
    "deleted": false,
    "after": {
      "customerId": "customer-42",
      "status": "CONFIRMED",
      "totalMinorUnits": 790000
    }
  },
  "createdAt": "2026-11-14T08:05:00Z",
  "publishState": "PENDING",
  "publishAttempts": 0
}
```

### 10.1. Keys and Uniqueness

- `eventId` is unique.
- `(tenantId, bookingId, aggregateRevision)` should never represent two different payloads; a unique constraint can enforce this if the model/source supports it.
- `operationId` supports command idempotency; it does not replace `eventId`.
- Avoid republishing with a brand-new ID when an event is merely retrying, unless downstream explicitly accepts semantic deduplication.

### 10.2. Publish State Needs Clear Semantics

`PENDING`, `LEASED`, `PUBLISHED`, and `FAILED` are operational states only. Marking `PUBLISHED` after a broker ACK still **does not guarantee the consumer has applied the event**; downstream monitoring and reconciliation are still needed.

### 10.3. Outbox Retention

Do not delete old outbox records solely because the broker accepted the message if consumers have different retention or replay requirements. Design archival or source-data + CDC reconciliation so a recovery path always exists.

---

## 11. MongoDB: Transaction Writing Both Booking and Outbox

With a MongoDB deployment/version supporting transactions, a Java service can wrap `bookings` and `outbox` in one transaction scope. Equivalent logic illustrated with `mongosh`:

```javascript
const session = db.getMongo().startSession();

const rental = session.getDatabase("rental");
const bookings = rental.getCollection("bookings");
const outbox = rental.getCollection("outbox");

const bookingId = "booking-1001";
const tenantId = "rental-a";
const commandId = "api-req-1009";

try {
  session.withTransaction(() => {
    const previous = bookings.findOne({
      _id: bookingId,
      tenantId: tenantId
    });

    if (!previous) {
      throw new Error("Booking not found");
    }

    const nextRevision = previous.revision + 1;
    const nextState = "CONFIRMED";

    const update = bookings.updateOne(
      {
        _id: bookingId,
        tenantId: tenantId,
        revision: previous.revision
      },
      {
        $set: {
          status: nextState,
          updatedAt: new Date()
        },
        $inc: { revision: 1 }
      }
    );

    if (update.matchedCount !== 1) {
      throw new Error("Concurrent mutation; retry command safely");
    }

    outbox.insertOne({
      _id: "evt-" + commandId + "-" + nextRevision,
      tenantId,
      aggregateId: bookingId,
      aggregateRevision: nextRevision,
      schemaVersion: 1,
      type: "BookingSnapshotChanged",
      payload: {
        deleted: false,
        after: {
          customerId: previous.customerId,
          vehicleId: previous.vehicleId,
          status: nextState,
          totalMinorUnits: previous.totalMinorUnits,
          currency: previous.currency,
          createdAt: previous.createdAt
        }
      },
      createdAt: new Date(),
      publishState: "PENDING"
    });
  }, {
    readConcern: { level: "snapshot" },
    writeConcern: { w: "majority" }
  });
} finally {
  session.endSession();
}
```

**Illustration Caveat:** This example assumes fields other than `status` are not mutated independently outside the revision/CAS workflow; a real implementation should construct the event from the **post-update state** inside the same transaction. Additionally, the command needs an **authoritative idempotency record / unique operationId** so a retry after timeout does not apply the transition twice. Depending on your environment, `mongosh` may have different API/transaction requirements; follow the documentation for your deployed version.

### 11.1. Why Does the Filter Include `revision`?

Two commands reading revision 11 concurrently must not both apply transition rev12. Conditional writes at the source ensure every booking has a valid revision sequence.

### 11.2. Why Not Publish to the Broker Inside the Transaction Callback?

The driver may automatically retry the transaction callback on certain transient errors. Calling an external API inside the transaction can produce duplicate side effects even though the database commits only once.

### 11.3. Never Use Event Timestamps as the Source Revision

Client clocks and `new Date()` do not produce authoritative monotonic versions under concurrent writes.

---

## 12. Relay States

```text
PENDING
   |
   | claim with lease / fencing
   v
CLAIMED
   |
   | broker publish success
   v
PUBLISHED

CLAIMED -- timeout/crash --> eligible for retry
CLAIMED -- exhausted policy --> ALERT/NEEDS_ATTENTION
```

### 12.1. Claiming Requires a Lease/Token

If two relay workers read the same `PENDING` item and both publish it, both may send the message. This is **still safe** if downstream is idempotent, though it adds overhead. Use atomic claims with lease expiry.

### 12.2. Duplicates Still Happen After Publish ACK

```text
Relay publishes evt-12
Broker ACKs
Relay crashes before marking PUBLISHED
Relay restarts and republishes evt-12
```

Therefore, deduplication **must live at the consumer/sink**, not only in the relay.

### 12.3. Fencing Stale Relays

Lease expiration does not automatically stop a stalled worker from marking an outbox record `PUBLISHED`. Relay state updates should check an appropriate token/generation/condition, or the protocol must ensure duplicates remain harmless.

---

## 13. Polling Outbox or CDC Outbox?

### 13.1. Polling

The relay queries `PENDING` documents using an index and claims batches.

Pros: implemented with ordinary database APIs, easy to understand. Cons: polling load, claim races, lease management, DB maintenance.

### 13.2. Change Streams / CDC

The relay subscribes to commits on outbox documents and streams events to the broker.

Pros: lower latency depending on pipeline, less polling. Cons: **resume tokens, retention windows, topology/version constraints, backfill, restarts, and permissions**.

### 13.3. Combining Both

Use CDC for low latency, paired with periodic reconciliation over the durable outbox to recover changes missed if a resume token expires. Never assume a CDC stream has infinite history.

---

## 14. ACKs and Retries from the Broker

Whether using a Kafka-like broker, an SQS-like queue, or another mechanism, the rule is:

```text
Receive event
   |
   v
Validate schema and authorization context
   |
   v
Conditional apply / dedupe at derived store
   |
   +-- success/no-op verified --> ACK
   |
   +-- transient failure ----> do not ACK / retry with backoff
   |
   +-- poison event ---------> DLQ/park + alert + reconciliation
```

### 14.1. Never ACK Before Writing to the Destination

If the consumer ACKs first and crashes before writing to DynamoDB, the event may **never be redelivered**.

### 14.2. Write Succeeds, ACK Fails

This is a normal cause of duplicate delivery. Conditional writes at the sink must make redelivery safe.

### 14.3. Never Retry Invalid Schemas Infinitely

Events whose schema cannot be decoded must be parked in a DLQ/quarantine stream with alerts and a playbook. Do not silently drop events and leave projections permanently wrong.

---

# Part III — Idempotency and Ordering at the Derived Store

## 15. The Wrong Way to Update: Blind Upsert

A naive consumer:

```javascript
// Incorrect example for correctness when delivery is duplicate or out of order.
db.booking_views.updateOne(
  { _id: "booking-1001" },
  {
    $set: {
      status: event.after.status
    }
  },
  { upsert: true }
);
```

Flow:

```text
rev11 CONFIRMED -> apply
rev12 CANCELLED -> apply
rev11 CONFIRMED -> retry arrives
```

The final state regresses to `CONFIRMED` even though the source is `CANCELLED`.

### 15.1. Blind Upserts Cause Silent Corruption

The consumer reports success for every request; all metrics look green. Only reconciliation or a customer checking the booking reveals the wrong status.

---

## 16. Monotonic Version Apply Rule

For a **full-state projection** per booking:

\[
\mathrm{apply}(e, s)=
\begin{cases}
\mathrm{replaceState}(e), & \text{if } s=\varnothing
\text{ or } e.rev>s.rev\\
\mathrm{noOp}, & \text{if } e.rev<s.rev\\
\mathrm{noOp}, & \text{if } e.rev=s.rev
\text{ and payload is equivalent}\\
\mathrm{CONFLICT}, & \text{if } e.rev=s.rev
\text{ and payload differs}.
\end{cases}
\]

This is a **sequential specification** for verifying projector logic. In a real database, the revision check and write must be **atomic per item**, not a read-then-write in Java.

### 16.1. Why Is `eventId` Not Enough?

An event with the same revision regenerated under a different `eventId` can bypass an `eventId` dedupe table. `revision` protects **monotonic state** for full-state updates.

### 16.2. Why Must Monotonic Revisions Be Scoped to an Aggregate?

`rev12` of booking A cannot be compared against `rev13` of booking B to infer global order. Each aggregate has its own independent sequence.

### 16.3. Epoch After a Restore

When the canonical DB is restored to an earlier backup, revision numbers may step backward while the old read model still holds higher versions. You need a **new restore epoch**, rebuild, or namespace switch—never blindly disable the guard.

---

## 17. Do Not Use Client Read-Then-Write to Prevent Regressions

A broken pattern:

```text
Consumer A reads current rev=10.
Consumer B reads current rev=10.
Consumer B writes rev=12.
Consumer A writes rev=11.
```

Even though A checked `11>10`, it overwrote B's newer write.

### 17.1. Atomic Conditional Writes

The rule `incomingRevision > currentRevision` must be enforced by the database **inside a single mutation**—for example, a DynamoDB conditional expression, a MongoDB atomic per-document update, Cassandra LWT where appropriate, or an appropriate Redis Lua/CAS script.

### 17.2. ACK Only When You Know the Actual Condition

When a conditional write rejects an update, read the current revision/fingerprint to distinguish:

- Duplicate: same revision and same payload.
- Stale: current revision is higher.
- Conflict: same revision, different payload.
- Race/retryable: incoming revision is higher, but the condition failed for another reason or due to an inconsistent read.

Never treat every conditional failure as a duplicate.

---

## 18. DynamoDB: Conditional PutItem Model

Projection write rule:

```text
PK = TENANT#rental-a#BOOKING#booking-1001

Condition:
  attribute_not_exists(projectionRevision)
  OR projectionRevision < :incomingRevision
```

Pseudo-JSON request example for SDK/CLI builders (**not a verbatim runnable AWS CLI command**):

```json
{
  "TableName": "BookingCustomerView",
  "Item": {
    "pk": {"S": "TENANT#rental-a#BOOKING#booking-1001"},
    "bookingId": {"S": "booking-1001"},
    "projectionRevision": {"N": "12"},
    "deleted": {"BOOL": false},
    "status": {"S": "CONFIRMED"},
    "gsi1pk": {"S": "TENANT#rental-a#CUSTOMER#customer-42"},
    "gsi1sk": {"S": "2026-11-14T08:00:00Z#booking-1001"}
  },
  "ConditionExpression": "attribute_not_exists(#r) OR #r < :incoming",
  "ExpressionAttributeNames": {
    "#r": "projectionRevision"
  },
  "ExpressionAttributeValues": {
    ":incoming": {"N": "12"}
  }
}
```

### 18.1. Why Does `PutItem` Fit the Full-State Example?

It replaces the entire item with the projection snapshot at the new revision. If an event lacks a required field, it must not be applied in this mode. Event schemas and transformations must be validated beforehand.

### 18.2. What Does `ConditionalCheckFailedException` Mean?

The condition was not satisfied **at write time**; it does not automatically mean this exact event was already applied. Inspect `projectionRevision` and the payload fingerprint to classify it.

### 18.3. Reading After a Failed Condition

Use a strongly consistent read on the base table when verifying the current state via a supported API. Never rely on eventually consistent GSI reads to verify the latest written revision.

### 18.4. GSIs Are Not a Strong Read Path

DynamoDB GSIs typically support only eventual consistency. The projector may have completed `PutItem` before a GSI query reflects it; track **applied watermark** and **visible watermark** separately.

---

## 19. Deletes Must Carry a Versioned Tombstone

A booking delete event:

```json
{
  "eventId": "evt-delete-13",
  "schemaVersion": 1,
  "tenantId": "rental-a",
  "bookingId": "booking-1001",
  "aggregateRevision": 13,
  "deleted": true,
  "after": null
}
```

If the consumer physically deletes the item and rev11 is redelivered afterward:

```text
rev13 DELETE -> item removed
rev11 UPSERT -> item does not exist -> inserted again
```

The record is **resurrected**.

### 19.1. Keep a Tombstone in the Base Table

```json
{
  "pk": "TENANT#rental-a#BOOKING#booking-1001",
  "projectionRevision": 13,
  "deleted": true
}
```

Omit live-booking `gsi1pk/gsi1sk` attributes from the tombstone; customer GSI queries will not return deleted bookings under those keys, while the base item preserves the revision to block old replays.

### 19.2. Tombstone TTL Must Be Justified

Delete a tombstone only when you can prove **no old events, backfill snapshots, or replay paths** remain capable of recreating the record. In many systems, keeping markers longer or using a separate deletion ledger is safer.

### 19.3. Privacy Deletion

Tombstones should retain only **minimal metadata** such as ID/revision/epoch, without unnecessary PII. Backup and retention policies must also account for deleted sensitive data.

---

## 20. Event ID Deduplication and Revision Guards Solve Different Layers

An **inbox** can record processed event IDs:

```text
INBOX#{consumerName}#{eventId}
```

However:

- A plain inbox only stops the same event ID from repeating side effects.
- A revision guard stops **state regression** when events arrive out of order.
- Operations spanning **multiple items** may require a transaction or atomic inbox + side-effect write.
- Inbox retention must exceed the committed replay/delivery horizon if no other guard exists.

### 20.1. When Do You Need an Inbox?

- The consumer triggers side effects that are not pure state replacement.
- The projection spans multiple records without a single-key atomic write.
- An event must atomically record "processed" alongside its mutation.
- Events carry deltas rather than full snapshots and must be applied sequentially.
- The downstream API lacks suitable revision-based CAS.

### 20.2. Never Mark Inbox `PROCESSED` Before Updating the Destination

If the consumer crashes in between, redelivery sees `PROCESSED` and skips the update even though the destination was never written. The inbox record and the mutation must share the same transactional scope when exactly-once effect is required.

---

## 21. Duplicate Events vs. Out-of-Order Events

**Duplicate:**

```text
rev10, rev10, rev10
```

**Out of order:**

```text
rev10, rev12, rev11
```

**Missing history:**

```text
rev10, rev12 (rev11 never arrives)
```

For a **full-state projection**, rev12 suffices to materialize the final state at rev12 even if rev11 has not arrived. For a delta counter:

```text
rev10: +1
rev11: +1
rev12: +1
```

skipping rev11 leaves the total short by one.

### 21.1. Rules by Consumer Type

| Consumer | Can skip older revisions? | Must track gaps? |
| --- | --- | --- |
| Full-state booking view | Yes, under stated conditions | For monitoring/reconciliation |
| Incremental counter | Not by default | Yes |
| Payment side effect | Not by default | Yes, with idempotency |
| Immutable audit ledger | No | Yes |
| Search document snapshot | Possibly, with version guard | Needs catch-up/freshness |
| Inventory reservation | Do not use eventual projection to decide | Use authority/transaction |

---

## 22. How to Classify Every Processing Outcome

A projector should classify each outcome:

```text
APPLIED
DUPLICATE_NOOP
STALE_NOOP
REVISION_CONFLICT
RETRYABLE_ERROR
POISON_EVENT
INCONCLUSIVE
```

### 22.1. `DUPLICATE_NOOP`

Same revision and same canonical payload/fingerprint; the projection already holds the expected state.

### 22.2. `STALE_NOOP`

The projection holds a higher revision than the event. For a full-state projection without transition side effects, the event can be safely ignored per protocol.

### 22.3. `REVISION_CONFLICT`

Same revision but different payload; raise an alert and investigate source/version authority.

### 22.4. `RETRYABLE_ERROR`

Throttling, network timeouts, or transient DB failures. Do not ACK until the outcome is verified.

### 22.5. `POISON_EVENT`

Unparseable payload, missing required fields, tenant/security contract violation, or unsupported schema version. Park/DLQ with an alert and fix the data/consumer—never ignore silently.

---

## 23. Do Not Turn a Read Model Into an Authoritative Command Source

If the DynamoDB view shows `CONFIRMED` at rev11 while canonical MongoDB is already `CANCELLED` at rev12, sensitive actions such as "release vehicle key" or "issue refund" must read from the authoritative source or execute via a validated command protocol.

### 23.1. Query UX and Command Semantics

- A "Booking list" page can tolerate a few seconds of staleness.
- A "Confirm vehicle handover" button must verify authoritative state rather than trusting the read model.
- APIs can return `sourceRevision`/`projectionRevision` to inform clients of freshness when appropriate.
- Specific reads can be routed to the canonical store when read-your-writes is required.

### 23.2. Data Ownership

All booking edits must flow through the command service/source; never let a read-model consumer write backward directly into the canonical store unless as part of an explicitly designed workflow.

---

## 24. Workshop Success Criteria

This practice is considered complete when:

1. Source mutations emit outbox events **in the same atomic transaction**.
2. The consumer never regresses projection state within the same epoch.
3. Duplicate deliveries never create duplicate projection items or side effects.
4. Newer events arriving before older ones still yield the accurate final state under full-state semantics.
5. Higher-revision deletes are never resurrected by older upserts.
6. Retries after a sink ACK timeout do not corrupt state.
7. Same-revision events with differing payloads are detected.
8. Backfill + live events leave no unrecoverable gaps.
9. Source-to-destination reconciliation checks keys, tenants, and revisions.
10. Alerts fire when lag, DLQ, mismatches, or retention approach limits.

**The following sections build the Java 17 simulator, show how it maps to real DynamoDB/MongoDB APIs, and walk through fault-injection drills against these criteria.**
# Part IV — Java 17 Lab: Projector Tolerating Duplicates and Reordering

## 25. Scenario to Execute

We simulate a booking emitting **full-state** events whose revision increments at the source:

```text
rev1 CREATED
rev2 CONFIRMED
rev3 CANCELLED
rev4 DELETED
```

The broker/relay may deliver them as:

```text
rev1, rev2, rev2, rev1, rev4, rev3, rev4
```

This sequence intentionally includes:

- A duplicate rev2.
- A stale rev1 reappearing late.
- A rev4 delete arriving before rev3.
- A duplicate rev4 delete.

The final result must be **tombstone revision 4**, not a `CANCELLED` or `CONFIRMED` record.

### 25.1. Expected Projector Outcomes

| Received event | Prior target revision | Outcome | Revision after |
| --- | ---: | --- | ---: |
| rev1 CREATED | None | `APPLIED` | 1 |
| rev2 CONFIRMED | 1 | `APPLIED` | 2 |
| rev2 CONFIRMED duplicate | 2 | `DUPLICATE_NOOP` | 2 |
| rev1 CREATED stale | 2 | `STALE_NOOP` | 2 |
| rev4 DELETED | 2 | `APPLIED` | 4 |
| rev3 CANCELLED late | 4 | `STALE_NOOP` | 4 |
| rev4 DELETED duplicate | 4 | `DUPLICATE_NOOP` | 4 |
| rev4 CONFIRMED differing payload | 4 | `REVISION_CONFLICT` | 4 |

### 25.2. Prerequisites

- Install **JDK 17 or newer**.
- Use a lab directory with no production data.
- No real MongoDB, DynamoDB, or broker is needed for this simulation.
- This test verifies only **update logic inside a single JVM**, not distributed durability.

---

## 26. `DerivedViewLab.java` — Standalone Program

Put the entire listing below into **one file** named `DerivedViewLab.java`.

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;

public final class DerivedViewLab {

    enum ApplyResult {
        APPLIED,
        DUPLICATE_NOOP,
        STALE_NOOP,
        REVISION_CONFLICT
    }

    record Key(String tenantId, String bookingId) {
        Key {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(bookingId);

            if (tenantId.isBlank() || bookingId.isBlank()) {
                throw new IllegalArgumentException("Blank key");
            }
        }
    }

    record Body(
        boolean deleted,
        String customerId,
        String status,
        long totalMinorUnits,
        String currency
    ) {
        Body {
            if (!deleted &&
                (customerId == null || status == null ||
                 currency == null)) {
                throw new IllegalArgumentException(
                    "Live event must contain full projection state"
                );
            }
        }
    }

    record Event(
        String eventId,
        Key key,
        long revision,
        Body body
    ) {
        Event {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(key);
            Objects.requireNonNull(body);

            if (eventId.isBlank() || revision < 1) {
                throw new IllegalArgumentException(
                    "Invalid event ID or revision"
                );
            }
        }
    }

    record Row(long revision, Body body) {}

    static final class Projector {
        private final ConcurrentHashMap<Key, Row> rows =
            new ConcurrentHashMap<>();

        ApplyResult apply(Event incoming) {
            AtomicReference<ApplyResult> outcome =
                new AtomicReference<>();

            // Atomic per key in this ONE JVM only.
            rows.compute(incoming.key(), (key, existing) -> {

                if (existing == null ||
                    incoming.revision() > existing.revision()) {

                    outcome.set(ApplyResult.APPLIED);
                    return new Row(
                        incoming.revision(),
                        incoming.body()
                    );
                }

                if (incoming.revision() <
                    existing.revision()) {

                    outcome.set(ApplyResult.STALE_NOOP);
                    return existing;
                }

                if (existing.body().equals(incoming.body())) {
                    outcome.set(ApplyResult.DUPLICATE_NOOP);
                    return existing;
                }

                outcome.set(ApplyResult.REVISION_CONFLICT);
                return existing;
            });

            return outcome.get();
        }

        Optional<Row> find(Key key) {
            return Optional.ofNullable(rows.get(key));
        }

        long countVisibleForCustomer(
                String tenantId, String customerId) {

            return rows.entrySet().stream()
                .filter(entry ->
                    entry.getKey().tenantId().equals(tenantId))
                .map(entry -> entry.getValue().body())
                .filter(body -> !body.deleted())
                .filter(body ->
                    body.customerId().equals(customerId))
                .count();
        }
    }

    private static Event event(
            String id, Key key, long revision,
            boolean deleted, String status) {

        Body body = deleted
            ? new Body(true, null, null, 0L, null)
            : new Body(
                false, "customer-42", status,
                790000L, "VND"
              );

        return new Event(id, key, revision, body);
    }

    private static void expect(
            ApplyResult actual, ApplyResult expected) {

        if (actual != expected) {
            throw new AssertionError(
                "Expected " + expected + ", got " + actual
            );
        }

        System.out.println(actual);
    }

    public static void main(String[] args) {
        Key key = new Key("rental-a", "booking-1001");
        Projector projector = new Projector();

        Event v1 = event("evt-1", key, 1, false, "CREATED");
        Event v2 = event("evt-2", key, 2, false, "CONFIRMED");
        Event v3 = event("evt-3", key, 3, false, "CANCELLED");
        Event v4 = event("evt-4", key, 4, true, null);

        expect(projector.apply(v1), ApplyResult.APPLIED);
        expect(projector.apply(v2), ApplyResult.APPLIED);

        // Same event delivered again:
        expect(
            projector.apply(v2),
            ApplyResult.DUPLICATE_NOOP
        );

        // Old event arrives after a newer event:
        expect(
            projector.apply(v1),
            ApplyResult.STALE_NOOP
        );

        // Tombstone wins even when rev3 has not arrived:
        expect(projector.apply(v4), ApplyResult.APPLIED);

        expect(
            projector.apply(v3),
            ApplyResult.STALE_NOOP
        );

        expect(
            projector.apply(v4),
            ApplyResult.DUPLICATE_NOOP
        );

        // The same revision with a DIFFERENT payload
        // indicates a source/event contract conflict.
        Event conflict = event(
            "evt-4-conflict", key, 4, false, "CONFIRMED"
        );

        expect(
            projector.apply(conflict),
            ApplyResult.REVISION_CONFLICT
        );

        Row finalRow = projector.find(key).orElseThrow();

        if (finalRow.revision() != 4 ||
            !finalRow.body().deleted()) {
            throw new AssertionError("Tombstone was lost");
        }

        long visible = projector.countVisibleForCustomer(
            "rental-a", "customer-42"
        );

        if (visible != 0) {
            throw new AssertionError(
                "Deleted booking was resurrected"
            );
        }

        System.out.println(
            "FINAL revision=4 deleted=true visible=0"
        );
    }
}
```

### 26.1. Run Commands

```bash
javac DerivedViewLab.java
java DerivedViewLab
```

### 26.2. Expected Output

```text
APPLIED
APPLIED
DUPLICATE_NOOP
STALE_NOOP
APPLIED
STALE_NOOP
DUPLICATE_NOOP
REVISION_CONFLICT
FINAL revision=4 deleted=true visible=0
```

This is the **expected result from logic**, not a claim that compilation was run in STEP 4.

### 26.3. What the Simulation Proves

`ConcurrentHashMap.compute()` gives us an atomic read-modify-write **inside this single JVM** per key. Within one process, out-of-order or duplicate events cannot decrease `revision`.

### 26.4. What the Simulation Does Not Prove

- Not durable across JVM restarts.
- No network or broker involved.
- No distributed CAS across multiple projector instances.
- No DynamoDB GSI/eventual read lag.
- No protection if the source issues duplicate or non-monotonic revisions.
- Does not protect multi-item projections or payment side effects.
- Does not prove initial snapshot and CDC stream are gapless.
- Does not handle schema migrations or restore epochs.

In production, replace `ConcurrentHashMap.compute()` with **atomic conditional writes on the target NoSQL store**, alongside proper consumer ACK/retry/reconciliation.

---

## 27. Why Is `Body.equals()` Useful?

In Java, `Body` is a `record`, so it provides value-based `equals()` across its fields. If two events have the same revision and the same projection state, they are treated as semantic duplicates.

### 27.1. Different Event ID, Identical State

Two different event IDs can represent the same snapshot state due to a source retry or pipeline change. For a **state-only projection**, applying the second one requires no effect.

### 27.2. Same Event ID, Different State

This is a stronger indicator of a producer, broker, or serialization bug. Production systems should verify event identity/integrity, not merely state equality.

### 27.3. Fingerprints in Real Data

If you do not want to read back an entire item to compare payloads, store a fingerprint computed over a canonical serialization of **meaningful projection fields**. Never hash raw JSON with arbitrary key order; canonicalize schema, nulls, types, and normalization first.

---

## 28. Ordering Test: rev3 Arrives Before rev2

Replace the beginning of the stream in `main` with:

```java
expect(projector.apply(v1), ApplyResult.APPLIED);
expect(projector.apply(v3), ApplyResult.APPLIED);
expect(projector.apply(v2), ApplyResult.STALE_NOOP);
```

Final state is rev3 `CANCELLED`.

### 28.1. Why Is That Valid Here?

`v3` contains the booking's **full state**; it does not need `v2` to know the status or related fields.

### 28.2. What If rev2 Contained a Charge Event?

You cannot discard rev2 if the consumer is responsible for charging, refunding, or appending to an immutable ledger. When side effects exist, ordered handling and inbox/outbox transactions are additional requirements.

---

## 29. Concurrency Test on the Same Key

Spawn multiple threads calling `projector.apply()` with events in randomized order. With `ConcurrentHashMap.compute()`, updates to the same key are resolved atomically inside the JVM.

### 29.1. But Production Runs Multiple Replicas

Two projector pods may process the same booking concurrently from different partitions or redeliveries. **Java `synchronized` or `ConcurrentHashMap` inside each pod does not coordinate across pods.**

### 29.2. The Right Place to Enforce the Invariant

- DynamoDB `ConditionExpression`.
- MongoDB atomic update/compare-and-set on the same document.
- Appropriate Redis Lua script/CAS.
- Cassandra LWT within its scope and cost trade-offs.
- Transactional inbox + mutation when multiple rows are involved.

### 29.3. Per-Key Message Ordering Reduces Retries, Never Replaces CAS

You can partition the broker by `(tenantId, bookingId)` to keep stream order, but redeliveries, rebalances, replays, and snapshot backfills can still reorder deliveries. The sink must still protect itself.

---

# Part V — Mapping the Projector to Real NoSQL Stores

## 30. DynamoDB: Storing Projections Under a Stable Key

Design one table:

```text
Table: BookingCustomerView

Primary key:
  pk (String)

Optional GSI:
  gsi1pk (String)
  gsi1sk (String)
```

Live item:

```json
{
  "pk": "TENANT#rental-a#BOOKING#booking-1001",
  "gsi1pk": "TENANT#rental-a#CUSTOMER#customer-42",
  "gsi1sk": "2026-11-14T08:00:00Z#booking-1001",
  "projectionRevision": 12,
  "deleted": false,
  "status": "CONFIRMED",
  "payloadFingerprint": "versioned-canonical-hash"
}
```

Tombstone item:

```json
{
  "pk": "TENANT#rental-a#BOOKING#booking-1001",
  "projectionRevision": 13,
  "deleted": true,
  "payloadFingerprint": "hash-for-delete-state"
}
```

### 30.1. Why Do Tombstones Omit GSI Keys?

DynamoDB GSIs only include items containing the required index key attributes. Keeping the tombstone in the base table while omitting GSI keys hides deleted bookings from customer list queries, while keeping eventual index freshness in mind.

### 30.2. PK and Tenant Isolation

Do not use bare `bookingId` as the key if IDs are only unique per tenant. Combine an unambiguous encoding and enforce authorization in the API; the naming pattern above is an example only.

### 30.3. DynamoDB Item Limits and Hot Partitions

A single item must not accumulate the entire booking history; retain only the latest projection. Partition key distribution, GSI throughput, and hot-tenant behavior must be measured under load.

---

## 31. Java AWS SDK v2: Conditional Write Skeleton

The snippet below **does not run standalone**: it requires the AWS SDK v2 dependency and a configured `DynamoDbClient` with region, credentials, and table. It illustrates the atomic condition **on the DynamoDB side**.

```java
import java.util.Map;

import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;

public final class DynamoProjectionWriter {

    private final DynamoDbClient dynamo;
    private final String tableName;

    public DynamoProjectionWriter(
            DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    private static AttributeValue str(String value) {
        return AttributeValue.builder().s(value).build();
    }

    private static AttributeValue num(long value) {
        return AttributeValue.builder()
            .n(Long.toString(value)).build();
    }

    public void write(
            String pk,
            long revision,
            String fingerprint,
            boolean deleted,
            String customerIndexKey,
            String customerIndexSort,
            String status) {

        Map<String, AttributeValue> item =
            new java.util.HashMap<>();

        item.put("pk", str(pk));
        item.put("projectionRevision", num(revision));
        item.put(
            "deleted",
            AttributeValue.builder().bool(deleted).build()
        );
        item.put("payloadFingerprint", str(fingerprint));

        if (!deleted) {
            item.put("gsi1pk", str(customerIndexKey));
            item.put("gsi1sk", str(customerIndexSort));
            item.put("status", str(status));
        }

        PutItemRequest request = PutItemRequest.builder()
            .tableName(tableName)
            .item(item)
            .conditionExpression(
                "attribute_not_exists(#r) OR #r < :incoming"
            )
            .expressionAttributeNames(
                Map.of("#r", "projectionRevision")
            )
            .expressionAttributeValues(
                Map.of(":incoming", num(revision))
            )
            .build();

        try {
            dynamo.putItem(request);
        } catch (ConditionalCheckFailedException conflict) {
            // DO NOT automatically treat this as "duplicate".
            // Read the base item consistently and compare
            // revision + fingerprint to classify stale/duplicate
            // versus same-revision payload conflict.
            throw conflict;
        }
    }
}
```

### 31.1. Remaining Parts to Complete

- Decode and validate event schemas.
- Canonical payload fingerprinting.
- Retry policy for network timeouts.
- Strongly consistent base-table reads after conditional check failures.
- Checking `currentRevision > incoming` vs. `== incoming`.
- Storing `eventId`/trace metadata if needed.
- Handling KMS/IAM/metrics and SDK rate limits.
- Keeping PII out of logs and DLQs.
- State transitions for `RETRYABLE_ERROR` and `REVISION_CONFLICT`.

### 31.2. Why Use an Atomic Condition?

If two consumer instances handle rev11 and rev12 simultaneously, only one wins first depending on timing, and the older revision **can never regress** state that already moved to a newer revision.

### 31.3. `PutItem` Caveat

`PutItem` replaces the entire item; the event must be transformed into the **full projection state**. If an event only carries `status` while the table holds other required fields, `PutItem` will wipe those fields out.

---

## 32. How to Classify After a Conditional Failure

Suppose the incoming event is revision 12 and DynamoDB throws `ConditionalCheckFailedException`.

Read the base item (with the appropriate consistency mode), then:

```text
current revision = 13:
  STALE_NOOP (if this is a full-state projection)

current revision = 12:
  compare fingerprint
    equal    -> DUPLICATE_NOOP
    unequal  -> REVISION_CONFLICT

current revision = 11:
  unexpected state/race/other condition
  retry with bounded backoff and diagnostics
```

### 32.1. Never Use GSI Results as State Authority

GSI reads are eventually consistent. After a conditional failure, a `GetItem` on the base table using the strongly consistent option where supported is the proper way to inspect the latest revision.

### 32.2. Unknown Write Outcomes

If `PutItem` times out, you do not know whether the request committed. Retrying the **same full-state event and revision** is state-safe under the conditional guard; if the retry reports a condition conflict, the first attempt may have committed. Then classify using revision and fingerprint.

### 32.3. Multi-Region / Different Replication Modes

If a table uses multi-writer global replication whose conflict resolution can cause version regressions or overwrites at the replication layer, a single-region item condition is not enough to prove a global invariant. Define authority, version semantics, and regional write policies explicitly.

---

## 33. MongoDB as a Derived Store: Revision Comparison

If the derived store is also MongoDB, a clean approach uses an aggregation-pipeline update to **atomically compare the revision and write the state** on the same document. Illustrative `mongosh` example:

```javascript
const incoming = {
  _id: "rental-a#booking-1001",
  revision: 12,
  deleted: false,
  customerId: "customer-42",
  status: "CONFIRMED"
};

db.booking_views.updateOne(
  { _id: incoming._id },
  [
    {
      $replaceWith: {
        $cond: [
          {
            $lt: [
              { $ifNull: ["$projectionRevision", -1] },
              incoming.revision
            ]
          },
          {
            _id: incoming._id,
            projectionRevision: incoming.revision,
            deleted: incoming.deleted,
            customerId: incoming.customerId,
            status: incoming.status
          },
          "$$ROOT"
        ]
      }
    }
  ],
  { upsert: true }
);
```

### 33.1. Things to Verify

- Aggregation pipeline updates and operators are supported on your MongoDB version.
- Atomicity applies within a single document.
- `upsert`/pipeline behavior and `_id` uniqueness.
- Same-revision payload conflicts require an extra read/fingerprint check to detect.
- `modifiedCount=0` does not distinguish duplicate, stale, or semantic conflict.
- Ensure desired fields are preserved/replaced accurately.
- On delete, store a tombstone rather than removing the document.

### 33.2. Never Do Blind `find()` Followed by `updateOne({_id})`

Concurrent consumers can read the same old revision and overwrite newer state. The decision must occur inside an atomic DB mutation or an appropriate transactional protocol.

---

## 34. Redis as a Derived Cache: Using a Version Guard

Redis can store a Hash:

```text
booking:rental-a:booking-1001
  revision=12
  status=CONFIRMED
  deleted=false
```

A broken client-side sequence:

```text
HGET revision -> 10
other worker HSET revision=12
HSET revision=11
```

### 34.1. Compare-and-Update Atomically

Use a Redis Lua script or `WATCH`/`MULTI`/`EXEC` with appropriate retries to verify `incomingRevision > storedRevision` inside one atomic procedure.

### 34.2. TTL and Eviction Traps

When a cache key is evicted, an old historical event rev9 could arrive and recreate the cache entry with stale state. If the cache is strictly ephemeral and cache misses always fall back to the canonical source, that may be acceptable per contract; if the cache acts as an authoritative projection, you need a persisted high-watermark/tombstone or a different strategy.

### 34.3. Keep the Cache Easy to Rebuild

A derived Redis cache can namespace keys by version and be rewarmed from the canonical source. Never use a cache to enforce booking uniqueness.

---

## 35. OpenSearch: Full-State Reindexing and External Versioning

An OpenSearch/Elasticsearch index can hold one document/search projection per booking tagged with the source revision.

### 35.1. External Versioning Can Help

Some product versions and APIs support externally managed versions, but exact semantics for `index`, `update`, `delete`, replays, and delete tombstone retention must be verified in the docs. Do not assume all versioning modes (`external`, `external_gte`, `seq_no`/`primary_term`) behave identically.

### 35.2. Versioned Tombstones Beat Blind Deletes on Deep Replays

If an indexed document is physically removed and an old event returns later, an old upsert can recreate the document. You need:

- An external tombstone/high-watermark store outside the index, or
- A versioned soft-delete document filtered out of search queries, or
- A proven finite replay/retention horizon.

### 35.3. Alias Cutover

When reindexing into `bookings-v2`, apply snapshot + CDC into v2, wait until the target is **searchable** at the expected watermark, and then switch the alias cleanly. An OpenSearch write ACK does not guarantee search queries immediately see the document.

---

## 36. Cassandra or Wide-Column Projections

A Cassandra read table can use a primary key tailored to the query pattern:

```sql
CREATE TABLE rental.bookings_by_customer (
  tenant_id text,
  customer_id text,
  created_at timestamp,
  booking_id text,
  status text,
  source_revision bigint,
  deleted boolean,
  PRIMARY KEY (
    (tenant_id, customer_id),
    created_at, booking_id
  )
);
```

This is a query-driven schema example; **changing `customer_id`** creates the challenge of cleaning up the row in the old partition. Do not assume a single atomic mutation protects all affected rows.

### 36.1. When Per-Row Conditions Are Needed

Cassandra LWT/CAS may be an option with its own latency and consistency costs. Ordinary timestamp-based last-write-wins writes do not substitute for atomic revision checks.

### 36.2. When an Event Changes the Partition Key

An event may need to delete the old row and insert the new row. Two separate operations can partially fail; you need the old key from the event/source or an authoritative pointer/transactional reconciliation strategy.

### 36.3. Per-Event Immutable Read Tables

An alternative design appends event rows keyed by `(aggregateId, revision)` so duplicates collide harmlessly on the unique key, though querying the latest state, tombstones, compaction, and retention bring trade-offs. Choose by access pattern rather than forcing one model everywhere.

---

# Part VI — Bootstrapping Existing Data and Catching Up on Changes

## 37. Why Can't You Just Turn On CDC and Start?

If the source already holds 10 million bookings before the projector launches, CDC usually retains mutations only within a retention window. Turning on a consumer today will not deliver the state of those 10 million untouched bookings.

### 37.1. Initial Snapshot / Backfill Is Required

A complete migration must:

1. Capture a baseline of existing records.
2. Capture concurrent writes occurring during the scan.
3. Apply snapshots and subsequent events safely even out of order.
4. Prove no gap exceeds CDC retention.
5. Verify coverage and source–target equivalence.

---

## 38. Snapshot + CDC: Minimum Safe Sequence

General design:

```mermaid
sequenceDiagram
    participant Source
    participant Log as Durable change log
    participant Scan as Snapshot scanner
    participant Sink as Projection
    Source->>Log: Establish capture fence/position
    Source->>Scan: Start consistent snapshot or supported scan
    Scan->>Sink: Upsert full-state versions
    Source->>Log: Concurrent commits continue
    Log->>Sink: Replay captured changes
    Sink->>Sink: CAS by per-booking revision
    Sink-->>Scan: Applied and verified watermark
    Scan->>Scan: Gate cutover after reconciliation
```

### 38.1. Never Simply "Finish Scanning Then Subscribe"

A booking updated during the scan can be missed if CDC subscription starts only after the scan finishes.

### 38.2. Capture Must Maintain Continuity From the Fence

Use an engine-provided snapshot/change-stream handoff or a careful protocol anchored on a log position/resume token. **Log continuity must be proven**; an application timestamp `T0` is not automatically a global consistent cut.

### 38.3. Backfill and CDC Writing Simultaneously to the Sink

If snapshot rev7 arrives after CDC rev9, the revision guard turns rev7 into `STALE_NOOP` instead of regressing state.

### 38.4. Sharded Sources

A sharded MongoDB cluster has per-shard metadata and positions; consistent snapshot/stream handoff requires a supported cluster mechanism. Never treat one shard's `last timestamp` as a global fence across all shards.

---

## 39. Backfill Worker Model

A page/range-based worker:

```text
Get stable range/page from canonical source
  |
  v
Transform document to full-state event
  |
  v
Conditional apply by source revision
  |
  v
Persist batch progress after durable apply
  |
  v
Continue / retry with checkpoint
```

### 39.1. Avoid Deep Offset Pagination on Mutable Data Without Snapshot Semantics

`skip(1_000_000)` / deep offsets waste I/O and skip or duplicate rows as records are inserted or deleted during the scan. Use keyset/range scans or an appropriate engine snapshot mechanism.

### 39.2. Checkpoint Only After Durable Apply

If you checkpoint before writing to the destination, a crash can skip a page permanently. If you checkpoint after writing, a crash may replay a page, which an idempotent projector handles safely.

### 39.3. Throttle and Partition Load

Shard by shard/tenant/time buckets with bounded concurrency, bytes/s, and per-shard headroom. An aggressive backfill job can spike foreground booking API p99 latency.

---

## 40. `createdAt` Is Not Source Ordering

A booking can be updated multiple times within seconds, and client clocks can skew. Therefore:

- `createdAt` is for GSI sorting by booking creation date.
- `updatedAt` is for audit/freshness when its semantics are well defined.
- `aggregateRevision` or log position defines **change order**.
- Source commit/watermark tracks **catch-up**.
- `eventId` is for **tracing/dedupe**.

Never overload one field for all roles.

---

## 41. Measuring Lag Properly

Milestones:

```text
T0: source commit
T1: event captured by outbox/CDC
T2: broker received
T3: consumer delivered
T4: destination applied
T5: destination visible to query
```

Definitions:

\[
L_{\mathrm{capture}}=T_1-T_0,\qquad
L_{\mathrm{broker}}=T_2-T_1,
\]

\[
L_{\mathrm{apply}}=T_4-T_0,\qquad
L_{\mathrm{visible}}=T_5-T_0.
\]

### 41.1. Distinguish Applied From Visible

For DynamoDB GSIs or OpenSearch search, an item/index write can be applied before the query path sees it. Never report "lag=0" just because the consumer ACKed.

### 41.2. Cross-Machine Clocks

Do not blindly subtract timestamps across hosts with unbounded clock skew. Use server commit/monotonic measurements, propagated tracing context, and documented clock uncertainty to report accurate estimates.

### 41.3. Lag Under Load

Monitor p50/p95/p99, maximum backlog age, and per-tenant/shard hot spots. A low average lag can hide one tenant lagging by hours.

---

## 42. When Can Reads Cut Over to the Projection?

A cutover gate requires:

- Initial scan coverage is proven.
- CDC subscription has no gaps or expired cursors.
- Apply watermark meets the SLO relative to source.
- Visible watermark meets the SLO for the query path.
- Invariants and row hashes reconcile.
- Tombstones and deletes are accurate.
- No unresolved poison events affect critical data.
- IAM/tenant ACLs are verified.
- Canary/shadow queries pass correctness and p99 checks.
- Rollback/forward fix is ready and the canonical store can still serve reads.

### 42.1. An Empty Queue Is Not Enough

Broker lag can be zero while an index has not refreshed, an event is in flight, or the scanner missed unchanged rows. Combine **watermark + reconciliation + freshness**.

### 42.2. Shadow Reads

For a bounded sample, query both the source and projection and compare IDs, statuses, and revisions (with zero side effects). Account for read-time differences and concurrent writes before flagging a mismatch.

---

## 43. Source–Destination Reconciliation

This is the safety net when a missed CDC event or bug causes drift.

### 43.1. Per-Booking Reconciliation Example

```text
Source booking-1001:
  rev13, deleted=true

Projection booking-1001:
  rev11, deleted=false

Decision:
  Projection behind.
  Fetch source authoritative state.
  Reapply full-state rev13 via CAS.
```

### 43.2. What Should Be Reconciled?

- Record counts per tenant/partition, not only global totals.
- Missing keys and extra keys.
- Revision distribution.
- Equality of status, amount, and `customerIndexKey`.
- Delete/tombstone accuracy.
- Index query coverage.
- Privacy/ACL differences.
- Source commit vs. applied/visible watermarks.

### 43.3. Equal Row Counts Do Not Prove Equivalence

Having 10,000 records in both stores with 200 differing IDs still yields equal counts. Hash or canonically compare ranges and perform controlled sampling.

### 43.4. Reconciliation Must Use Appropriate Read Authority

Do not use a stale eventually consistent replica as source truth for critical decisions. Choose a read policy aligned with the source contract.

---

## 44. Backfill / Reconciliation Idempotency

A source snapshot may read a booking at rev20 while CDC has already applied rev21. The worker emits rev20:

```text
Projection current rev21
Backfill event rev20
Result STALE_NOOP
```

Monotonicity lets you **rerun backfill without overwriting newer data**.

### 44.1. `STALE_NOOP` Does Not Guarantee Business Correctness

If rev21 itself held a corrupted snapshot, the revision guard prevents regression but cannot catch a semantically wrong state. Reconciliation must still compare against the canonical source and invariants.

### 44.2. Never Repair Using Stale Reads

If a source replica returns rev18 while the leader is at rev21, a naive "repair job" might attempt to push rev18. Enforce proper source read modes and CAS.

---

## 45. When the Source Is Restored to an Earlier Point

A hard failure scenario:

```text
Before disaster:
  source rev100
  projection rev100

Source restored from backup:
  source rev90
  projection still rev100
```

All new events `rev91`, `rev92` would be rejected by the projection guard because `<100`.

### 45.1. How to Resolve

Introduce a new **source epoch** or projection generation—such as `epoch=2026-recovery-02`—rebuild the projection from the recovered source, and switch alias/table routing.

### 45.2. Never Blindly Disable the Version Guard

Simply deleting the revision condition to "let data flow again" allows stale messages still sitting in queues to overwrite newer state. Fence old consumers and isolate old vs. new timelines.

### 45.3. External Systems

If a payment provider still holds transactions committed after the restore point, business reconciliation is required. Rebuilding a projection cannot fix external payment ledgers.

---

# Part VII — Consumer Operations and Error Handling

## 46. Processing Loop and ACK Flow

A standard handler for full-state events:

```text
onDelivery(event):
  1. Validate envelope/schema/tenant/revision.
  2. Compute canonical projection state.
  3. Conditionally apply event at destination.
  4. If APPLIED -> ACK.
  5. If DUPLICATE_NOOP verified -> ACK.
  6. If STALE_NOOP, allowed by snapshot contract -> ACK.
  7. If REVISION_CONFLICT -> park + alert, do not treat as success.
  8. If transient/unknown -> retry or verify destination, no early ACK.
  9. If poison schema -> DLQ/park + alert, preserve evidence.
```

### 46.1. ACK Can Fail After Apply

The consumer restarts and receives the event again; `projectionRevision` turns the second delivery into a no-op. This scenario should be demonstrated in testing, not dismissed as an unlikely edge case.

### 46.2. Conditional ACK on Stale Events

For a full-state projection, older events carry no transition-specific side effects, so they can be ACKed once the destination is verified to hold a higher revision. Do not apply that policy to ledger or delta consumers.

### 46.3. Never Silently ACK `REVISION_CONFLICT`

If the broker forces an ACK so the partition can advance, move the event to a **durable quarantine/DLQ** with auditing and a resolution SLA, and do not mark the projection healthy until investigated.

---

## 47. Retries and Backpressure

Common transient failures:

- Throttling.
- Network timeout / connection reset.
- Temporary IAM/token issue.
- Partition hot key.
- Service quota exhaustion.
- Index/target temporarily unavailable.
- Leader election / failover.

### 47.1. Backoff + Jitter

If 1,000 consumers retry in lockstep every 100 ms, a struggling target degrades further. Use exponential backoff with jitter, bounded max attempts/time, and per-key fairness.

### 47.2. Bound Concurrency

- Maximum inflight messages.
- Per-tenant concurrency.
- Per-partition ordering constraints.
- Destination writes/s.
- Available connection pools.
- Error budget / latency SLO.

### 47.3. Never Sleep Indefinitely Inside a Message Handler

Queues have varying visibility timeouts and leases. Retry logic must coordinate redelivery, lease extension, consumer heartbeats, and checkpoints; otherwise the same event will be handed to another worker while the first is still running.

---

## 48. A DLQ Is Not a Trash Can

A DLQ/parking lot record needs:

```text
run ID / consumer version
eventId, aggregateId, revision
classification and error code
original broker offset/token
payload fingerprint or redacted payload
first/last failure timestamps
retry count and next action
owner and escalation policy
```

### 48.1. Never Silently Drop Poison Events

A poison event can leave a booking projection un-updated, or a later higher-revision event might mask the missing intermediate audit/side effect. Explicitly document projection semantics and completeness requirements.

### 48.2. Replaying From the DLQ

Once code/schemas are fixed, replay the event with its **original identity and revision** through the idempotent sink. Never mint a fake higher revision just to force an old event to win when the source did not change.

### 48.3. DLQ Retention and Privacy

Events may contain PII. Apply encryption, access control, expiry, and deletion policies just like primary stores—never paste raw payloads into public tickets or chats.

---

# Part VIII — Observability for Lag, Correctness, and Reliability

## 49. Minimum Metric Set

You cannot declare a derived store healthy based solely on "messages consumed." A useful dashboard tracks:

| Metric | Operational meaning |
| --- | --- |
| `outbox_pending_count` | Unpublished source changes |
| `outbox_oldest_age_seconds` | Age of the oldest pending outbox record |
| `relay_publish_errors` | Failures publishing to the broker |
| `broker_delivery_attempts` | Total deliveries including redeliveries |
| `projector_applied_total` | Updates that changed destination state |
| `projector_duplicate_noop_total` | Duplicates with matching revision and content |
| `projector_stale_noop_total` | Late arrivals with older revision |
| `projector_revision_conflicts_total` | Same revision with mismatched payload |
| `projector_retryable_errors_total` | Transient errors or inconclusive outcomes |
| `projector_poison_total` | Invalid payload, schema, or authorization |
| `dlq_oldest_age_seconds` | Time events have waited in quarantine |
| `source_to_applied_lag_ms` | Delay from source commit to sink apply |
| `source_to_visible_lag_ms` | Delay until visible to read queries |
| `backfill_remaining_estimate` | Initial migration progress |
| `reconciliation_mismatch_count` | Verified source–destination differences |
| `last_rebuild_drill_success` | Status of rebuild-from-source drills |

### 49.1. Applied Differs From Visible

DynamoDB's base table can accept a write before a GSI query reflects it; OpenSearch requires a refresh before search sees it. `PutItem SUCCESS` does not prove the customer listing API returns the new data yet.

### 49.2. Scope-Aware Watermarks

Do not take `max(offset)` across multiple broker partitions and conclude everything has arrived. Track per-partition/shard applied positions and engine-supported checkpoints; Kafka offsets, MongoDB resume tokens, and DynamoDB Streams sequence numbers cannot be compared as a single flat number.

### 49.3. Metrics Must Never Leak PII

Never use customer emails, names, `eventId`, or `bookingId` as metric labels. Keep labels low-cardinality (service, consumer, region, tenant tier, error class) and use access-controlled logs/traces to investigate individual events.

---

## 50. Freshness SLO Statement

An illustrative internal SLO:

> 99% of booking updates must become visible in the customer listing API within 10 seconds after the source change commits, while operating within the stated operating envelope.

This is not a built-in guarantee of MongoDB or DynamoDB.

### 50.1. Measurement

\[
L_{\mathrm{visible}} =
t_{\mathrm{visible\ in\ customer\ API}} -
t_{\mathrm{source\ commit}}.
\]

Timestamps subtracted must have documented clock provenance and uncertainty bounds. A client-supplied `occurredAt` is not automatically a server commit timestamp.

### 50.2. A Freshness SLO Does Not Give Strong Consistency

APIs requiring immediate read-your-writes should wait until the source revision is applied/visible in the projection or fall back to an authoritative read path. Never use an eventual projection for exclusive booking decisions merely because average lag is low.

### 50.3. Track Distributions and Outliers

One tenant lagging by 30 minutes can be masked by a system-wide p50 of 100 ms. Monitor oldest event age, p99, hot partitions, and delete/security events.

---

## 51. Alerts and Triage Priorities

| Condition | Action |
| --- | --- |
| Revision conflicts > 0 | Correctness alert; inspect source authority |
| Duplicate spike alert | Inspect ACKs, retries, relay crashes; do not assume corruption automatically |
| Projection staleness beyond SLO | Inspect outbox, broker, consumer, sink, and index visibility |
| CDC retention nearing expiry before catch-up | Prioritize recovery or rebootstrap |
| Tombstones threatened by replay beyond retention | Halt cutover; inspect for resurrection |
| DLQ contains privacy-deletion events | Prioritize privacy compliance handling |
| Backfill impacting foreground API p99 | Throttle rate/concurrency while keeping checkpoints |
| Consumer apply lag = 0 while mismatch > 0 | Investigate dropped events, key mapping, or scan coverage |

Never use queue depth alone as a launch gate. An empty queue can coincide with dropped events or invisible index entries.

---

# Part IX — Deliberate Fault-Injection Drills

## 52. Fault Injection Matrix

| Lab fault | Expected outcome |
| --- | --- |
| Same `eventId` delivered twice | One apply, one duplicate-noop |
| Different `eventId`, same revision/payload | State applied once |
| Rev12 arrives before rev11 | Rev11 does not regress rev12 |
| DELETE rev13 followed by UPSERT rev12 | Tombstone rev13 preserved |
| Same revision, differing payload | Revision conflict recorded |
| Consumer crash before sink write | Message redelivered and applied |
| Consumer crash after sink write, before ACK | Redelivered, then no-op |
| Destination timeout even though committed | Retry verifies without multiplying effect |
| Temporary broker outage | Outbox retains events to publish |
| Malformed schema event | Park/DLQ with alert, never ACK as success |
| Expired CDC cursor | Do not skip gap; rebootstrap |
| Snapshot rev9 arrives after live rev11 | Snapshot returns stale-noop |
| Missing unchanged source row | Caught by reconciliation |
| GSI read lag | Applied and visible measured separately |
| Source restored from rev100 to rev90 | New epoch/rebuild, never disable guard |
| Two tenants share the same `bookingId` | Compound key prevents cross-tenant overwrite |

### 52.1. Three Testing Layers

- **Unit:** Java 17 projector and correctness of the apply function.
- **Integration:** broker ACKs, DynamoDB atomic conditions, source driver, timeouts/retries.
- **End-to-end:** MongoDB command commit → outbox → delivery → customer query; measure lag and reconcile.

Passing tests at one layer never substitutes for verification at the others.

---

## 53. Drill A — Sink Write Succeeds, ACK Fails

```text
T0 Broker delivers evt-12
T1 Projector PutItem with revision=12 succeeds
T2 Projector crashes before broker ACK
T3 Broker redelivers evt-12
T4 PutItem condition rejects equal revision
T5 Consistent base-table read sees rev12, same fingerprint
T6 DUPLICATE_NOOP; broker ACK
```

### 53.1. Evidence to Retain

`eventId`, `attemptId`, source revision, destination outcome/readback, ACK outcome, broker offset/receipt, and access-controlled error logs.

### 53.2. Avoid Infinite Retry Loops

A conditional rejection can be a legitimate duplicate. Classify it rather than treating every `ConditionalCheckFailedException` as a transient error requiring endless retries.

---

## 54. Drill B — Out-of-Order Delivery

```text
Source commits rev11 then rev12
Broker delivers rev12
Projection applies rev12
Broker delivers rev11
Projection returns STALE_NOOP
```

Valid for **full-state events** with no transition-dependent side effects. If rev11 carried a monetary increment while rev12 only changed status, dropping rev11 would corrupt state; that design requires ordered, gap-aware replay.

### 54.1. Lesson

**Delivery order is not version authority.** Choose semantics according to event/consumer type rather than relying on JVM message arrival order.

---

## 55. Drill C — Delete Then Resurrect

If rev13 physically removes the item at the sink, a late rev12 event recreates the item because `attribute_not_exists(revision)` evaluates to true.

### 55.1. Correct Sequence

```text
rev13 DELETE -> base item {revision:13, deleted:true}
                no customer GSI key attrs
rev12 UPSERT -> revision condition fails -> STALE_NOOP
```

### 55.2. How Long to Keep Tombstones

Keep tombstones long enough to cover the full source/history/backfill/replay horizon, or maintain a durable deletion ledger/high-watermark. Without a proven finite horizon, do not configure an arbitrary short TTL.

---

## 56. Drill D — Same Revision, Different Payload

```text
evt-a: booking-42 rev9 CONFIRMED
evt-b: booking-42 rev9 CANCELLED
```

If the source uses revisions to order state, this is a critical bug. Never use `occurredAt` to pick a winner.

### 56.1. Remediation

1. Quarantine the conflicting event.
2. Record related traces without leaking PII.
3. Read the authoritative record by ID/revision.
4. Inspect producer/command transactions and unique revision allocation.
5. Fix the protocol and rebuild affected keys.
6. Rerun scoped reconciliation.

---

## 57. Drill E — CDC Gap

A consumer is offline for four days while native CDC retains only two days.

### 57.1. Never Subscribe From "Latest" and Call It Done

Rows untouched after the gap will never self-heal; updates and deletes inside the gap may be permanently gone from the active stream.

### 57.2. Recovery

- Detect the gap / expired resume token.
- Close read cutover if the projection is no longer trustworthy.
- Establish a fresh consistent snapshot + durable change fence.
- Rebootstrap and replay changes per protocol.
- Reconcile key coverage, revisions, tombstones, and index visibility.
- Reopen full traffic only when all gates pass.

---

## 58. Drill F — Backfill Overlapping Live Events

The scanner reads a booking at rev30 while the source advances to rev31 and CDC applies rev31. When the scanner submits rev30, CAS returns `STALE_NOOP`.

### 58.1. Coverage Checks Are Still Required

The version guard prevents regressions on **records that arrive**, but it does not automatically insert an old unchanged record missed by the scanner with no new CDC mutations.

### 58.2. Choosing the Right Source Snapshot

A scan with stable ordering and a continuous capture fence depends on tooling, engine version, and source topology. Never treat a client clock timestamp as a global commit position.

---

## 59. Drill G — GSI Lagging Despite Successful PutItem

```text
T0 PutItem base item at rev20 succeeds
T1 Query GSI still returns rev19
T2 Query GSI sees rev20
```

### 59.1. Classification

This may be expected GSI replication/visibility lag under the index contract, not necessarily a lost write on the base table.

### 59.2. Mitigation

Measure visible lag at the user API, route/fall back appropriately when read-your-writes is required, and monitor p99 freshness. Do not infinitely retry rev20 writes trying to force immediate GSI sync.

---

# Part X — Rollout, Observability, and Incident Response

## 60. Rollout Sequence for a New Read Model

```text
DESIGN CONTRACT
    |
CREATE TARGET TABLE / INDEX
    |
ENABLE SOURCE OUTBOX
    |
DEPLOY PROJECTOR SHADOW MODE
    |
START CAPTURE FENCE + BACKFILL
    |
REPLAY CDC / CATCH-UP
    |
VERIFY COVERAGE AND CORRECTNESS
    |
CANARY CUSTOMER READ API
    |
FULL READ CUTOVER
    |
MONITOR AND RECONCILE
    |
CONTRACT OLD READ PATH
```

### 60.1. Shadow Reads

Run the read model without returning its results to users; compare keys and revisions against the canonical source under valid comparison windows. Shadow reads must have zero side effects and bounded load.

### 60.2. Canary

Shift traffic incrementally (e.g., 1%, 5%, 25%, 100%) and advance only while freshness, correctness, p99, authorization, and cost pass all gates.

### 60.3. Rollback

If the read model is wrong, route reads back to the canonical source or old model. **Never roll back the canonical booking database** merely to fix projection lag.

---

## 61. Incident: Source-to-Visible Lag Increasing

Investigation checklist:

1. Is the source committing outbox records properly?
2. Are outbox pending count and oldest age growing?
3. Are relay publish ACKs and leases functioning?
4. What is the broker backlog per partition?
5. Are consumers hitting retries, throttling, or poison events?
6. Are destination capacity and GSI read visibility healthy?
7. Is there a hot tenant or partition?
8. Does CDC still retain enough history to catch up?
9. Are index builds, rebalances, or compactions competing for resources?

Mitigation: throttle optional backfills, fix connectivity/quotas/schemas, add bounded capacity, resume replay from durable checkpoints, and verify live freshness. Never "fix" lag by ACKing before destination writes.

---

## 62. Incident: Empty Queue, Wrong Projection

Possible causes: lost events, wrong key mapping, upcaster bug, old snapshot regression, missing tombstones, or consumers falsely reporting success.

### 62.1. Procedure

1. Pick one incorrect key and read its authoritative source revision.
2. Trace the outbox record, `eventId`, and cursor for that revision.
3. Trace broker delivery and consumer outcome.
4. Inspect the destination item and its fingerprint/revision.
5. Compare source fields against the projection schema.
6. Check cache and GSI visibility separately.
7. Reapply the authoritative full state via epoch-aware conditional update.
8. Scan and reconcile the entire affected partition/tenant.
9. Fix the root cause and add a regression test.

### 62.2. Never Blindly Upsert the Whole Table

If source reads are stale or backfill uses the wrong epoch, blind upserts make corruption worse. Preserve revision guards and source read contracts.

---

## 63. Incident: Poison Event

An event with a new `schemaVersion` lacking an upcaster or missing a required `customerId` must never be coerced into `customerId=""` just to get past the error.

### 63.1. Playbook

- Park the event with its identity and revision.
- Alert the owner.
- Inspect the schema registry, producer version, and validation rules.
- Deploy a safe decoder/upcaster.
- Replay the original event (never edit its revision to force a win).
- Reconcile the affected row after replay.
- Close the incident once evidence proves correctness.

### 63.2. Security

DLQs can contain PII or malicious payloads. Enforce encryption, quotas, permissions, retention, and auditing; never copy raw payloads into open tickets.

---

## 64. Incident: Deleted Booking Reappeared

Check possible causes:

- Did a physical delete erase the tombstone revision?
- Did a tombstone TTL expire inside the replay horizon?
- Did an old backfill snapshot overwrite after the delete?
- Did a code path omit the conditional guard?
- Was the source restored to an earlier epoch?
- Are caches or search indexes still serving deleted entries?

### 64.1. Actions

Pause critical read paths if risk warrants; confirm authoritative deletion at the source; restore the tombstone with valid revision/epoch; audit the replay horizon; purge caches/indexes per policy; run reconciliation and report any privacy impact.

---

## 65. Incident: Outbox Backlog Stuck

Inspect `publishState`, polling index, claim leases, relay fencing, broker ACKs, credentials/quotas, retention TTLs, and crashed relay workers.

### 65.1. Never Purge Pending Outbox Records to Free Disk

Those records may be the only durable record of unpublished changes. Deleting them turns a lag incident into **permanent derived-data loss unless a full rebuild exists**.

### 65.2. After Recovery

Let the relay republish safely, let consumers deduplicate, monitor source-to-visible lag, and reconcile affected rows.

---

## 66. Protecting Tenants and Sensitive Data

A projection creates an additional copy of customer information. Checklist:

- Compound keys include a trusted tenant namespace.
- Tenant ID comes from an authenticated source, never an unchecked HTTP body.
- Reader APIs enforce tenant authorization.
- Least-privilege IAM/KMS/network policies for source, relay, consumer, and sink.
- No PII exposed in metrics, traces, DLQs, or sample datasets.
- Separate minimal tombstone/deletion metadata from PII requiring erasure.
- Apply privacy deletion/suppression to caches, search, read models, and backups per policy.
- Rebuilds and restores must not re-expose legitimately erased customer data.

### 66.1. Never Trigger Emails or Payments During Replay

Projection rebuilds must run side-effect-free. Email and payment workflows need dedicated idempotency mechanisms rather than relying only on the read model's `aggregateRevision`.

---

## 67. Evolving Event Schemas After a Year in Production

Event v2 might introduce a `pickupLocationId` field.

### 67.1. New Readers Must Understand Old Events

Replays from backups or outboxes will still contain v1 records. New consumers need upcasters or explicit authoritative fallbacks—never fabricate a dummy location.

### 67.2. `schemaVersion` Differs From `aggregateRevision`

The same `aggregateRevision` can be serialized across different schema versions. When comparing fingerprints, compare a **canonical semantic representation** after upcasting rather than hashing raw JSON with varying field order.

### 67.3. New Writers Must Not Break Old Consumers

Deploy reader compatibility before producers emit new schemas, or enforce topic/adapter version policies. Compatibility contracts are governed by retention and replay windows, not just release timestamps.

---

## 68. Capacity Planning for Catch-Up

Suppose a backlog of 2.4 million events exists, the source produces **900 events/s**, and destination apply capacity is **1,500 events/s**.

\[
T_{\mathrm{catchup}}
=
\frac{2{,}400{,}000}{1500-900}
=
4000\mathrm{\ seconds}
\approx 66.7\mathrm{\ minutes}.
\]

This is an idealized constant-rate calculation. Hot partitions, throttling, large events, GSI maintenance, or poison queues change the actual ETA.

### 68.1. When There Is Zero Headroom

If consumer apply rate ≤ arrival rate, the backlog cannot drain while traffic stays constant. Add capacity, optimize the write model, partition more effectively, or shed permitted load.

### 68.2. Do Not Blindly Scale Up Workers

A single hot tenant or key may only suffer worse contention. Scaling workers must preserve per-key correctness and stay within concurrency and cost limits.

---

## 69. Revision Guard Alone vs. Inbox Needed

| Consumer | Is a revision guard enough for state? | Additional requirements |
| --- | --- | --- |
| Full-state per-booking projection | Yes, under preconditions | Atomic condition, tombstone, fingerprint |
| Incremental +1 counter | No | Event dedupe, gap/order control |
| Email/webhook | No | Side-effect idempotency |
| External payment | No | Provider request ID, ledger reconciliation |
| Append-only immutable audit | Unique event ID helps | Complete ordered event history |
| Multi-item projection | Not sufficient alone | Transaction / partial-write recovery |
| Search document snapshot | Possibly | Index visibility, delete version retention |
| Ephemeral Redis cache | Depends on cache contract | Source fallback, eviction policy |
| Cross-region multi-writer | No, unless revision is global authority | Conflict protocol / epoch |

---

# Part XI — Independent Practice

## 70. Suggested Dataset

Create synthetic records:

```text
Tenant rental-a:
  booking-1 rev1 CREATED
  booking-1 rev2 CONFIRMED
  booking-1 rev3 CANCELLED
  booking-1 rev4 DELETED

Tenant rental-b:
  booking-1 rev1 CREATED
  booking-2 rev1 CREATED
  booking-2 rev2 CONFIRMED
```

Both tenants reuse `booking-1` specifically to catch keys missing a tenant namespace.

---

## 71. Exercise 1 — Draw the Boundaries

Diagram MongoDB → outbox → relay → broker → DynamoDB. Mark which transaction is truly atomic and where replays can occur.

**Hint:** The source booking mutation and outbox insert share one local transaction; the broker and sink sit outside it.

---

## 72. Exercise 2 — Publish After Commit

Simulate a crash between `saveBooking()` and `publishEvent()`.

**Question:** Where is the lost-change window? What does the transactional outbox fix?

---

## 73. Exercise 3 — Relay Crash

The relay sends `evt-12`, the broker ACKs, and the relay crashes before marking it sent.

**Question:** What happens when the relay retries? Why is that not a design bug when the consumer is idempotent?

---

## 74. Exercise 4 — Delivery Duplicate

Submit the same `rev8` event twice to `Projector.apply`.

**Question:** What outcomes are returned on the first and second calls?

**Hint:** `APPLIED`, then `DUPLICATE_NOOP`.

---

## 75. Exercise 5 — Late Arrival of an Old Event

Submit rev10, then rev9.

**Question:** What is the final revision? How do you enforce this across two projector pods?

**Hint:** 10; atomic conditional write at the sink.

---

## 76. Exercise 6 — Equal-Revision Conflict

Same revision but differing `status`.

**Question:** Should you pick the later-arriving event or larger `occurredAt` as the winner?

**Hint:** No; investigate the source protocol.

---

## 77. Exercise 7 — Tombstone

Physically delete rev13, then redeliver an old UPSERT rev12.

**Question:** Why is resurrection possible? How should the tombstone item be modeled?

---

## 78. Exercise 8 — GSIs and Deletes

The base item holds `{revision:13, deleted:true}` without GSI key attributes.

**Question:** Why does this both block stale replays and exclude the item from customer queries?

---

## 79. Exercise 9 — Dedupe by Event ID Only

Two events with different IDs carry the same revision and full-state payload.

**Question:** Does an `eventId` inbox automatically eliminate semantic duplicates?

**Hint:** No; revision/fingerprint checks are needed.

---

## 80. Exercise 10 — Delta Counter

Both rev5 and rev6 are `increment(+1)`, and rev6 arrives before rev5.

**Question:** Can you skip the lower revision and still get the right total?

**Hint:** No; every delta must be accounted for.

---

## 81. Exercise 11 — CAS Race

Consumer A reads destination rev7. Consumer B writes rev9. A unconditionally writes rev8.

**Question:** What bug occurs? Where must the version check live?

---

## 82. Exercise 12 — DynamoDB Condition Failure

Incoming rev12 arrives when the destination is at rev13.

**Question:** What is the outcome? Should you keep retrying?

**Hint:** `STALE_NOOP` under the full-state model.

---

## 83. Exercise 13 — Equal-Revision Readback

Incoming rev12 meets destination rev12.

**Question:** Why compare fingerprints before ACKing?

---

## 84. Exercise 14 — Unknown Outcome

A DynamoDB write times out; retrying rev15 fails the condition, and readback shows matching revision and fingerprint.

**Question:** Could the first attempt have committed? What is your conclusion?

---

## 85. Exercise 15 — Early ACK

The consumer ACKs the broker before sending the write; the JVM crashes before writing.

**Question:** How is the event lost?

---

## 86. Exercise 16 — Poison Event

An event arrives with a newer `schemaVersion` unsupported by the consumer.

**Question:** How do you handle it without silently dropping updates?

**Hint:** Park/DLQ, alert, add upcaster/decoder, replay.

---

## 87. Exercise 17 — Snapshot and CDC Race

Backfill sends rev20 after CDC has already applied rev21.

**Question:** Which final state is correct, and why?

---

## 88. Exercise 18 — Expired Cursor

A consumer stays offline beyond CDC retention, invalidating its resume token.

**Question:** Can it simply subscribe from "latest" and declare completeness?

**Hint:** No; rebootstrap and reconcile.

---

## 89. Exercise 19 — Unchanged Records

A booking from last year has generated no recent CDC events.

**Question:** How does it enter the read model?

**Hint:** Initial snapshot/backfill.

---

## 90. Exercise 20 — GSI Lag

The base table has applied rev20, yet a GSI query does not see it immediately.

**Question:** How do you measure `applied` and `visible` separately?

---

## 91. Exercise 21 — Restore Epoch

The source at rev100 is restored back to rev90 while the destination stays at rev100.

**Question:** Why shouldn't you disable CAS to force rev91 updates? What should you do instead?

---

## 92. Exercise 22 — Tenant Collision

Two tenants both use `bookingId=booking-1`.

**Question:** Why is keying solely on `bookingId` both a correctness bug and a security bug?

---

## 93. Exercise 23 — Email Side Effect

A consumer both updates the projection and sends an email; the broker redelivers the message.

**Question:** Does the projection's version guard prevent sending duplicate emails?

**Hint:** No; emails require separate idempotency.

---

## 94. Exercise 24 — Catch-Up Duration

Backlog is 2.4 million, apply rate is 1,500/s, and arrival rate is 900/s.

**Question:** What is the theoretical ETA? What happens if apply drops to 800/s?

---

## 95. Exercise 25 — Reconciliation

Source is rev31 `CANCELLED`, projection is rev29 `CONFIRMED`, and queue lag is 0.

**Question:** Why is this still a bug? List the steps to trace the missing change.

---

## 96. Exercise 26 — Privacy

A booking is deleted in MongoDB, yet the DLQ still holds `customerName` and OpenSearch still returns old results.

**Question:** Which components and processes must remediate this?

---

## 97. Exercise 27 — Java Lab

Change the submission sequence in `DerivedViewLab.main` to:

```text
rev3, rev1, rev4, rev2, rev4
```

**Task:** List every outcome, the final revision, and tombstone status. Explain why full-state permits revision skipping whereas deltas do not by default.

---

## 98. Exercise 28 — Parallel Apply

Launch 8 threads concurrently applying shuffled revisions 1–20 into one JVM `Projector`.

**Task:** Prove the final revision is 20 once rev20 has been applied, regardless of ordering. Then explain why this Java code is **not** distributed CAS across multiple pods.

---

## 99. Exercise 29 — Production Rollout

Design a rollout covering:

1. Creating target table/GSI.
2. Enabling transactional outbox.
3. Deploying projector in shadow mode.
4. Source snapshot + capture fence.
5. CDC catch-up.
6. Reconciliation.
7. Canary reads.
8. Cutover.
9. Monitoring / rollback horizon.
10. Contracting the old read path.

**Task:** For each phase, specify the exit gate, metrics, rollback action, and owner.

---

## 100. Exercise 30 — Integrated System Design

A Java car rental application uses canonical MongoDB, an at-least-once broker, a DynamoDB customer view, a Redis cache, and OpenSearch. Events contain full after-images, monotonic revisions, tombstones, and tenant IDs.

Design the complete specification:

1. Source authority and booking uniqueness.
2. Event schema, event ID, operation ID, and revision.
3. Atomic source update + outbox.
4. Relay lease, publish, and ACK.
5. Broker partitioning and delivery contract.
6. Projector atomic conditional writes.
7. Same-revision fingerprint verification.
8. Tombstone retention and sparse GSIs.
9. Unknown outcomes, duplicates, and out-of-order arrivals.
10. Full-state vs. delta handling.
11. Inbox design when side effects exist.
12. Backfill + CDC gapless handoff.
13. Per-tenant reconciliation and visible watermarks.
14. DLQ, schema evolution, and PII policy.
15. Retry budgets and hot-partition capacity.
16. Restore epochs and rebuilds.
17. Canary rollout and rollback.
18. Fault-injection test suite.
19. Freshness and correctness SLOs.
20. Runbooks, owners, and evidence artifacts.

**Hint:** Demonstrate with sample events that **duplicates and reordering never decrease revisions or resurrect bookings**, and explicitly state **when a version guard alone is insufficient**.

---

# Part XII — Acceptance Checklist and Common Misconceptions

## 101. Acceptance Checklist

### Source

1. Clear canonical store and business invariants.
2. Source commit + outbox share an appropriate atomic scope.
3. Event ID, tenant, aggregate, revision, and schema version present.
4. Full-state events cover all fields needed by projections.
5. Revisions issued by source authority, monotonic per aggregate.
6. Source command retries enforce idempotency/uniqueness.

### Broker and Consumer

7. Relay uses retries, leases, and a durable outbox.
8. Broker ACK happens only after verified apply or no-op.
9. Timeouts are never assumed to mean failed writes.
10. Inbox/transactions protect non-replacement state effects.
11. Poison/DLQ policy exists—never silently drop messages.
12. Retry budgets, backoff/jitter, and metrics configured.
13. Stream retention and cursor recovery paths documented.

### Projection

14. Atomic revision condition enforced at destination.
15. Duplicate, stale, and semantic conflict outcomes classified.
16. Deletes preserve tombstones or high-watermarks.
17. Same-revision payload conflicts are never hidden.
18. Cross-tenant keys cannot collide.
19. GSI/index visibility measured on real query APIs.
20. Source epoch/restore plan exists.

### Bootstrap and Operations

21. Gapless snapshot + change-capture protocol defined.
22. Backfill checkpoints progress and throttles load.
23. Reconciliation verifies keys, revisions, fields, and tombstones.
24. Applied and visible watermarks tracked.
25. Fault tests cover crashes, timeouts, replays, and reordering.
26. Alerts monitor backlog age, mismatches, DLQs, and conflicts.
27. Canary cutover and rollback path tested.
28. Privacy protections enforced across all sinks.
29. Runbooks and clear owners assigned.
30. Periodic rebuild drills scheduled.

---

## 102. Thirty Misconceptions

1. **"The broker always delivers once."** At-least-once frequently redelivers.
2. **"Transactional outbox eliminates all duplicates."** Consumers must still be idempotent.
3. **"EventId alone prevents older events from regressing state."** You still need a version guard.
4. **"Two API writes to two databases are atomic."** Partial success can occur.
5. **"A timeout proves the write did not commit."** The outcome is unknown.
6. **"ACKing the broker before writing is safe."** A crash can lose the event.
7. **"Conditional failure always means duplicate."** It could be stale or a payload conflict.
8. **"Client timestamps establish global commit order."** Not guaranteed.
9. **"Full-state and delta events share one replay strategy."** Deltas often need complete history.
10. **"Revisions across two bookings are globally comparable."** Usually scoped per aggregate only.
11. **"Java `synchronized` protects multiple pods."** It does not.
12. **"Client read-before-write prevents races."** Atomic DB mutations are required.
13. **"Physical deletes prevent resurrection."** Often the exact opposite happens.
14. **"Short tombstone TTLs are always better."** Safe only within a proven finite replay horizon.
15. **"DynamoDB GSIs are as strongly consistent as the base table."** Usually eventual.
16. **"An empty queue proves all data is present."** Unchanged historical records may be missing.
17. **"Subscribing to CDC after a scan drops no events."** A gap exists between scan and subscribe.
18. **"Finishing backfill eliminates drift."** Old writers, bugs, or retries can still drift.
19. **"Schema version equals source revision."** Two fields with distinct purposes.
20. **"A DLQ is a place to dump bad messages."** It is a quarantine requiring action.
21. **"Retry every error forever."** Poison events must be classified and parked.
22. **"Repair the canonical store from the projection when they diverge."** Source is the authority.
23. **"ACKing verified duplicates loses data."** Verified no-ops are safe per contract.
24. **"Skipping older revisions is safe for payment ledgers."** Not by default.
25. **"Preventing projection duplicates prevents duplicate emails."** External side effects are separate.
26. **"Deleting at the source deletes everywhere."** Caches, indexes, DLQs, and backups remain.
27. **"Restored source rev90 shares the same epoch as destination rev100."** Needs a new epoch/rebuild.
28. **"Just add more workers to catch up."** Hot keys or throttling can worsen.
29. **"Matching row counts mean matching datasets."** Keys, fields, and revisions can still differ.
30. **"Passing unit tests proves end-to-end correctness."** Requires integration, fault, and rebuild drills.

---

## 103. Conclusion

**Synchronizing a derived data store and handling duplicate events** requires co-designing across three boundaries: **the source must durably record changes**, **the delivery path may retry**, and **the target store must apply state safely under duplicate or out-of-order deliveries**.

With a MongoDB source, a transactional outbox binds booking mutations to outbox event records inside one transaction. Over an at-least-once broker, ACKs occur only after state application or a verified no-op. In a DynamoDB read model, atomic conditional writes keyed by `aggregateRevision`, semantic fingerprints, and versioned tombstones **prevent regressions and record resurrections** when events carry full-state snapshots with trustworthy source revisions. When events represent deltas, ledgers, or trigger external side effects, add **ordered replay, inboxes, transactional/idempotency controls, and reconciliation**.

A system is ready when you can rerun the Java lab, inject crashes after sink writes before ACKs, reorder events, backfill old data, delete bookings, let CDC hit retention expiry, and **recover the projection from the authoritative source while maintaining invariants, freshness SLOs, and data access controls**. Success is measured not merely by "messages processed," but by **proof of correct final state, surfaced anomalies, and verified rebuildability under failure**.
