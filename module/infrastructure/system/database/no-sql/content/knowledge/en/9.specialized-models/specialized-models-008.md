# Append-Only Event Data and Replay Needs

In NoSQL systems, many data models focus on answering **what the current state is**: which status an order holds, which items sit in a cart, or what the latest reading from a device is. Yet some systems also need to know **what happened to produce that state**, and whether **history can be replayed to rebuild results** if a processor, index, or reporting table fails.

That is the domain of **append-only event data** and **replay**. Instead of overwriting a single value in place, the system appends new events to a historical stream. Multiple processors can read that stream to build current state, search indexes, reports, aggregations, or downstream projections.

This capability is powerful, but it does not come for free just by deploying a message broker or naming a table **Events**. Reliable replay requires solving **ordering, durability, identity, deduplication, retention, schema evolution, transactional boundaries, and side effects**. Without those guarantees, re-reading events can corrupt data or repeat dangerous actions like emailing customers, charging cards, or dispatching shipments.

## 1. From Storing State to Storing Event History

Suppose the current order document is:

~~~json
{
  "orderId": "O-1042",
  "status": "CONFIRMED",
  "total": 530000,
  "version": 3
}
~~~

This document tells us the order is confirmed, but not the steps leading up to it. An event stream can record:

~~~text
1. OrderCreated(orderId=O-1042, total=530000)
2. InventoryReserved(orderId=O-1042, reservationId=R-21)
3. OrderConfirmed(orderId=O-1042)
~~~

With a clearly defined event-application function, state can be reconstructed:

~~~text
state = emptyOrder
state = apply(state, OrderCreated)
state = apply(state, InventoryReserved)
state = apply(state, OrderConfirmed)

=> state.status = CONFIRMED
~~~

The key difference is that **history is never lost when state changes**. When an order moves from PENDING to CONFIRMED, the system appends a new event rather than mutating PENDING in place and pretending the order was always CONFIRMED.

### 1.1. Append-Only Is a Logical Principle

**Append-only** means that when something new occurs, the system writes a new event record while preserving the meaning of committed prior records. For example:

~~~text
OrderCreated
OrderConfirmed
OrderCancellationRequested
OrderCanceled
~~~

Never overwrite the old OrderConfirmed event to become OrderCanceled. Those two events occurred at different times; history must reflect that.

However, append-only **does not automatically mean retained forever**. A broker can expire retention, a log can compact by key, archives have deletion policies, and sensitive data may require dedicated erasure rules. Replayability is bounded by whatever history genuinely remains intact.

### 1.2. Commands, Events, and State Are Distinct

| Concept | Meaning | Example |
|---|---|---|
| **Command** | Request to perform an action; may be rejected | ConfirmOrder |
| **Event** | A fact recorded as having occurred | OrderConfirmed |
| **State** | Current outcome after applying events | status = CONFIRMED |
| **Notification** | Message sent to a recipient to inform or trigger work | SendConfirmationEmail |

Never emit OrderConfirmed immediately upon receiving ConfirmOrder before business rules are verified. Likewise, never replay OrderConfirmed events to re-invoke order confirmation commands.

### 1.3. Benefits and Costs

Storing events supports traceability, reconciliation, multiple read models, and post-failure rebuilds. In return, it increases record count and demands historical schema management, replay tooling, idempotency, and retention planning. For a small CRUD application that needs no history or projections, direct state storage can be simpler and better suited.

## 2. How Is an Event Designed?

An event record usually carries common metadata alongside a business payload:

~~~json
{
  "eventId": "evt-000103",
  "eventType": "OrderConfirmed",
  "schemaVersion": 2,
  "tenantId": "T-10",
  "aggregateType": "Order",
  "aggregateId": "O-1042",
  "aggregateVersion": 3,
  "occurredAt": "2026-11-14T08:03:00Z",
  "recordedAt": "2026-11-14T08:03:01Z",
  "correlationId": "req-7281",
  "causationId": "evt-000102",
  "payload": {
    "confirmedTotal": 530000,
    "currency": "VND"
  }
}
~~~

| Component | Role |
|---|---|
| **eventId** | Stable identifier across retries and replays; supports deduplication |
| **eventType** | Determines how the event is interpreted |
| **schemaVersion** | Enables reading records across multiple payload versions |
| **tenantId** | Defines ownership scope, access control, and storage placement |
| **aggregateId** | Identifies the business entity affected by the event |
| **aggregateVersion** | Supports ordering and optimistic concurrency per aggregate |
| **occurredAt** | Timestamp when the business occurrence happened |
| **recordedAt** | Timestamp when the event was recorded by the system |
| **correlationId** | Links steps belonging to one request or workflow |
| **causationId** | Points to the command or event that triggered this event |
| **payload** | Facts needed to reprocess without guessing from current mutable state |

Not every application needs every field above. Sensor events may care about deviceId, eventTime, and measurement; business event sourcing requires versions or strong per-aggregate ordering. However, an under-specified event payload can make replay unable to reconstruct results.

### 2.1. Events Should Describe Meaningful Facts

For example, OrderConfirmed usually carries clearer meaning than a generic OrderChanged record with a raw status field. Even so, generic change events can fit CDC or technical sync pipelines. Choose the semantic level based on consumer needs.

### 2.2. Never Fill Historical Context Arbitrarily from Current State

If OrderCreated stores only productId and quantity, and a replay looks up the **current** price from Product, historical revenue changes whenever a product price rises. If the business requires price at purchase time, the event—or an authoritative historical record—must preserve **unitPrice, currency, and tax policy/version**.

Similarly, if replay needs historical exchange rates, discount tiers, or past permissions, identify the immutable historical source to read from. A handler querying live mutable APIs cannot reliably reproduce past results.

## 3. Distinguishing Event Logs, Event Sourcing, CDC, Audit Trails, and Queues

These patterns are often used together, yet they are not synonymous.

| Pattern | Authoritative source | Purpose and replayability |
|---|---|---|
| **Append-only event log** | Depends on log design | Re-read recorded items still within retention |
| **Event sourcing** | Event stream is the source of aggregate state | Rebuild aggregates/projections by applying events |
| **CDC (Change Data Capture)** | Tracked state database | Emit changes to sync sinks, search, analytics |
| **Audit trail** | Business or system trace log | Inspect who did what and when; may lack data to rebuild full state |
| **Event streaming** | Event broadcast/replication stream | Independent consumers reading and rewinding by position |
| **Message queue** | Work queue | Task dispatch and retries; often deletes messages after ACK |

### 3.1. Event Sourcing Is a Source-of-Truth Decision

In **event sourcing**, a stream like the following is the order's authoritative source:

~~~text
Order/O-1042:
  sequence 1: OrderCreated
  sequence 2: InventoryReserved
  sequence 3: OrderConfirmed
~~~

Current Order state is purely derived. Another system might treat the Orders table as primary and use an outbox to emit OrderConfirmed downstream; that system uses event-driven messaging, not necessarily event sourcing.

### 3.2. CDC Reflects Storage Changes, Not Always Business Events

CDC can report that an Orders row changed status from PENDING to CONFIRMED. Yet if a ConfirmOrder command was rejected, the database never changed and CDC emits nothing. Thus CDC excels at data synchronization, not replacing every business audit requirement.

### 3.3. Audit Logs Are Not Always Enough for Replay

An audit entry “U-17 clicked Save” helps investigations, yet lacks the full data needed to rebuild state. Conversely, an event sufficient for state replay may not satisfy all audit requirements around access control, tamper evidence, or human attribution.

## 4. Partitioned Logs, Ordering, and Offsets

Distributed log systems typically divide data into **partitions** or **streams**. Each partition has its own sequential order, enabling independent parallel consumption.

~~~mermaid
flowchart LR
    PROD["Producers"] --> LOG["Durable event log"]
    LOG --> P0["Partition 0"]
    LOG --> P1["Partition 1"]
    P0 --> C1["Read model consumer"]
    P1 --> C1
    P0 --> C2["Analytics consumer"]
    P1 --> C2
~~~

### 4.1. Offsets Are Not Business Identifiers

An offset is a position within a single partition/stream; it lets consumers track read progress. Offset 100 in partition 0 does not imply that event occurred before offset 90 in partition 1. Nor should offsets serve as system-wide eventIds.

EventId identifies the event. AggregateVersion tracks ordering per business entity. Offset tracks log consumption progress. All three concepts can coexist cleanly.

### 4.2. Partition Keys Determine Where Order Is Preserved

If OrderCreated, InventoryReserved, and OrderConfirmed for the same order must stay ordered, routing by **orderId** or composite **tenantId + orderId** to the same stream/partition makes sense.

| Key choice | Benefit | Trade-off |
|---|---|---|
| aggregateId | Events for one aggregate are processed in order easily | Ultra-hot aggregates can bottleneck one partition |
| tenantId | Easy per-tenant grouping | Large tenants can overload a single partition |
| tenantId + aggregateId | Isolates tenants and usually distributes load better | Must serialize and route deterministically |
| Random key per event | Distributes load fairly evenly | Events of the same aggregate can arrive out of order |
| Time bucket | Convenient for lifecycle retention | Late-event handling and cross-bucket reads get complex |

Choosing a partition key is only half the story: if a consumer processes events from one partition concurrently and commits results out of order, ordering guarantees still break.

### 4.3. Never Assume Global Ordering

Multi-partition systems typically guarantee order only within each partition. Enforcing global ordering across all customer transactions requires extra coordination or a single serialization point, usually capping throughput and availability.

Most workloads only need ordering **per aggregate**. Do not sacrifice scalability for global ordering when the domain does not require it.

### 4.4. Event Time Differs from Recorded Time and Processing Time

A device can measure at 08:00, upload at 09:00, and get processed by a consumer at 09:03:

~~~text
eventTime      = 08:00
recordedTime   = 09:00
processingTime = 09:03
~~~

Sensor history queries usually use eventTime, whereas offset replay uses recorded log positions. Sorting the log by eventTime can distort arrival history, especially under late events and clock skew. Event-time aggregations often require watermarks, late-arrival policies, and windows—distinct from business ordering by aggregateVersion.

## 5. Durable Event Writes: Why Dual Writes Fail

Suppose a system confirms an order:

~~~text
1. UPDATE Orders SET status = CONFIRMED
2. PUBLISH OrderConfirmed to EventLog
~~~

If step 1 succeeds and the process crashes before step 2, source state changed while consumers never receive the event. If you publish first and the database transaction rolls back, consumers react to an event that never committed.

### 5.1. Transactional Outbox

The **transactional outbox** pattern records the data change and the pending event inside **the same atomic transaction boundary**:

~~~text
BEGIN TRANSACTION
  update Order to CONFIRMED
  insert Outbox(eventId, OrderConfirmed)
COMMIT

Publisher:
  read unsent outbox
  publish to broker
  mark delivery progress
~~~

~~~mermaid
flowchart TD
    CMD["ConfirmOrder"] --> TX["Atomic transaction"]
    TX --> ORD[("Orders")]
    TX --> OUT[("Outbox")]
    OUT --> PUB["Publisher"]
    PUB --> LOG["Durable log"]
    LOG --> PROJ["Consumers"]
~~~

If Orders and Outbox live in shards or engines lacking cross-item transactions, merely inserting two separate records does not guarantee atomicity. Use properly scoped transactions, CDC from committed sources, or another suitable mechanism.

An outbox reduces the risk of **committing state while losing the intent to publish**; it does not guarantee messages are published only once. The publisher can crash after publishing and before marking sent. Consumers must still deduplicate.

### 5.2. Expected-Version Appends

In event sourcing, an operation can append directly to a stream:

~~~text
append(
  stream = Order/O-1042,
  expectedVersion = 2,
  event = OrderConfirmed(version=3)
)
~~~

If two writers both read version 2, the event store must perform an atomic version check and append so both cannot write version 3. The losing writer reloads fresh state and re-evaluates the command.

### 5.3. Define Durability by ACK and Replication

A broker acknowledging success can mean different things: leader received, fsynced to disk, or replicated across multiple replicas. Those settings govern data loss during node/region failures and directly affect replayability.

Verify:

- When is a producer write considered committed?
- Can producer retries create duplicates or reorder messages?
- What are the replication factor, acknowledgment mode, and RPO?
- On leader failover, can previously ACKed records be lost?
- To which regions are events persisted and replicated?

Never assume every product labeled **durable** shares identical guarantees.

## 6. When Does the Need for Replay Arise?

**Replay** means re-reading recorded events and running them through a processor to recreate or update derived outputs.

Common scenarios:

1. **Rebuild a projection:** OrdersByCustomer table was lost or corrupted.
2. **Fix calculation bugs:** old revenue projector mishandled refunds.
3. **Add a new index:** populate a new search index from event history.
4. **Restore an aggregate:** compute state from stream/snapshots in event sourcing.
5. **Reconciliation:** compare projections against re-evaluated source events.
6. **Backtesting:** run a new algorithm over historical data without touching live tables.
7. **Migration:** move data to a new model or storage engine.

### 6.1. Single-Aggregate Replay vs. Full-Stream Replay

| Form | Scope | Key considerations |
|---|---|---|
| Aggregate replay | Individual Order or Account stream | Start from right version, ensure no missing events |
| Projection replay | Multiple streams/partitions | Ordering, idempotency, checkpoints, catch-up |
| Time-range replay | Subset of events or offsets | Requires initial baseline state and late-event rules |
| Full history replay | All available events | Cost, legacy schemas, retention, side effects |

Replaying from the start of a log with 30-day retention cannot accurately rebuild a 2-year report without an archive or alternative source.

### 6.2. Conditions for Trustworthy Replay

- Events carry enough data to compute the result.
- The source retains all necessary events.
- Consumers can decode legacy schema versions.
- Events carry eventId/sequence metadata to detect duplicates and gaps.
- State-building functions avoid querying mutable external state.
- Checkpoints advance only after corresponding outputs are durable.
- External business side effects are isolated from projection building.
- A catch-up mechanism ingests live events arriving during replay.
- Reconciliation, rollback, and tenant/region access controls are in place.

## 7. Replay Must Never Re-Execute Side Effects

Suppose the OrderConfirmed consumer performs four actions:

~~~text
1. Update OrdersByCustomer
2. Increment confirmed order count in reporting
3. Send email to customer
4. Call external system to issue billing documents
~~~

Replaying one million events to fix a broken read model while running all four actions would resend old emails and generate duplicate invoices.

The solution separates the **projection handler** from the **effect handler**:

~~~mermaid
flowchart TD
    EVT["OrderConfirmed"] --> PROJ["Projection handler"]
    EVT --> LIVE["Live effect handler"]
    PROJ --> DB[("Read model")]
    LIVE --> EXT["Email / external services"]
    REPLAY["Replay job"] --> PROJ
~~~

During rebuilds, enable only operations writing the **target projection**—never payments, shipments, or emails. External effect handlers also need their own idempotency in live mode because messages can be redelivered.

### 7.1. applyEvent Should Be Deterministic for Identical Inputs

Pseudocode:

~~~text
applyEvent(state, event):
    switch event.type:
        case OrderCreated:
            return state with total=event.total, status=PENDING
        case InventoryReserved:
            return state with status=RESERVED
        case OrderConfirmed:
            return state with status=CONFIRMED
        case OrderCanceled:
            return state with status=CANCELED
~~~

This function should not read wall-clock time, fetch current catalog prices, generate random IDs, or call payment gateways. When a new algorithm intentionally computes results under updated logic, tag outputs with a **projector version** and bind immutable historical lookup data so results remain verifiable and reproducible.

### 7.2. Replay Is Not Re-Issuing Commands

An OrderConfirmed event states an order **was already confirmed**, not a fresh request to reserve inventory or capture payment again. Replay reconstructs derived representations of recorded facts; re-executing commands is a separate business workflow requiring explicit side-effect controls.

## 8. At-Least-Once Delivery, Duplicates, Checkpoints, and Idempotency

A consumer can crash after writing results yet before committing its offset:

~~~text
1. Consumer reads PaymentCaptured at offset 150.
2. Consumer adds 530000 to RevenueByDay.
3. Process crashes before persisting the new checkpoint.
4. After restart, consumer reads offset 150 again.
5. If it adds blindly again, revenue is double-counted.
~~~

### 8.1. Delivery Semantics

| Mechanism | Meaning | Application impact |
|---|---|---|
| At-most-once | May drop events to avoid redelivery | Unsuitable when data loss is unacceptable |
| At-least-once | An event may be delivered multiple times | Requires idempotency, deduplication, checkpoints |
| Exactly-once within supported scope | Engine guarantees single effect inside its transaction boundary | Verify whether sinks and external effects are included |

A stream processor's exactly-once guarantee **does not automatically extend to emails, payment gateways, or external databases outside its transaction**. Always verify the real boundary.

### 8.2. Idempotency via eventId

A projector can use:

~~~text
RevenueByDay(tenantId, date, total)
ProcessedEvent(eventId)

transaction:
    if eventId not yet recorded:
        add revenue
        insert ProcessedEvent(eventId)
commit
~~~

Checking **already processed** and updating the projection must share an atomic boundary. Reading ProcessedEvent and updating RevenueByDay in two non-atomic steps lets concurrent workers process the same event twice.

### 8.3. Idempotency via Aggregate Version

For a per-order state projection:

~~~text
storedVersion = 10
incoming event.version = 11  => can apply
incoming event.version = 10  => duplicate/stale, ignore
incoming event.version = 12  => missing version 11, handle gap
~~~

Version checking and state updates must run atomically or via CAS. For projections aggregating across multiple aggregates, one table-wide version is insufficient; design per-event/per-aggregate deduplication and contribution tracking.

### 8.4. Checkpoints Must Track Durable Progress

Checkpointing before writing to the sink risks **losing events** on crash. Checkpointing after writing to the sink risks **duplicate processing**, which is why projectors must be idempotent.

For partitioned logs:

- Persist progress per partition/stream.
- If processing concurrently, never commit an offset past an unfinished lower offset.
- Distinguish offsets received, processed, and committed.
- When sink and checkpoint cannot share one transaction, design safe recovery.

## 9. Out-of-Order, Duplicate, and Missing Events

In distributed systems, arrival order can differ from business order:

~~~text
Consumer receives:
  OrderConfirmed(version=3)
  OrderCreated(version=1)
  InventoryReserved(version=2)
~~~

Applying events blindly in arrival order corrupts projected state.

### 9.1. Handling Order According to Business Needs

- Route events for the same aggregate to a partition/stream with guaranteed ordering.
- Use aggregateVersion to detect gaps and duplicates.
- On missing versions, pause the aggregate, fetch missing events, or reconcile against source.
- For event-time aggregations, apply windows/watermarks and late-event policies.
- If aggregations are genuinely commutative and idempotent, strict ordering may be unnecessary.

**Watermarks** in stream processing do not enforce per-aggregate state ordering; those are two distinct problems.

### 9.2. Poison Events and Corrupted Schemas

An unparseable event or invariant violation can trap a consumer in infinite retries. Distinguish:

- Transient sink errors: retry with backoff.
- Malformed payload/schema: quarantine or route to a DLQ for investigation.
- Missing critical sequence: pause that aggregate's stream and recover.
- Unrecoverable data errors: document impact scope and apply product-approved remediation.

Silently skipping bad events corrupts projections; apply explicit rules rather than blind “skip to keep moving.”

## 10. Safe Replay Workflow to Rebuild a Read Model

Suppose **OrdersByCustomer** was corrupted because an old consumer mishandled certain transitions. Source records and event logs remain intact. The goal is to build **OrdersByCustomer_v2** and switch the API over cleanly.

### Step 1: Lock Down Scope

Identify tenants, streams/partitions, history range, schemas, authoritative sources, and retention limits. If history was truncated, use archives/snapshots or document clear rebuild limits.

### Step 2: Prepare the New Projector

Projector v2 must parse legacy schemas, execute idempotently, and write only to the projection. Disable emailing, billing calls, and live side effects.

~~~text
source = OrderEvents
consumer = OrderProjectionV2
target = OrdersByCustomer_v2
mode = REBUILD
external effects = DISABLED
~~~

### Step 3: Record Per-Partition Boundaries

Identify starting points, inventory partitions/streams, and record starting offsets or sequences for each. Never substitute one global timestamp for offsets in systems lacking global order.

### Step 4: Replay into an Isolated Target with Checkpoints

~~~text
for each partition:
    read events starting at saved offset
    validate schema and tenant scope
    apply event to new projection idempotently
    save checkpoint after committed result
~~~

This is pseudocode; production jobs must handle batching, concurrency, and per-event error policies.

### Step 5: Catch Up to Live Traffic

While reading history, producers keep writing new events. Projector v2 must continue tailing the log, or stitch snapshot/backfill reads seamlessly with events produced after the saved boundary.

Never cut the API over to v2 immediately after reading a stale snapshot; verify live lag has caught up within agreed thresholds.

### Step 6: Reconcile and Cut Over

Compare record counts, statuses/versions, monetary totals, pagination order, duplicates, gaps, and lag. Switch reads once validation passes and v2 has caught up. Retain a rollback path during verification.

### Step 7: Record Replay Job Audit Metadata

Log projector version, tenant scope, start/end offsets, processed event count, errors, reconciliation checksums/metrics, cutover timestamp, and owner. This makes the state of the rebuilt read model auditable.

~~~mermaid
flowchart TD
    SOURCE["Event log"] --> OLD["Old projector"]
    SOURCE --> NEW["Replay projector v2"]
    NEW --> TARGET[("Read model v2")]
    NEW --> CHECK["Checkpoint per partition"]
    TARGET --> VALIDATE["Reconcile and catch-up"]
    VALIDATE --> CUT["Switch API reads"]
~~~

## 11. Snapshots and Faster Aggregate Recovery

When an aggregate accumulates thousands of events, replaying from event 1 on every load gets expensive. A **snapshot** saves state at a known version:

~~~json
{
  "aggregateId": "O-1042",
  "snapshotVersion": 1000,
  "schemaVersion": 3,
  "state": {
    "status": "PROCESSING",
    "total": 530000
  }
}
~~~

Recovery:

~~~text
state = loadSnapshot(aggregateId)
for event in loadEventsAfter(snapshotVersion):
    state = apply(state, event)
~~~

Snapshots must capture **the exact state at the exact sequence**. If a snapshot reflects version 1003 yet is labeled 1000, replaying subsequent events double-applies or corrupts state.

### 11.1. Snapshots Do Not Replace Full History

An aggregate snapshot at version 1000 suffices to restore subsequent state, yet cannot compute daily revenue from 3 years ago if historical financial events were purged.

Distinguish:

- **Restoring latest state:** snapshots plus tail events may suffice.
- **Building arbitrary future historical projections:** requires retaining events or equivalent historical records.

### 11.2. Snapshots Also Have Schemas and Access Controls

Snapshots hold business data, potentially including sensitive fields. They require versioning, retention, backups, tenant isolation, and verification just like primary data.

## 12. Schema Evolution and Replaying Legacy Events

Append-only events often outlive many application releases. An old OrderCreated event might look like:

~~~json
{
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "payload": {"total": 530000}
}
~~~

A newer version:

~~~json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "payload": {
    "total": 530000,
    "currency": "VND",
    "taxIncluded": true
  }
}
~~~

Projector v2 cannot assume every legacy event carries currency and taxIncluded.

### 12.1. Strategies for Supporting Historical Schemas

| Approach | Idea | Caution |
|---|---|---|
| Backward-compatible reader | Handle both old and new fields | Defaults must be business-accurate |
| Upcaster | Transform v1 events into the new logical shape before apply | Never fabricate historical facts |
| Versioned event types | Express semantic shifts via explicit types/versions | Consumers must handle multiple types |
| Controlled migration/rebuild | Migrate to new read models or logs | Requires reconciliation and cutover boundaries |

If v1 events lack currency and multiple currencies existed historically, defaulting all old events to VND corrupts reports. Consult reliable supplementary sources or explicitly scope what cannot be reconstructed accurately.

### 12.2. Contracts on Both Producers and Consumers

New producers may emit new schemas while old consumers are still running; new consumers must still parse old schemas during replay. Maintain compatibility rules, schema registries or contract tests, versioned logic, and staged rollout plans.

Never repurpose an existing eventType with a radically different meaning without a compatibility strategy.

## 13. Retention, Archiving, Compaction, and Replay Horizons

**Append-only does not mean events stay in the broker forever.** Systems commonly use:

- Time- or size-based retention.
- Key-based log compaction retaining only the latest value per key.
- Archiving events to object storage / cold tiers.
- State snapshots paired with an event tail.
- Erasure driven by privacy, contractual retention, or data residency.

**Key-based log compaction** in a broker differs from **LSM-tree SSTable compaction**. Log compaction discards intermediate updates for the same key so full update history may no longer exist. SSTable compaction reorganizes physical storage files underneath. The two have different purposes and semantics.

### 13.1. Replay Horizon

| Goal | Minimum history needed |
|---|---|
| Consumer restarts after a 24-hour outage | Events retained back to its checkpoint |
| Rebuild a 90-day report | Events or archives covering 90 days |
| Restore latest state | Valid snapshot + event tail, or full stream |
| 5-year audit | History with required audit fields and retention |
| Build a new projection from day one | All required events or an authoritative historical backup |

With 7-day broker retention, you cannot promise a 2-year replay without archives, snapshots, or another durable data source.

### 13.2. Storage Growth Driven by Event Rate

Suppose 10,000 events/sec at 500 bytes/event average:

~~~text
10,000 × 500 = 5,000,000 bytes/sec

5,000,000 × 86,400 = 432,000,000,000 bytes/day
                   ≈ 432 GB/day (decimal)

30 days ≈ 12.96 TB of logical data
~~~

This excludes replication, indexes, segment overhead, compression, backups, archives, and network bandwidth. Skewed traffic also requires peak and headroom sizing. Long-term replayability adds real storage and operational cost.

### 13.3. Sensitive Data in Event Logs

An event carrying a phone number or street address can replicate across many consumers, indexes, and archives. Best practices:

- Include only truly necessary fields in payloads.
- Use IDs/references instead of duplicating personal data everywhere.
- Enforce tenant isolation, access control, and regional residency.
- Design retention and deletion/anonymization per policy.
- Inventory backups, archives, and projections.
- Never use “append-only” as an excuse to ignore data deletion obligations.

Encrypting an event does not automatically satisfy every data-residency or erasure rule.

## 14. Choosing an Event Storage Model for Your Needs

| Model/tool | When it fits well | What to verify |
|---|---|---|
| Durable partitioned log / broker | Sequential multi-consumer reads, offset replay | Retention, ACKs, ordering, replication |
| Aggregate-stream event store | Event sourcing with expected-version appends | Concurrency, versions, snapshots, cross-stream queries |
| Time-range wide-column store | High-volume events queried by partition and time | Partition key, TTL, compaction, hot keys |
| Event document collection | Flexible payloads and metadata queries | Indexes, write throughput, doc size, transactions |
| CDC from primary DB | Syncing indexes, analytics, caches | Initial snapshot, retention, before/after images |
| Time-series engine | Telemetry/metrics, time-based downsampling | Raw event fidelity and replayability |
| Object storage archive | Long-term storage and batch replay | Manifests, schemas, ordering, retrieval cost |

A system can combine a transactional database, outbox/CDC, broker, read models, and archives:

~~~mermaid
flowchart TD
    API["Transactional API"] --> DB[("Authoritative DB")]
    DB --> OUT["Outbox / CDC"]
    OUT --> LOG["Durable event log"]
    LOG --> P1["Projection worker"]
    LOG --> P2["Analytics worker"]
    LOG --> ARCH[("Long-term archive")]
    P1 --> RM[("NoSQL read model")]
    ARCH --> REBUILD["Batch replay"]
    REBUILD --> RM2[("New read model")]
~~~

In event sourcing, the event store itself can act as the primary state source instead of a state DB. The diagram shows one possible architecture, not a mandate to deploy many products. Every added component introduces schema, security, backup, sync, and on-call overhead.

## 15. Case Study: Orders, Payments, and Revenue Reporting

An e-commerce platform needs to:

- Confirm orders while protecting state invariants.
- Display per-customer order history.
- Record payments and refunds.
- Aggregate daily revenue per tenant.
- Recompute revenue when accounting rules or projectors change.

### 15.1. Business Events

~~~text
OrderCreated(orderId, total, currency)
InventoryReserved(orderId, reservationId)
OrderConfirmed(orderId)
PaymentCaptured(orderId, paymentId, amount, currency)
RefundIssued(orderId, refundId, amount, currency)
OrderCanceled(orderId, reason)
~~~

**OrderConfirmed** does not necessarily mean funds were collected. Financial reporting typically depends on PaymentCaptured and RefundIssued or events verified by accounting rules.

### 15.2. Same History, Multiple Derived Outputs

~~~text
Authoritative source / event stream
          |
          +--> OrdersById
          +--> OrdersByCustomer
          +--> RevenueByDay
          +--> SearchIndex
~~~

If RevenueProjector v1 summed PaymentCaptured while omitting RefundIssued, reports overstated revenue. You can build RevenueByDay_v2 from historical events:

1. Define revenue, refund, and recognition timestamp rules.
2. Build projector v2 supporting both old and new schemas.
3. Replay into a separate v2 table with deduplication and checkpoints.
4. Catch up to live events.
5. Reconcile by date, currency, tenant, and transaction ID.
6. Cut reporting over to v2 after verification passes.

Core rule: **Replaying PaymentCaptured must never call the payment gateway to charge the customer again.** The projector merely interprets already-committed facts.

### 15.3. Which Day's Report Should a Late Refund Affect?

A payment is captured on day 1 and refunded on day 10. Some reports deduct refunds on day 10; others restate revenue on the original sale date. No universal answer exists before business rules are settled. Events must preserve paymentId/refundId, amount, currency, transaction links, and relevant timestamps to support the chosen rule.

### 15.4. Replay Can Impose Heavy Load

If live traffic emits 10,000 events/sec, replaying 100 million events demands substantial time and resources. Writing to the same sink serving live checkout APIs can spike p99 latency or trigger throttling.

Isolate read-model rebuilds, rate-limit replay throughput, track catch-up lag, and cut over only after reconciliation. A logically accurate replay that destabilizes production is still an operational failure.

## 16. Observability and Operating Replays

| Metric group | What to monitor |
|---|---|
| Producer | Events/sec, payload bytes, ACK latency, send errors, retries |
| Broker/log | Partition skew, replica lag, retention horizon, disk usage |
| Consumer | Per-partition lag, committed offsets, throughput, rebalances |
| Correctness | Duplicates, aggregate version gaps, projection mismatches |
| Schema | Decode errors, incompatible events, quarantine/DLQ depth |
| Replay | Job version, scope, throughput, checkpoints, lag behind live |
| Sink | Write p95/p99, conflicts, index errors, reconciliation results |
| Security | Cross-tenant errors, unauthorized access, sensitive fields in logs |

An average consumer lag metric can hide one hot partition or one poison event blocking an aggregate. Preserve traceability by eventId, aggregateId, and correlationId—without turning every unique ID into a metric label that explodes cardinality. Such IDs belong in logs or traces.

### 16.1. Metadata to Persist for Every Replay Job

~~~json
{
  "replayJobId": "replay-20261114-01",
  "source": "OrderEvents",
  "projectorVersion": "revenue-v2.1",
  "target": "RevenueByDay_v2",
  "scope": {"tenantId": "T-10"},
  "processedEvents": 1250000,
  "rejectedEvents": 0,
  "status": "COMPLETED"
}
~~~

Production systems also record per-partition offset ranges, execution duration, reconciliation checksums, quarantined events, and cutover timestamps so every rebuild remains auditable.

## 17. Common Mistakes

### “Having a broker means we can replay all history forever”

Time/size retention, key compaction, or missing archives can truncate history. Know your true replay horizon.

### “Publishing events means we are doing event sourcing”

If a state database remains the primary source and events only notify downstream systems, that is not necessarily event sourcing. Clarifying the source of truth dictates how recovery works.

### “Timestamps guarantee exact ordering”

Clock skew, late arrivals, multiple partitions, and tied timestamps make order ambiguous. Use versions/sequences within the required protection boundary.

### “Offsets uniquely identify events globally”

Offsets are scoped to a partition; use stable eventIds for deduplication and aggregateVersion for business sequencing where needed.

### “Commit offsets early for speed”

If sink writes are not durable yet, restarts skip events. Coordinate checkpoints with durable writes and idempotency.

### “Exactly-once means external APIs run only once”

Guarantees hold only within the engine's supported boundary. Email, payments, shipping, and external services still require idempotency.

### “Replay means re-running the entire handler”

Doing so risks resending emails, double-charging, or issuing duplicate documents. Separate projection rebuilds from live effects.

### “Events are immutable, so no schema migration is needed”

Old events must still be decoded and interpreted properly by new readers. Plan versioning, compatibility, and upcasters where appropriate.

### “Snapshots suffice for all historical reports”

Snapshots capture latest state, not every past transition. Historical reports require retaining the underlying facts.

### “Just rerun the job and the read model will be right”

If bugs remain in logic, bad events are skipped, checkpoints are missing, or replay double-counts, results worsen. Reconcile and cut over cleanly.

### “Append-only exempts us from deleting data”

Privacy laws, retention limits, and data obligations can require erasure/anonymization and replica cleanup. Event designs must comply with those policies.

## 18. Workflow for Choosing an Append-Only Event Model

When designing NoSQL with replay needs, proceed in order:

1. **Define the goal:** is replay needed for consumer recovery, aggregate state, reporting, or audits?
2. **Choose the source of truth:** event store, state database with outbox/CDC, or standalone event system?
3. **Design the event contract:** eventId, aggregateId, sequence, tenant, schemaVersion, and self-contained payload.
4. **Define ordering:** per aggregate, partition, or event time; how gaps/duplicates are detected.
5. **Protect commits:** expected-version appends, transactional outbox, or equivalent atomic writes.
6. **Design consumers:** idempotent processing, safe checkpoints, poison-event handling, and effect isolation.
7. **Define the replay horizon:** retention, archives, snapshots, and supplementary historical sources.
8. **Manage schema evolution:** compatible readers, upcasters, contracts, and versioned logic.
9. **Design operational replay:** rate limiting, catch-up, reconciliation, cutover, and rollback.
10. **Account for sensitive data:** tenant isolation, data residency, access control, and system-wide retention.

A technical decision record might capture:

~~~text
Workload: Rebuild OrdersByCustomer, up to 6 months of history
Source: Orders DB + transactional outbox
Key: (tenantId, orderId)
Ordering: per-Order aggregateVersion
Delivery: at-least-once
Idempotency: eventId + atomic projection update
Replay target: separate versioned read model
External effects during replay: disabled
Retention: 30-day broker + 6-month archive
Schema: versioned events, upcasters for legacy formats
Cutover: catch-up + reconciliation passing thresholds
Observability: offset lag, duplicates, gaps, mismatches
~~~

## 19. Practice Exercises

### Exercise 1 — Moving from State to Events

A ticketing system stores only current Bookings with status CANCELED. Propose domain events to reconstruct state, specifying eventId, bookingId, sequence, and occurredAt, and distinguish the CancelBooking command from the BookingCanceled event. During replay, how do you avoid resending cancellation emails?

### Exercise 2 — Cross-Partition Ordering

A producer sends OrderCreated, OrderConfirmed, and OrderCanceled for the same order into three different partitions using a random key. The consumer receives Canceled, Created, Confirmed. Analyze why offsets do not guarantee ordering and propose a partition key plus aggregateVersion.

### Exercise 3 — Duplicate Revenue

A consumer reads PaymentCaptured at offset 900, adds revenue, and crashes before checkpointing. Design an idempotent projector, state the atomicity requirement for checking eventId and updating totals, and choose a safe checkpointing strategy.

### Exercise 4 — Missing Log History

The broker retains events for 14 days, yet analytics wants to rebuild a report from two years ago. Only the latest order-status snapshot exists. Identify what can be recovered, what lacks sufficient data, and design retention/archiving for future needs.

### Exercise 5 — Multi-Year Event Schemas

OrderCreated v1 had only total; v2 added currency. The system previously supported multiple currencies. Why is defaulting all v1 events to VND wrong? Design an upcaster and a way to flag records that cannot be reconstructed accurately.

### Exercise 6 — Rebuilding Under Live Load

A log holds 100 million historical events, producers emit 10,000 events/sec, and the new projector processes up to 30,000 events/sec. Describe how to replay into table v2, track per-partition checkpoints, catch up to live traffic, reconcile, and switch the API. Note the risks of cutting over too early.

### Exercise 7 — Side Effects During Replay

One consumer builds projections, calls a payment gateway, and sends emails. The team wants to replay one month of events to fix numbers. Separate projector and effect handlers, design idempotency for each effect type, and list safety preconditions before running replay.

### Exercise 8 — Storage Sizing

A system emits 2,500 events/sec averaging 1,200 bytes/event, retained for 90 days with an assumed replication factor of 3. Compute daily logical size, 90-day size, and replicated size before compression, indexes, and backups. Why can this number not be used directly to provision production disk quotas?

---

**Conclusion:** Append-only event data preserves what happened and enables rebuilding state or derived outputs when needed. Yet reliable replay demands **self-contained events, clearly scoped ordering, durable storage, idempotency, safe checkpoints, schema evolution, matched retention, and isolated side effects**. In NoSQL, event log design must align with partition keys, authoritative sources, read models, and operational runbooks. Only when you know **why replay is needed, how far back history remains readable, and how results are verified** does a system truly benefit from this model.
