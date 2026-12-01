# Separating Write and Read Models When Both Sides Have Different Needs

A NoSQL application often starts with a single collection or table shared by both **business data writes** and **UI-facing reads**. This approach is simple and fits many small systems. However, as the product grows, the demands of the two sides can diverge to the point where one model cannot optimize every operation simultaneously.

For example, to confirm an order, the application must verify **valid state, inventory, version, idempotency, and atomic transactions**. Yet to render the "My Orders" page, it needs **filtering by customer, text search, sorting by date, pagination, and fast responses**. Forcing a document structured for write-side business rules to serve every read query can lead to expensive indexes, scatter-gather scans, application-side joins, or oversized partitions.

One option is **separating the write model and the read model**: the write side is responsible for protecting authoritative data (*write model*), while one or more read sides are designed around specific access patterns (*read models/projections*). This approach relates to **CQRS — Command Query Responsibility Segregation**, yet does not require microservices, two databases, or event sourcing.

This lesson belongs to **Database No SQL → Integration and Architecture**. The goal is to understand **when to separate**, **how to structure each side**, **how to synchronize and handle latency**, as well as the **trade-offs in cost, complexity, and data correctness**.

> Overarching principle: **separating write and read models does not mean all read data is allowed to be stale**. Confirming a payment or reserving inventory must still read/write through the authoritative source and uphold invariants. Speed-optimized read models may only be used within their declared freshness and consistency contracts.

## 1. Why One Model Is Often Not Enough for Both Sides

Suppose a retail application has this data:

```json
{
  "tenantId": "T1",
  "orderId": "O-501",
  "customerId": "C-10",
  "storeId": "S-7",
  "status": "PAID",
  "items": [
    {
      "sku": "SKU-42",
      "quantity": 2,
      "unitPriceMinor": 149900
    }
  ],
  "totalMinor": 299800,
  "currency": "VND",
  "version": 18,
  "createdAt": "2026-11-14T08:00:00Z"
}
```

The write side cares about:

- Allowing only valid state transitions: `PENDING → PAID → FULFILLED`.
- Never recording the same payment operation twice.
- Never creating two reservations for the same order.
- Computing totals under consistent rules.
- Checking concurrency via `version`/CAS or transactions.
- Maintaining change history for auditing.
- Ensuring only one authority confirms final state.

The read side cares about:

- Order detail page by `(tenantId, orderId)`.
- Customer order list sorted by `createdAt DESC`.
- Operations view: unfulfilled orders by `storeId`, status, and time.
- Searching product names, tracking codes, and policy-normalized phone numbers.
- Daily revenue totals per branch.
- Order counts by status over a time window.
- Stable pagination and low p99 latency as order volume surges.

There is no reason every read query must use **the same partition key and document shape** as the write path.

## 2. Write Models and Read Models Have Different Responsibilities

| Aspect | Write model | Read model |
| --- | --- | --- |
| Primary goal | Protect invariants and valid commits | Serve queries fast within promised freshness |
| Input | Commands with intent and preconditions | Queries, filters, sorts, pagination |
| Data | Aggregates, state, concurrency metadata | Projections, indexes, summaries, or pre-joined documents |
| Consistency | Per authoritative store contract | Strong or eventual depending on design |
| Format | Optimized for atomic boundaries and write paths | Optimized for access paths; may be denormalized |
| Keys | By identity and invariants | By customer, store, time, search keys |
| Indexes | Minimal—only what writes and key lookups need | Multiple specialized read structures allowed |
| Updates | Commands validated then committed | Updated from source, events, logs, transactions, or recompute |
| Error handling | Explicit `APPLIED/REJECTED/UNKNOWN` outcomes | Lag, missing data, replays, rebuilds, reconciliation |
| Write authority | Only via command authority | Usually updated only by projectors/indexers |

This is a **separation of responsibilities**, not necessarily a physical split. An application can have two classes and two indexes in the same database. Physical separation increases when cost, scaling demands, or semantics require it.

## 3. What CQRS Is and What It Is Not

**CQRS** separates the **command** path (mutating state) from the **query** path (reading state) when their needs diverge.

Conceptual diagram:

```text
                  [Client / API]
                      /     \
                     /       \
               Command      Query
                  |           |
                  v           v
             [Write side]  [Read side]
                  |           ^
                  v           |
          [Authoritative DB]  |
                  |           |
                  +-- events/CDC/outbox --> [Projection]
```

CQRS does **not by default** require:

- Two microservices.
- Two separate engineering teams.
- Two different database engines.
- Event sourcing.
- Kafka or any specific event broker.
- Eventual consistency for every query.
- One read model per endpoint.
- Abandoning transactions in favor of message queues alone.
- Copying all data everywhere.

You can start by **separating commands and queries inside the same codebase** and introduce projections only when a real need arises. What matters is defining **who can modify data** and **which read paths may lag, and by how much**.

## 4. Distinguishing CQRS, Denormalization, Materialized Views, and Event Sourcing

Related concepts that are not synonymous:

**CQRS:** separating read and write responsibilities.

**Denormalization:** duplicating or pre-aggregating data for faster queries, such as storing `customerDisplayName` inside an order summary.

**Materialized view/projection:** a read structure maintained from another data source; it may update synchronously in a transaction or asynchronously.

**Change Data Capture (CDC):** capturing changes from a database/log so consumers know what changed.

**Transactional outbox:** persisting business data and an event record in the same atomic transaction, then publishing asynchronously.

**Event sourcing:** deriving authoritative state from a sequence of domain events under an explicit model, instead of persisting only the current state snapshot.

You can have **CQRS without event sourcing**, and **denormalization without full CQRS**. Do not adopt every architectural pattern merely because one read screen is slow.

## 5. When Should You Consider Separating?

Signs to watch for:

1. Writes must enforce complex invariants, while reads require many filter/sort combinations.
2. A critical query repeatedly scatters/gathers across shards.
3. A screen must manually join multiple collections/tables and suffers high p99 latency.
4. Analytical aggregations continuously scan source data, competing with write transactions for CPU/I/O.
5. The system needs full-text, vector, or geospatial search poorly suited to the authoritative store.
6. Read volume vastly exceeds write volume; read scaling needs independence.
7. Write formats optimize aggregate updates, while UIs need flattened documents.
8. Part of the read workload tolerates a few seconds or minutes of lag.
9. Teams need to evolve query models without altering write-schema invariants.
10. Search indexes need independent rebuilds after mapping or analyzer changes.

Even then, separation must solve a **measured problem or concrete requirement**, not merely make the architecture "look professional."

## 6. When Should You Not Separate?

If the application mainly performs:

```text
GET /entities/{id}
PUT /entities/{id}
```

and the database handles those queries well, a single schema with proper indexes may be the simplest choice.

Consider keeping a single model when:

- Queries are mostly primary-key point lookups.
- Reads and writes share the same consistency and latency SLOs.
- The dataset is small and existing indexes handle the load.
- Immediate consistency matters for nearly every read.
- The team lacks operational capacity for CDC, queues, projections, and reconciliation.
- Copy storage costs or complexity outweigh benefits.
- There is no mechanism to detect silent data gaps in projections.

Splitting reads and writes adds **states and failure modes**. When unnecessary, keeping the design simple makes operations easier and correctness easier to prove.

## 7. Start from an Access Pattern Table, Not Technology

Suppose an order management application handles:

| Operation | Input | Assumed frequency | Required consistency | Suitable path |
| --- | --- | ---: | --- | --- |
| Create order | tenantId, orderId, items | 2,000/s | Authoritative commit | Write model |
| Pay order | orderId, payment operationId | 500/s | No duplicate charges | Write authority + ledger |
| GET order detail | tenantId, orderId | 12,000/s | Read-your-writes in some flows | Source or sufficiently guaranteed view |
| LIST orders by customer | customerId, time cursor | 8,000/s | Up to a few seconds lag | Customer read model |
| LIST pending by store | storeId, status | 3,000/s | Short lag, never confirm wrongly | Store pending projection |
| Search order | keyword, filter | 1,000/s | Near real-time | Search index |
| Daily revenue | tenantId, day | 200/s | Watermarked, lag acceptable | Daily aggregate |
| Confirm stock | sku, quantity | 500/s | Atomic conditional authority | Inventory write model |

Numbers are illustrative only.

From this table, define:

- Which queries require **immediate, authoritative** data?
- Which queries may return a **lagging** projection?
- Which filters undermine the current partition key?
- Can indexes inside the same database solve this first?
- Which projections genuinely justify their existence and upkeep?
- For each projection, who is accountable when data diverges?

## 8. Choose Aggregate Boundaries on the Write Side

The write model should be designed around **invariants and atomicity boundaries**.

Example `Order` aggregate:

```text
Order
    orderId
    tenantId
    customerId
    items
    pricingSnapshot
    paymentStatus
    fulfillmentStatus
    aggregateRevision
    appliedOperations
```

Invariants:

- Status never moves backward arbitrarily.
- Order total matches the pricing snapshot locked at commit time.
- Each command carries a scoped idempotency key.
- An order cannot be confirmed paid twice for the same intent.
- Transitions to fulfilled occur only when business conditions hold.

Depending on the database, an aggregate can be **one document, one item, one partition**, or multiple records in a supported transaction.

Do not cram all of a tenant's data into a single aggregate just to get "one write," because:

- Documents or partitions can grow too large.
- All writes contend on one hot key.
- Concurrency conflicts spike.
- Single transactions process excessive data.
- Different TTL/retention lifecycles get tangled together.

**An aggregate is an invariant boundary**, not an arbitrary bucket to make as large as possible.

## 9. The Read Side Can Have Multiple Parallel Models

A single `OrderPaid` event can update:

```text
orders_by_customer
pending_orders_by_store
daily_revenue
search_orders
customer_summary
```

Each model has different keys:

```text
orders_by_customer:
    PK = (tenantId, customerId, monthBucket)
    SK = (createdAt DESC, orderId)

pending_orders_by_store:
    PK = (tenantId, storeId, status, dayBucket)
    SK = (createdAt, orderId)

daily_revenue:
    PK = (tenantId, storeId, businessDay)
    fields = paidMinor, refundedMinor, orderCount

search_orders:
    documentId = tenantId + orderId
    fields = customerName, keywords, status, createdAt
```

This is a conceptual design; each NoSQL engine has its own key, sort, and indexing rules.

Trade-offs:

- Primary read queries are usually fast.
- Writing one order fans out into multiple projection updates.
- Data is duplicated across stores.
- Different targets lag by different amounts.
- Rebuild and reconciliation procedures are required.
- Deletes and permission changes must reach every store on time.

## 10. Architecture Diagram: One Write Source, Multiple Read Projections

```mermaid
flowchart LR
    API[API Gateway] --> CMD[Command Handler]
    API --> QRY[Query Handler]
    CMD --> WDB[(Authoritative NoSQL)]
    CMD --> EVT[Outbox / CDC]
    EVT --> BUS[(Event Stream)]
    BUS --> P1[Customer Projector]
    BUS --> P2[Store Projector]
    BUS --> P3[Revenue Projector]
    BUS --> P4[Search Projector]
    P1 --> R1[(Customer View)]
    P2 --> R2[(Store View)]
    P3 --> R3[(Daily Aggregates)]
    P4 --> R4[(Search Index)]
    QRY --> R1
    QRY --> R2
    QRY --> R3
    QRY --> R4
    QRY --> WDB
```

The arrow from `Query Handler` to `Authoritative NoSQL` is critical: **some reads still must ask the write source**. Separating models does not forbid querying the source.

## 11. Do Not Confuse a Read Model with a Replica

A **storage database replica** copies data via the engine's replication protocol under its schema and semantics.

A **read model** is a **deliberately transformed** representation built to serve different queries.

For example:

```text
Authoritative order:
    orderId, items, status, revision

Customer projection:
    customerId, orderId, createdAt, totalMinor, status

Revenue projection:
    day, paidMinor, refundMinor, transactionCount
```

A read model is not merely a bit-for-bit copy of the source. Consequently:

- Storage-engine anti-entropy or read repair will not fix a buggy projection.
- Replica lag differs from projector lag.
- Routing reads to a strong replica differs from querying an eventual search index.
- A projection may need **business-logic recomputation**, not just "copy the latest row."

## 12. Three Levels of Architectural Separation

### Level A — Code separation, shared store

```text
CommandService -> Orders collection
QueryService   -> Orders collection + indexes
```

Pros: minimal sync, minimal ops. Fits when the database still handles queries well.

### Level B — Same database, dedicated read tables/collections

```text
CommandService -> orders_by_id
Projector      -> orders_by_customer
QueryService   -> orders_by_customer
```

Can update in the same transaction if the engine supports it within the same atomic boundary; otherwise, use events and reconciliation.

### Level C — Separate data stores or separate services

```text
Command -> MongoDB / DynamoDB / Cassandra
CDC     -> Event bus
Query   -> OpenSearch / Redis / Cassandra read tables
```

Scales and optimizes queries independently, at the cost of network hops, schema evolution, drift, and operating distributed workflows.

**Evolve from the simplest level that meets requirements**, rather than jumping straight to Level C.

## 13. The Authoritative Source Must Be Explicitly Named

Every projection must answer:

```text
Who owns the truth?
Who may write?
Who can derive a view?
What evidence proves commit?
```

For example:

| Data | Source of truth | Projection |
| --- | --- | --- |
| Order lifecycle | Order aggregate | Customer order list, search |
| Inventory reserved | Inventory authority/ledger | Product availability badge |
| Payment result | Payment provider/ledger per contract | Order payment status |
| Customer profile | Profile write store | Display name in order summary |
| Permissions | Authorization authority | Cached claims with TTL/freshness |
| Revenue | Ledger/source transactions | Daily/monthly revenue view |

Never let a query handler write backward from a stale projection into the source as an "auto-fix" without determining the authoritative winner.

## 14. Commands Are Not Arbitrary CRUD Operations

A command expresses **intent**:

```json
{
  "operationId": "pay-O-501-attempt-1",
  "orderId": "O-501",
  "expectedRevision": 17,
  "action": "CAPTURE_PAYMENT",
  "paymentReference": "PAY-781"
}
```

The write handler must:

1. Authenticate identity, tenant, and permissions.
2. Check the idempotency key and payload fingerprint.
3. Load sufficiently fresh state from the authority.
4. Validate preconditions and business invariants.
5. Apply the state transition inside an atomic/transactional scope.
6. Persist events/outbox or the mechanism driving projection updates.
7. Determine the commit result.
8. Return `APPLIED`, `REJECTED`, or `UNKNOWN` backed by real evidence.

Do not blindly let every endpoint accept:

```text
UPDATE any field = client input
```

because that mixes the read side, APIs, and business constraints together and makes auditing difficult.

## 15. Queries Must Never Silently Produce Side Effects

An ideal query handler:

```text
GET customer orders
    -> read projection
    -> paginate
    -> return data + freshness metadata
```

It must not silently:

- Overwrite authoritative order state from a read.
- Trigger a payment.
- Decrement inventory.
- Confirm a booking based on cache.
- Update a read model with unverified non-authoritative results.
- Kick off a new business workflow simply because a projection is missing an entry.

If you want **projection read-repair**, enqueue a controlled job or perform a conditional update tied to a source version—treat it as a governed technical workflow, not hidden business write authority inside a query.

## 16. How Do Changes Move from Write to Read?

Main strategies:

| Approach | Flow | Pros | Cons |
| --- | --- | --- | --- |
| **Same transaction** | Write + projection update atomic | Minimal lag within transaction scope | Larger transactions, coupling, throughput cost |
| **Direct dual-write** | Service writes source then view | Easy to picture | One side commits while the other fails |
| **Transactional outbox** | Source + outbox atomic, consumer updates view | Durable intent to publish | Duplicate delivery and lag |
| **CDC from database log** | Reads source mutation stream | No per-handler publish code | Retention, schema, and ordering semantics |
| **Domain event log** | Domain events as source or emitted from source | Rich business semantics | Complex event schemas and governance |
| **Scheduled reconciliation** | Scans source, compares, repairs view | Catches drift, aids rebuilds | No immediate freshness if used alone |
| **Periodic full refresh** | Recomputes entire view | Simple for small datasets | High I/O, stale windows, poor fit at large scale |

None of these are free. If direct dual-write is ever used, it requires **compensation protocols and idempotency**; otherwise it is a frequent source of mismatches.

## 17. Dual-Write Failure: One Store Succeeds, the Other Fails

Suppose a service executes:

```text
1. UPDATE orders_by_id.status = PAID  -> SUCCESS
2. UPDATE orders_by_customer.status -> TIMEOUT
3. Return 500 to client
```

At step 3:

- The source may already have committed `PAID`.
- The read model may not be updated yet, or may have applied it while the response was lost.
- The client does not know whether the operation succeeded.
- Retrying with a new command could duplicate payment side effects.

**Two consecutive database statements do not form a transaction across two stores.**

A better choice when no distributed atomic transaction exists:

```text
Atomic source commit:
    update authoritative order
    insert outbox event with eventId/revision

Asynchronous projector:
    consume event
    update read view conditionally
    checkpoint after safe application
```

## 18. Transactional Outbox: A Dependable Pattern

```mermaid
sequenceDiagram
    participant C as Client
    participant W as Command Service
    participant D as Write DB
    participant O as Outbox Publisher
    participant B as Event Bus
    participant P as Projector
    participant R as Read DB
    C->>W: Pay order op-42
    W->>D: Transaction: update order + outbox event
    D-->>W: Commit confirmed
    W-->>C: APPLIED
    O->>D: Fetch undispatched outbox
    D-->>O: OrderPaid event e18
    O->>B: Publish e18
    B-->>O: Ack
    B->>P: Deliver e18
    P->>R: Conditional apply revision 18
    R-->>P: Applied or duplicate
    Note over P,R: Projection catches up eventually
```

Notes:

- The outbox publisher may publish **twice** if it receives an ACK and crashes before checkpointing.
- Consumers need idempotency/deduplication.
- The event bus may not guarantee global ordering.
- The outbox can back up when the broker is down.
- Atomic source + outbox only holds if the storage transaction/aggregate protects both.
- A command returning `APPLIED` does not mean the read projection has updated yet.

## 19. CDC: Useful When You Cannot or Prefer Not to Write an Outbox on Every Mutation

Flow:

```text
Write DB mutation/log
     |
     v
CDC connector / change stream
     |
     v
Event processing
     |
     v
Read model
```

CDC can pull from an oplog, write-ahead log sequence, DynamoDB Streams, change feed, or engine-specific stream. CDC records typically reflect **storage-level mutations**, not necessarily complete domain events.

For example:

```json
{
  "entityId": "O-501",
  "operation": "UPDATE",
  "newStatus": "PAID",
  "sourceRevision": 18
}
```

Consumers must know:

- Is this mutation full final state or a single changed field?
- Was it part of a multi-record transaction?
- Does it carry enough old/new values to update all projections?
- Can events duplicate, arrive late, or drop on retention expiry?
- How do source schema changes affect transformers?
- Does enrichment require calling back to the source?

CDC is a **change-transport mechanism**; it does not automatically solve business semantics, ordering, or idempotency.

## 20. Domain Events and Storage Events Are Not the Same

A **domain event**:

```json
{
  "type": "OrderPaid",
  "orderId": "O-501",
  "paymentOperationId": "pay-O-501-1",
  "revision": 18
}
```

expresses a business occurrence.

A **storage event**:

```json
{
  "table": "orders",
  "op": "UPDATE",
  "key": "O-501",
  "fieldsChanged": ["paymentStatus", "updatedAt"]
}
```

expresses a data mutation.

Domain events often work better for financial projections because `OrderPaid` carries clearer semantics than a column update. Still, domain events must be emitted **on the exact commit boundary**; emitting before commit without an outbox/transaction can leak events for rolled-back commands.

Do not confuse an **event log designed as the source of truth** with a log used merely to announce changes.

## 21. Read Model Latency Must Be an Explicit Contract

An asynchronously updated projection may lag:

```text
T0: OrderPaid commits at source.
T0 + 20ms: Outbox publisher reads event.
T0 + 80ms: Broker delivers event.
T0 + 120ms: Projector applies update.
T0 + 150ms: UI reads fresh view.
```

These numbers are illustrative.

If the UI reads at `T0 + 50ms`, it may still see `PENDING`.

You must define:

- **Freshness SLO:** how soon after source commit must the view catch up?
- **Lag metric:** measured in time, sequence, or source revision?
- **Consistency fallback:** if the view is behind, does it read the source?
- **User experience:** show syncing status or falsely report success?
- **Monitoring:** how are lag spikes alerted for critical tenants/keys?
- **Recovery:** when queues fall behind or consumers fail, is backfill/replay ready?

**Never assume "eventual consistency = fast"** without measuring convergence.

## 22. Three Read Patterns After Writes

### Eventual read

```text
POST order -> APPLIED.
GET order list -> may not show immediately.
```

Suitable for dashboards, search, or lists with a freshness contract.

### Read-your-writes

```text
POST order -> sourceRevision=18.
GET order detail -> must see at least revision 18.
```

Achievable via authoritative reads or routing/waiting on a watermark guarantee.

### Strong authoritative read

```text
POST reserve last stock item
    -> transaction/conditional write.

GET confirmed inventory
    -> read via authority per contract.
```

Never rely on an eventual projection to decide whether the last item can still be sold.

## 23. Tokens to Support Read-Your-Writes

Response upon command commit:

```json
{
  "orderId": "O-501",
  "status": "APPLIED",
  "sourceRevision": 18
}
```

Client sends query:

```text
GET /orders/O-501?minRevision=18
```

The query service can:

1. Check whether the projection holds `sourceRevision >= 18` for that entity/generation.
2. If yes, return the projection.
3. If not, wait **within a bounded timeout** or fall back to the authoritative source.
4. If neither succeeds, return an explicit `PENDING`/`NOT_READY` response rather than serving stale data as fresh.

### Do not turn per-entity revisions into a global clock

Revision 18 of order `O-501` cannot be compared directly to revision 18 of `O-502` if each aggregate maintains its own sequence. Queries spanning many orders need per-partition/stream watermarks or compatible snapshot mechanisms, not a single shared number `18`.

## 24. Example Response with Freshness Metadata

```json
{
  "orders": [
    {
      "orderId": "O-501",
      "status": "PAID",
      "sourceRevision": 18
    }
  ],
  "readModel": {
    "name": "orders_by_customer",
    "watermark": "partition-12-offset-9081",
    "lastUpdatedAt": "2026-11-14T08:05:00Z",
    "freshnessMode": "EVENTUAL"
  }
}
```

If the source log spans multiple partitions, a single watermark only applies within that partition. Never advertise whole-view freshness from **one partition's consumer offset**.

`lastUpdatedAt` must distinguish **when the projector processed an event** from **when the source committed**. A projector waking up to process a 30-minute-old event stamps a brand-new `lastUpdatedAt`, yet the data is still stale.

## 25. Read Data Can Be Denormalized Under Control

Write model:

```json
{
  "orderId": "O-501",
  "customerId": "C-10",
  "sku": "SKU-42",
  "quantity": 2,
  "status": "PAID"
}
```

Profile source:

```json
{
  "customerId": "C-10",
  "displayName": "Minh"
}
```

Read projection:

```json
{
  "orderId": "O-501",
  "customerId": "C-10",
  "customerDisplayName": "Minh",
  "sku": "SKU-42",
  "quantity": 2,
  "status": "PAID",
  "createdAt": "2026-11-14T08:00:00Z"
}
```

The UI reads a single document. In exchange, when a profile changes its display name, many order summaries might need updates.

Decisions required:

- Is display name a **point-in-time snapshot when ordered** or always the current name?
- If snapshot, should profile updates leave historical orders untouched?
- If current name, how are older orders backfilled?
- Must PII be masked/erased when a user requests deletion?
- Do access permissions differ between the order source and the projection?

**Denormalization is not merely a technical optimization; it carries data-lifecycle semantics.**

## 26. A Projection Can Combine Multiple Sources

For example, an order page displays:

```text
Order data
Customer display name
Shipment tracking
Payment summary
```

A projector can join multiple streams:

```text
Order events ------+
Customer events ---+--> Enricher --> OrderCard projection
Shipping events ---+
Payment events ----+
```

Risks:

- Each source has its own sequence, with no global total order.
- Payment updates arrive before shipping updates.
- An unavailable source leaves fields missing in the projection.
- Customer deletions fail to propagate.
- The read model may display a combined state that never existed simultaneously across sources.

Define the **screen's consistency level**: is eventual composition acceptable? If a "consistent cross-source snapshot" is required, a different protocol/snapshot or transactional authoritative query may be needed.

## 27. Projections Must Not Arbitrarily Invent New Invariants

Suppose from `OrderPaid` a projector computes:

```text
dailyRevenue += order.totalMinor
```

Events can be redelivered. Without deduplication, revenue gets added twice.

A sound design tracks:

```text
eventId = e-18
aggregateRevision = 18
orderId = O-501
```

and checks atomically:

```text
if eventId already processed:
    do nothing

else:
    apply revenue delta
    record eventId applied
    commit atomically
```

If incrementing the aggregate and inserting the marker happen non-atomically across two places, the projector can still crash in between.

Another option: maintain **per-order contribution state** and aggregate from contributions, or recompute periodically to avoid irreversible double-counting on duplicate events.

## 28. Computed Projections Differ from Snapshot-Only Projections

**Snapshot/upsert projection:**

```text
order O-501 -> status PAID, revision 18
```

Can apply a newer-version event if the payload holds **complete state**, per contract.

**Delta projection:**

```text
revenue += 299800
```

Depends on each event taking effect **exactly once**, or having deduplication/compensation.

A common bug: using the same `if incomingRevision > currentRevision` check to handle deltas when gaps occur.

For example:

```text
revision 10: +100
revision 11: +200 (lost)
revision 12: +300
```

Applying rev12 while skipping rev11 leaves the total short by 200. You need **gap detection/replay** or an aggregate design that can recompute.

## 29. Projector Idempotency

On most platforms, a projector receives messages at least once:

```text
Broker delivers e18.
Projector writes view.
Projector crashes before ACK.
Broker redelivers e18.
```

A proper design permits replays without producing:

- Duplicate order cards.
- Double-counted revenue.
- Emails sent twice.
- Stale events overwriting newer state.
- Resurrected deletes.

Techniques include:

- Unique event IDs persisted atomically with the mutation.
- Aggregate revisions and conditional upserts.
- Per-entity sequences/checkpoints.
- Dedup inboxes.
- State recomputation from the source with idempotent replacement.
- Business key uniqueness.

**At-least-once delivery + idempotent apply** is the pragmatic choice for most systems. Do not claim end-to-end exactly-once merely because a broker provides a scoped feature.

## 30. Handling Out-of-Order Events

A stream:

```text
O-501 revision 17: PENDING
O-501 revision 18: PAID
O-501 revision 19: FULFILLED
```

The consumer might observe:

```text
rev19 arrives before rev18
```

If the event carries a **full snapshot**, rev19 can be applied and rev18 ignored if domain/projection semantics allow.

If events carry **deltas** such as:

```text
rev18: totalPaid += 299800
rev19: shipmentCount += 1
```

skipping rev18 corrupts the view permanently.

You must:

1. Identify per-key/partition ordering guarantees.
2. Distinguish state snapshots from deltas.
3. Include explicit sequences and generations.
4. Detect gaps when every intermediate event is required.
5. Replay from checkpoints or recompute when gaps appear.
6. Set bounded TTLs on out-of-order buffers.
7. Never hold unbounded resources waiting forever for a lost event.

## 31. A Java Projector Using Conditional Revisions

Illustrative interface-based Java pseudocode:

```java
public record OrderPaidEvent(
        String tenantId,
        String orderId,
        long generation,
        long revision,
        long totalMinor,
        String currency,
        String eventId
) {}

public interface CustomerOrderView {
    ApplyResult replaceIfNewer(
            String tenantId,
            String orderId,
            long generation,
            long revision,
            OrderCard card);
}

public final class CustomerOrderProjector {
    private final CustomerOrderView view;

    public CustomerOrderProjector(CustomerOrderView view) {
        this.view = view;
    }

    public ApplyResult onOrderPaid(OrderPaidEvent event) {
        OrderCard newCard = new OrderCard(
            event.orderId(),
            "PAID",
            event.totalMinor(),
            event.currency()
        );

        // Repository must perform atomic compare-and-write.
        return view.replaceIfNewer(
            event.tenantId(),
            event.orderId(),
            event.generation(),
            event.revision(),
            newCard
        );
    }
}
```

This is illustrative pseudocode; `ApplyResult` and `OrderCard` must be defined and the persistence adapter must guarantee **atomicity**. Never write `GET revision` followed by an unconditional `PUT`, as concurrent consumers can overwrite out of order.

### When should you not use this pattern?

If `OrderPaidEvent` carries only a delta to add into a multi-order total, you cannot simply call `replaceIfNewer` and skip missing revisions. You need deduplication and an appropriate aggregation protocol.

## 32. Java Command Handler Focused on Invariants

Illustrative pseudocode:

```java
public record PayOrderCommand(
        String tenantId,
        String orderId,
        String operationId,
        long expectedRevision,
        String paymentReference
) {}

public final class PayOrderHandler {
    private final OrderRepository orders;
    private final UnitOfWork unitOfWork;

    public CommandResult handle(PayOrderCommand cmd) {
        return unitOfWork.transaction(() -> {
            Order order = orders.loadAuthoritative(
                cmd.tenantId(), cmd.orderId()
            );

            if (order.hasApplied(cmd.operationId())) {
                return order.savedResult(cmd.operationId());
            }

            if (order.revision() != cmd.expectedRevision()) {
                return CommandResult.versionConflict();
            }

            order.applyPaymentConfirmation(
                cmd.operationId(),
                cmd.paymentReference()
            );

            // Save order state and outbox atomically when supported.
            orders.saveWithOutbox(
                order,
                order.toPendingEvents()
            );

            return CommandResult.applied(order.revision());
        });
    }
}
```

This snippet is **not runnable directly**, as `OrderRepository`, `Order`, `UnitOfWork`, and related types are unimplemented. Critically, **never return `APPLIED` to the client until the commit is confirmed**; if transaction commit ends with an unknown outcome, the handler must follow the driver's commit-resolution protocol and retain `operationId` for lookup.

## 33. Organizing Modules in Java

```text
orders/
    command/
        CreateOrderCommand.java
        PayOrderCommand.java
        OrderCommandHandler.java
        OrderAggregate.java
        OrderRepository.java

    events/
        OrderCreated.java
        OrderPaid.java
        OrderCancelled.java
        OutboxPublisher.java

    projection/
        CustomerOrderProjector.java
        StorePendingProjector.java
        RevenueProjector.java
        ProjectorCheckpoint.java

    query/
        OrderQueries.java
        CustomerOrderQueryService.java
        StorePendingQueryService.java
        SearchQueryService.java

    infrastructure/
        MongoOrderRepository.java
        DynamoCustomerViewRepository.java
        EventBusAdapter.java
```

One codebase can hold both command and query sides. Package boundaries keep responsibilities clear and stop query services from directly mutating source aggregates.

**Do not create a new microservice merely because you have `command` and `query` packages.** Split deployments or processes only when isolation, scale, or ownership truly requires it.

## 34. MongoDB: Separate Write Collection and Read Collection

Example write collection:

```javascript
db.orders.insertOne({
  tenantId: "T1",
  orderId: "O-501",
  customerId: "C-10",
  status: "PENDING",
  totalMinor: 299800,
  version: 1,
  createdAt: new Date("2026-11-14T08:00:00Z")
});
```

A conditional update:

```javascript
db.orders.updateOne(
  {
    tenantId: "T1",
    orderId: "O-501",
    version: 1,
    status: "PENDING"
  },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
);
```

If `matchedCount = 0`, the command must handle conflict/not-found rather than blindly retrying.

Read collection:

```javascript
db.orders_by_customer.find({
  tenantId: "T1",
  customerId: "C-10"
})
.sort({
  createdAt: -1,
  orderId: -1
})
.limit(20);
```

Suitable index per sharding and query rules:

```javascript
db.orders_by_customer.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  orderId: -1
});
```

### Things to verify

- Write path uses conditional updates and transactions when required.
- Read collection is never used as the source for business confirmations.
- Queries on sharded collections target the right shard.
- Stable cursor pagination is used instead of large `skip` offsets.
- How projections update from change streams or outbox.
- Whether unique/index semantics change under the shard key.
- Whether deletes and TTLs propagate via CDC.
- Whether a rebuild path exists for the read collection.

MongoDB supports aggregation and materialized view patterns; specific consistency levels and update mechanisms must match the version, topology, and workload.

## 35. DynamoDB: Multiple Tables per Access Pattern

A source design:

```text
OrdersById
    PK = TENANT#T1#ORDER#O-501
    attributes = status, version, totals, items
```

Read table:

```text
OrdersByCustomer
    PK = TENANT#T1#CUSTOMER#C-10
    SK = CREATED#2026-11-14T08:00:00Z#ORDER#O-501
    attributes = orderId, status, totalMinor
```

Query:

```text
PK = TENANT#T1#CUSTOMER#C-10
ScanIndexForward = false
Limit = 20
```

Benefit: reading customer order lists matches the key design without full-table scans.

However:

- DynamoDB base table primary keys cannot be changed in place.
- A GSI might serve an access pattern without needing a separate read table yet.
- GSIs update under service semantics and are eventually consistent.
- Secondary tables fed via Streams/consumers can lag or miss events.
- A very large tenant/customer can create a hot partition key, requiring time/hash bucketing.
- Query pagination must use `LastEvaluatedKey` cursors properly.
- For strong reads, verify the exact API/table/index capability: never assume a GSI provides strong reads like a base table.

When atomic transactions across items are needed, check the transaction API's scope and conditional expressions. Updating a read table via Streams/consumers is an **asynchronous workflow** requiring idempotency and reconciliation, not a same-table atomic update.

## 36. Cassandra/ScyllaDB: Tables Shaped for Query Paths

In wide-column NoSQL, data models are usually designed **query-first**:

```sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id text,
    customer_id text,
    status text,
    total_minor bigint,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Read table:

```sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id text,
    status text,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC, order_id ASC
);
```

Query:

```sql
SELECT order_id, status, total_minor, created_at
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT 20;
```

Goal: query a customer's list within one bucket without scanning arbitrary partitions.

### Risks

- Updating `orders_by_id` and `orders_by_customer_month` is **not automatically a serializable cross-partition transaction**.
- CQL batches have their own semantics—not a magic substitute for distributed transactions.
- A status transition must update or remove entries in relevant read tables.
- Querying across multiple month buckets requires merging and pagination.
- TTLs/tombstones, large partitions, and repairs must be accounted for.
- LWT/CAS on the source aggregate may be necessary to protect invariants.
- Projections require an event source and replay path; do not assume storage anti-entropy repairs cross-schema tables.

For ScyllaDB, CQL and storage/scheduling details differ from Cassandra; consult version-specific docs when configuring concurrency, repairs, and view mechanisms.

## 37. Redis: Cache, Read-Through, or Projection

A view:

```text
customer:T1:C-10:recent-orders
```

can be kept in Redis to lower latency on hot GETs.

Patterns:

**Cache-aside:**

```text
GET from Redis
    -> miss
    -> fetch authoritative/read DB
    -> populate cache with TTL
```

**Write-through:**

```text
Write authority
    -> update cache per workflow
```

**Event-driven read projection:**

```text
OrderPaid event
    -> update Redis sorted set/hash
```

Trade-offs:

- Cache misses and stampedes.
- Stale entries after updates or deletes.
- TTLs expire data without fixing the source.
- Key naming/hash slots and hot keys.
- Redis replication, persistence, and failover semantics.
- For some workflows, caches are **non-authoritative optimizations**.

**Never use a stale Redis cache to confirm payments, deduct inventory, or grant permissions** when business contracts demand strong authority.

## 38. Search Engines Are Specialized Read Models

Search queries often need:

- Full-text relevance.
- Fuzzy matching.
- Facets and filters.
- Geospatial or vector retrieval.
- Sorting by score/date.
- Aggregations across many documents.

A transactional NoSQL source may be ill-suited for these workloads. Syncing into Elasticsearch/OpenSearch can make sense:

```text
MongoDB/DynamoDB/Cassandra source
     |
     v
Outbox/CDC
     |
     v
Search indexer
     |
     v
OpenSearch/Elasticsearch
     |
     v
Search API
```

Yet a search index brings:

- Refresh visibility delays.
- Mapping evolution.
- Reindexing and alias cutovers.
- Duplicate or missing documents on consumer errors.
- Delete handling.
- Replay ordering and version guards.
- Authorization filters and tenant isolation.

A search index is a **query projection**, not an authoritative database for payments, orders, or inventory.

## 39. Transactional Read Models Need Not Always Be Eventual

In some cases, writes and reads are maintained **synchronously** inside a supported transaction:

```text
Atomic transaction:
    update order aggregate
    update order summary
    update unique business guard
```

Benefit: the read summary reflects the transaction immediately upon commit within the database contract.

Drawbacks:

- Longer transactions with more participants.
- Write amplification.
- Contention, locks, and higher cost.
- Tight coupling between commands and multiple views.
- Changing one read model can impact write availability.

Consider synchronous updates only for **a very small set of critical projections** needing strong consistency, while dashboards and search update asynchronously.

If the system lacks atomicity across those related records, never call two sequential writes a "transactional read model."

## 40. Each Projection Can Have a Different Freshness Target

| Read model | Example freshness target | If behind |
| --- | --- | --- |
| Order detail | Read-your-writes after command | Read source or bounded wait |
| Customer order list | A few seconds | Show syncing indicator |
| Store operations queue | Short lag, alerted | Fall back or block confirmation actions |
| Search index | Seconds to minutes | Return freshness label if needed |
| Daily revenue | By watermark or batch schedule | Show latest completed cutoff |
| Inventory availability badge | Bounded staleness | Checkout still checks authority |
| Access control | Fresh enough for risk policy | Never use stale cache to grant revoked access |

Thresholds are illustrative; SLOs must come from risk and product requirements.

Avoid a global boolean mindset:

```text
ALL_READ_MODELS_ARE_EVENTUAL
```

because query correctness depends on how the result is used.

## 41. How to Avoid the "Already Paid, Yet List Still Says PENDING" UI

A flow:

```text
POST /orders/O-501/pay
    -> APPLIED, revision 18.

GET /customers/C-10/orders
    -> projection is still at revision 17.
```

Options:

1. **Optimistic UI:** update that portion of the screen using the verified receipt while waiting for the projection.
2. **Min-revision query:** if the projection lacks rev18, return `NOT_READY` or read the source.
3. **Source-backed order detail:** after payment, order detail reads the authority while the list stays eventual.
4. **Status indicator:** "List is syncing."
5. **Push/WebSocket:** projector emits a notification when the view catches up, backed by reconnect/replay policies.

Do not:

- Show `PAID` while the command outcome is still `UNKNOWN`.
- Write directly to the source from optimistic UI state.
- Assume the projection updated just because the command returned HTTP 200.
- Hide an order from the UI simply because an eventual view has not caught up yet.

## 42. Backfilling When Creating a New Read Model

When adding `orders_by_customer` to a system with tens of millions of existing orders, listening only to today's events misses historical data.

You need:

```text
Source snapshot/backfill
    +
Changes occurring during backfill
    =
Complete target data up to cutover point
```

A workflow:

1. Create the new read model and schema/indexes.
2. Establish a compatible snapshot/CDC watermark.
3. Ensure change-log retention covers the backfill window.
4. Scan historical data with checkpoints per range/tenant.
5. Load the target using **idempotent** operations.
6. Replay events from the appropriate checkpoint.
7. Prevent stale snapshots from overwriting newer events.
8. Monitor lag until caught up.
9. Compare keys, versions, hashes, and key queries.
10. Cut over query traffic per protocol.
11. Monitor and retire the old view only with sufficient evidence.

If the source lacks a global snapshot, use a verified capture/replay algorithm rather than treating a multi-hour scan as an atomic snapshot.

## 43. Race Between Backfill and Live Events

Suppose:

```text
T0: Backfill reads O-501 revision 17.
T1: Event revision 18 = PAID reaches projector.
T2: Projector writes PAID revision 18 to target.
T3: Backfill writes snapshot PENDING revision 17.
```

If backfill uses a blind upsert, the target **moves backward**.

Solution:

```text
Apply snapshot revision 17
    only if target generation/revision is older.

Apply event revision 18
    only if it is newer and transition valid.
```

Compare-and-write mutations must be **atomic** at the target; reading the version and writing unconditionally still races.

If events carry only deltas, you also need all intermediate events and gap detection.

## 44. CDC Retention Bounds the Rebuild Window

Suppose:

```text
Backfill duration:    30 hours.
CDC retention:        24 hours.
```

If the system waits until backfill finishes before replaying without capturing the stream from the start, changes from the first 6 hours may already be gone.

Options:

- Increase retention prior to migration if the product supports it.
- Capture CDC concurrently into a dedicated durable log.
- Shorten backfill duration by scaling capacity while protecting foreground SLOs.
- Split backfill into ranges with proper checkpoints.
- Use snapshot/stream APIs supporting consistent bootstrap.
- If an unrecoverable stream gap occurs, **rebuild from a fresh watermark** or run a safe reconciliation algorithm instead of pretending continuity.

**Do not cut over solely because row counts match** if the change stream lacks proof of full coverage across the window.

## 45. Deletes and TTLs Must Propagate Accurately

A document is deleted:

```text
Source:
    DELETE order O-501, revision 19.

Read models:
    orders_by_customer
    store_pending
    search_index
    daily_revenue
```

Each store requires tailored behavior:

- Customer list: remove card or show deleted status per policy.
- Store pending: remove entry from pending set.
- Search: delete document from index.
- Revenue: **do not automatically subtract revenue** unless a real business refund/adjustment occurred.
- Audit: may need to retain records under legal/retention rules.
- Cache: invalidate/version-gate.

A storage-level `DELETE` event lacks enough context to decide whether revenue should be reversed. Distinguish **deleting a representation** from **reversing an economic event**.

### Tombstones and late replays

If search deleted `O-501` and an older event (revision 18) arrives late:

```text
rev19: deleted
rev18: paid snapshot
```

the document must not be resurrected. Keep generation/revision/deletion markers long enough at the target to reject older events.

## 46. Schema Evolution: Write-Schema Changes Must Not Break All Projectors

Example source before:

```json
{
  "totalMinor": 299800
}
```

After change:

```json
{
  "pricing": {
    "grandTotalMinor": 299800,
    "currency": "VND"
  }
}
```

An old consumer expecting `totalMinor` might write `amount=0` or crash.

Required practices:

- Event schema versions.
- Backward/forward compatibility across deployment windows.
- Upcasters/transformers when reading multi-version histories.
- Tests covering old and new event payloads.
- Safe rollout ordering for producers and consumers.
- Dead-letter handling for unparseable events.
- Read-model rebuilds if an old mapper already wrote bad values.
- Auditing and access control for new fields.

Never let a consumer silently default a missing required monetary field to `0`; that corrupts data correctness.

## 47. Event Schema Version Differs from Aggregate Revision

A message may carry:

```json
{
  "eventSchemaVersion": 2,
  "aggregateRevision": 18,
  "eventId": "e18",
  "type": "OrderPaid"
}
```

These three fields serve distinct roles:

- `eventSchemaVersion`: did the payload format/meaning change?
- `aggregateRevision`: did the business sequence of the entity advance?
- `eventId`: message/event identity for deduplication and tracing.

Never use `eventSchemaVersion=2` to decide whether state is newer than `aggregateRevision=18`. Never use random `eventId` values for ordering without a contract.

## 48. Pagination and Ordering in Read Models

A list UI typically needs:

```text
customerId=C-10
ORDER BY createdAt DESC, orderId DESC
LIMIT 20
```

At scale, `offset=100000` forces scanning and discarding huge numbers of rows. Prefer **cursor/keyset pagination** aligned with the read model's physical key.

Example cursor:

```json
{
  "lastCreatedAt": "2026-11-14T08:00:00Z",
  "lastOrderId": "O-501"
}
```

Keep in mind:

- Sort keys must be deterministic, with a tie-breaker.
- Eventual updates can make items appear or disappear between pages.
- Mutating a sort field can cause an item to repeat or be skipped.
- A snapshot/watermark may be needed if duplicate-free paging within a session is required.
- Avoid exposing unnecessary PII inside cursors; encrypt/sign cursors if clients must not tamper with them.

Design read models starting from **filter + sort + page semantics**, not merely display columns.

## 49. Aggregations Must Be Based on the Right Business Events

For example:

```text
Revenue daily:
    paidMinor
    refundedMinor
    netMinor = paidMinor - refundedMinor
```

If a projector simply adds revenue whenever `Order.status=PAID` and encounters multiple updates carrying `status=PAID`, it easily double-counts.

A sound approach:

- Record **unique payment operations / ledger entries**.
- Deduplicate by `eventId`/`chargeId`.
- Apply aggregation once.
- Separate captures, refunds, and chargebacks as distinct business events.
- Recompute periodically from the source ledger to detect drift.
- Record watermarks of processed intervals.
- Never treat deleting an order card as a "refund."

For revenue reporting, consistency and auditability usually matter far more than updating a summary table in 10 ms.

## 50. Data Freshness Cannot Be Measured by Timestamp Alone

A projection reports:

```text
lastUpdatedAt = now()
```

yet it is processing events that are 30 minutes behind because the consumer just restarted. That timestamp **does not prove the view is fresh**.

More useful metrics:

```text
source_event_commit_time
event_broker_publish_time
projector_processed_time
applied_source_offset
source_high_watermark
oldest_unprocessed_event_age
per_entity_revision
```

Depending on the product, measure:

\[
\mathrm{lag}_{time} =
t_{\mathrm{now}} - t_{\mathrm{oldestUnprocessedSourceEvent}}
\]

or the offset gap between head and checkpoint.

Distinguish **worst-case guaranteed freshness** from **average observed lag**. A few partitions may trail by hours even while the cluster average looks like a few seconds.

## 51. Multi-Partition Stream Problem

An event bus has:

```text
Partition P0: offset 1000 applied.
Partition P1: offset  800 applied.
Partition P2: offset 1200 applied.
```

Offsets from different partitions **have no shared total ordering**. You cannot take `max(1200)` and declare the entire view caught up.

You need vector checkpoints, meaningful source watermarks, or explicitly defined aggregate watermarks. For multi-entity business summaries, record metadata such as:

```text
readyThroughBusinessDate
sourceTransactionWindow
allPartitionsReachedBarrier
```

depending on the protocol.

A financial dashboard should state "data complete as of X" using coverage evidence across all relevant scopes, not a single flattering offset number.

## 52. Reconciliation: Read Models Also Need Periodic Audits

Even when consumers report zero errors, failures can occur:

- Events skipped due to bugs.
- Consumer checkpointed before target commit.
- Target write succeeded before worker crash, then event replayed twice.
- Schema mapping errors.
- Lost delete events.
- Delayed enrichment fields.
- Concurrent backfill overwriting newer events.
- Stream retention exceeded.
- Read model retaining stale rows due to mismatched TTLs.

A reconciliation workflow:

1. Choose a valid snapshot/comparison watermark.
2. Compare source and target key sets.
3. Compare revisions, generations, and tombstones.
4. Compare canonical hashes across meaningful business fields.
5. For aggregates, recompute from source events/ledgers.
6. Isolate mismatches by tenant/bucket.
7. Repair using conditional versioned updates.
8. Audit and verify after repair.
9. Track mismatch counts, ages, and trends.

**Equal row counts do not prove two datasets match.**

## 53. Projection Failure Model and Mitigations

| Situation | Symptom | Appropriate response |
| --- | --- | --- |
| Broker temporarily down | Projection lag climbs | Wait/replay, alert on freshness |
| Projector crashes | Consumer stops advancing checkpoint | Restart/idempotent replay |
| Duplicate event | Same record processed again | Deduplicate, conditional apply |
| Out-of-order event | Status regresses | Revision/generation guards, gap detection |
| Missing event | Wrong or missing key/view | Reconcile from source, rebuild |
| Mapping bug | Fields wrong across records | Fix transformer, rebuild/versioned projection |
| Missing delete | Deleted items still appear | Tombstones/replay/delete reconciliation |
| Stale backfill overwrite | View revision regresses | Atomic `replaceIfNewer` |
| Source unavailable | Authoritative query fallback fails | Return degraded/not-ready per contract |
| Search refresh lag | Document missing briefly from search | Measure refresh visibility; do not assume source failed |
| Redis eviction | Cache misses spike | Refill with bounded concurrency; authority stays intact |
| Incompatible schema | Poison event, dead-lettered | Versioned consumer, replay after fix |

## 54. Circuit Breakers and Fallbacks on the Read Path

When a read model fails, the query service can:

- Read the authoritative source if query shape/scope permits and capacity allows.
- Serve bounded-age stale cache for APIs that permit it.
- Return `503/NOT_READY` for queries that cannot be answered safely.
- Degrade features: temporarily disable search/facets while still serving GET order by ID.
- Never run full scans on the source for every request if doing so overloads the write DB.

For example:

```text
Search index down:
    GET order by ID -> still served from authority.
    Full-text search -> unavailable/degraded.

Customer list projection down:
    May serve bounded stale cache.
    Do not full-scan all orders on source at 20,000 RPS.
```

**An independent read side should isolate failures**, not turn a projection outage into a query storm against the write authority.

## 55. The Query Side Must Never Bypass Authorization

Read projections often denormalize data from multiple sources and may live inside a shared multi-tenant search index.

Requirements:

- `tenantId` is enforced in query/index isolation per policy.
- Authorization is verified against trusted caller identity.
- Never rely solely on a client-supplied filter that a caller could omit.
- Revoked permissions must have timely refresh/invalidation.
- Sensitive fields are masked or omitted from search.
- Queries accessing sensitive data are audited.
- Encryption and retention policies cover all copies.
- Deletion requests propagate to caches, search, and analytics per policy.

A lightning-fast projection that **returns another tenant's orders** is a severe breach. Data-security constraints are never relaxed just because source and query models are separated.

## 56. Privacy and Data Lifecycle Multiplied

With multiple read models:

```text
Authoritative profile
    -> Orders view
    -> Search index
    -> Analytics table
    -> Redis cache
    -> Export snapshot
```

A deletion/anonymization request must determine:

- Which stores contain PII?
- Which read models must be erased immediately or within a deadline?
- Could late tombstone/delete events miss targets?
- What are backup and archival retention rules?
- Are there legal holds or minimum statutory retention rules?
- Who verifies no deleted data remains queryable?
- Could rebuilding from an old snapshot **resurrect** erased data?

**Separating reads and writes expands the data footprint.** Not only must business writes be accurate, projection lifecycles must be compliant too.

## 57. Read Tables Can Deploy via Blue/Green

When a new query mapping is complex:

```text
orders_by_customer_v1: currently serving UI.
orders_by_customer_v2: currently backfilling.
```

Rollout steps:

1. Create v2 with new keys, indexes, and schema.
2. Start capturing CDC/outbox from the required watermark.
3. Backfill all valid historical records.
4. Replay changes and wait for catch-up.
5. Shadow-query v1/v2 to compare keys, ordering, and content.
6. Evaluate query latency and freshness.
7. Cut over the query alias/router.
8. Monitor errors and mismatches.
9. Retain v1 during a rollback window if feasible.
10. Retire v1 per retention and permission policies.

**Rolling back a query router** is usually easier than rolling back write authority, yet verify whether v1 kept consuming events after cutover; if v1 stopped updating, rolling back will serve stale data.

## 58. A Read Model Must Not Create a New Hot Key

Example aggregate:

```text
daily_revenue[2026-11-14]
```

Every order of the day increments a single item. Even if source order writes spread evenly across shards, this read projection becomes a **hot counter**.

Mitigations to consider:

- Aggregate by `(tenantId, storeId, day, bucket)`.
- Persist per-order contributions and reduce periodically.
- Use stream processing partitioned by an appropriate key.
- Bounded micro-batching.
- Sharded time windows.
- Single writer per logical aggregate if invariants demand it.
- Engine-supported counter/aggregation primitives with clear semantics.

Splitting counters forces queries to sum buckets and requires reconciliation. **Optimizing the write side must not introduce a new bottleneck in the projector.**

## 59. Measuring Write Amplification Cost

One order written once at the authority triggers:

```text
1 authoritative write
1 outbox write
1 customer projection update
1 store projection update
1 search index update
1 daily aggregate update
1 cache invalidation
```

Conceptually:

\[
A_{\mathrm{write}} =
\frac{\text{Total physical mutations serving one command}}
{\text{Number of valid commands}}
\]

This is an illustrative model; mutations across different engines do not share identical costs.

Measure:

- Write QPS per store.
- Storage bytes per projection.
- Index update cost.
- Broker traffic and event payload sizes.
- CPU/I/O for transforms and enrichment.
- Cross-region network traffic.
- Rebuild costs.
- Duplicate writes from retries/redeliveries.
- Operational and monitoring overhead.

**Adding a projection adds synchronization obligations and resource spend**, not merely another table.

## 60. Balancing Write Latency vs. Read Latency

When updating every view inside the command transaction:

```text
Command latency
    = write source + update views + transaction overhead.
```

When using outbox/CDC:

```text
Command latency
    ≈ source commit + durable event intent.

Query freshness lag
    ≈ publish delay + broker delay + projector delay + visibility delay.
```

This is a conceptual breakdown excluding topology specifics and retries.

Async separation lowers write p99, yet increases read complexity:

- UIs may not see the new record yet.
- Operations dashboards lag.
- Consumer lag can spread.
- Retries, checkpoints, and reconciliation are needed.
- Extra storage and network costs apply.

The choice depends on **write p99 SLOs, read freshness SLOs, and invariants**—not a dogma that "every projection must be async."

## 61. When Must Data Be Synchronized Before Command ACK?

A request:

```text
POST /orders/O-501/confirm
```

If confirmation succeeds only once an **inventory reservation** commits, that check belongs to the **command workflow/authority**. You cannot return `CONFIRMED` solely because a read projection showed `available=1`.

Conversely, `orders_by_customer` lagging slightly need not block the command ACK if the API promises:

```text
Order committed at the authoritative source.
Customer list updates within the freshness SLO.
```

Classify each effect:

| Effect | Must complete before business ACK? |
| --- | --- |
| Validate command invariants | Yes |
| Commit authoritative state | Yes |
| Persist durable view-update intent if contract requires | Yes, per protocol |
| Search index refreshed | Usually no |
| Analytics aggregate computed | Usually no |
| Confirmation email sent | Depends on contract; usually separate workflow |
| Payment provider charged | If ACK promises "paid," proof is required |
| Customer list displays record | Depends on read-your-writes contract |

## 62. When the Command Commits but the Projector Fails

Timeline:

```text
T0: Source order version 18 = PAID commits.
T1: Outbox event e18 is written.
T2: Publisher sends e18.
T3: Projector hits a schema error.
T4: Read model remains at version 17.
```

Do not roll back a paid order just because a UI projection failed. This is a **read-model synchronization incident**.

Response:

1. Keep the source `APPLIED`.
2. Alert on projection lag / poison event.
3. Route the event to retry/dead-letter with auditability.
4. Fix the consumer schema/mapper.
5. Replay `e18` idempotently.
6. Reconcile the target.
7. Never overwrite source payment state back to `PENDING` from an outdated view.

Critical queries may fall back to the source to avoid misleading users, guarded by rate limits and freshness policies.

## 63. When a Projection Observes an Impossible State

For example:

```text
Order source revision 18 = PAID.
Search projection revision 19 = CANCELLED.
```

Possible causes:

- Search received a newer event while the source read hit a stale follower.
- Events carry different generations.
- Mapping bug.
- Something modified the projection outside the projector.
- A valid domain transition unknown to the inspecting service.
- Source underwent protocol recovery requiring reconciliation.

Never blindly pick "whichever has the latest timestamp." Instead:

- Verify source authority and read consistency mode.
- Compare `(entityId, generation, revision)`.
- Look up operation/event receipts.
- Inspect stream checkpoints.
- Validate transitions against domain rules.
- If evidence conflicts, open an incident and block blind overwrites.

## 64. Rebuildability Must Be Designed In from Day One

Projections can suffer total corruption from:

- Schema transformation bugs.
- Bad search index mappings.
- Corrupted caches.
- Consumer upgrades dropping fields.
- Lost segments of an event stream.
- Misrouted tenants.
- Changed shard keys.
- Unapplied delete events.
- Double-counted sums from duplicates.

Saying only:

```text
Run consumer again.
```

is not enough when event history may no longer exist.

Determine up front:

- Can the view be rebuilt from **source state**?
- If the view depends on historical events, does the source retain sufficient **events/ledgers**?
- Do snapshots/backfills align cleanly with stream checkpoints?
- Are versioned transformers/backfill tools available?
- Can rebuilds throttle load and resume by range?
- Can read aliases/routes roll back?
- How is correctness of deletes, TTLs, and permissions proven?

**Rebuildability is an architectural property of a read model**, not an afterthought bolted on during an outage.

## 65. Runbook When Projection Lag Spikes

**Step 1 — Confirm the situation.**

- Is lag measured in time or offsets?
- One partition/tenant or cluster-wide?
- Did source write throughput burst?
- Is there a poison event or schema incompatibility?
- Is the target throttling on IOPS/CPU?
- Is broker retention still sufficient?

**Step 2 — Protect correctness.**

- Never serve stale read models as authoritative.
- Use rate-limited source fallbacks for sensitive queries if needed.
- Avoid unbounded event retries.
- Ensure duplicate events do not double-count.
- If approaching retention expiry, prioritize preserving the stream or initiating a backfill plan.

**Step 3 — Recover.**

- Shed load or scale workers within real capacity limits.
- Fix transformers and replay from a trustworthy checkpoint.
- On gaps, run an appropriate snapshot/rebuild.
- Verify watermarks, keys, revisions, and content.
- Declare recovery only once freshness and correctness meet contracts.

**Step 4 — Postmortem.**

- Why did lag grow?
- Did a new index or partition become a hot key?
- Was a queue offset committed before target write completion?
- Did alerts fire early enough before retention expiry?
- How severely were user-facing SLOs impacted?

## 66. Minimum Dashboard for Command and Query Sides

```text
# Command side
command_attempts_total
command_applied_total
command_rejected_total
command_unknown_outcome_total
command_latency_p95_p99
write_conflicts_total
transaction_abort_total
outbox_records_pending
outbox_oldest_record_age_seconds

# Event transport
events_published_total
events_publish_failed_total
broker_lag_by_partition
event_delivery_retries_total
dead_letter_events_total

# Projection
projection_events_applied_total
projection_duplicates_suppressed_total
projection_gaps_detected_total
projection_apply_failures_total
projection_oldest_unapplied_age_seconds
projection_source_revision_lag
projection_missing_keys
projection_content_mismatches
projection_deleted_record_mismatches

# Query side
query_latency_p95_p99
query_error_rate
query_fallback_to_source_total
query_scatter_shard_count
query_cache_hit_rate
query_stale_response_count
query_min_revision_wait_duration
```

Metric names are illustrative. Never use raw `orderId` or customer IDs as unbounded-cardinality labels; use operation classes, tenant tiers, projections, and bounded region labels.

## 67. SLAs/SLOs Should Be Separated by Side

Illustrative targets:

| SLO | Command side | Query side |
| --- | --- | --- |
| p99 latency | Pay command under 300 ms when authority is healthy | Order list under 120 ms |
| Availability | Never confirm falsely on quorum loss | May degrade/serve cache if permitted |
| Data correctness | No duplicate charges/reservations | No cross-tenant leaks, no resurrected deletes |
| Freshness | Commit response reflects authority | 99.9% of events visible within 5 seconds |
| Recovery | Unknown outcomes reconciled | Rebuilds/replays fit recovery budget |
| Capacity | Write throughput within SLO | Read throughput and scatter budgets met |

A query side with 99.99% HTTP success that regularly returns deleted records **fails correctness**, regardless of a low p99.

SLOs must include **freshness and correctness**, not merely HTTP 2xx rates.

## 68. Benchmarking One Model vs. Multiple Read Projections

An experiment:

```text
Dataset:
    50 million orders.
    20,000 customers.
    1% of customers generate 40% of queries.

Operations:
    30% GET by orderId
    30% LIST by customer
    20% SEARCH by keyword
    10% UPDATE status
    10% DAILY AGGREGATE
```

Compare:

**Model A:** one collection with indexes.

**Model B:** authoritative `orders` + `orders_by_customer` + search + daily aggregate.

Measure:

- p95/p99 per operation.
- Write p99 and write amplification.
- Index/disk/network consumption.
- CPU/cache pressure and query fan-out.
- Projection lag p50/p95/p99.
- Rebuild duration and peak headroom.
- Count/hash/revision mismatches.
- Behavior during failovers and consumer outages.
- Operational and deployment costs.

An architecture is not better simply because GETs are 30% faster; evaluate added write costs, freshness, and recovery.

## 69. Behavior-Driven Testing: Commands and Reads Differ

A test matrix:

| Scenario | Expected command behavior | Expected read behavior |
| --- | --- | --- |
| Successful order creation | One authoritative order | Order list converges within freshness SLO |
| Payment timeout after commit | `operationId` resolves `APPLIED` | Projection does not emit duplicate effects |
| Version conflict | Command `REJECTED`/`REVALIDATE` | Uncommitted events never apply |
| Projector crash | Source stays accurate | Stale view alerts, replays after restart |
| Event redelivered | No new command created | Projection remains idempotent |
| Out-of-order event | Source version unchanged | Revision does not regress |
| Delete after snapshot | Source marker accurate | Read model never resurrects item |
| CDC gap | Source untouched | Gap detected, rebuilt/repaired |
| Schema change | Source validation holds | Consumer supports version/migration |
| Read model outage | Commands proceed within capacity | Query falls back/degrades per contract |
| Node failover | No stale authority writes | Query freshness/RYW holds guarantees |
| Tenant permission revoked | Authority enforces denial | Search/cache do not leak stale unauthorized data |
| Hot customer | Write model stays uncontended by lists | Read model bucketing/throughput suffices |
| Full rebuild | Source continues serving | v2 catches up then cuts over safely |

## 70. Case Study: Slow Order Lists at Scale

### Context

```text
Write source: orders_by_id
Primary lookup: (tenantId, orderId)
Dataset: 100 million orders
GET order by ID: 10 ms p99
LIST customer orders: 600 ms p99
```

Numbers are illustrative. The `LIST` query must scan or hit broad index ranges under the current schema; adding more indexes raises write CPU substantially.

### Proposed solution

Build a read model:

```text
orders_by_customer_month
    partition = (tenantId, customerId, month)
    sort = (createdAt DESC, orderId)
```

Pipeline:

```text
OrderCreated/Updated/Deleted events
   -> Projector
   -> Conditional upsert/delete read model
```

### Questions to verify

1. Can a single month hold too many orders for one customer?
2. How will queries spanning multiple months paginate?
3. Do status changes update the card properly?
4. Do deletes remove cards and block late replays?
5. Is read-your-writes needed right after checkout?
6. How high does event queue lag grow during flash sales?
7. Can the projector backfill 100 million orders within budget?
8. What are the added index and storage costs?
9. Does query p99 genuinely improve under skewed traffic?
10. Is manual reconciliation supported if the read model drifts?

### Design takeaway

If the read model speeds up `LIST` yet synchronous updates push source commit latency past SLO, adopt **asynchronous outbox/CDC**. For screens needing immediate post-create visibility, use the authoritative receipt or min-revision routing.

## 71. Case Study: Revenue Analytics Bottlenecking the Write Database

### Context

Report query:

```text
SELECT SUM(total)
FROM all paid orders
GROUP BY businessDay, storeId;
```

In NoSQL, running large scans every 10 seconds competes for disk and CPU with payment writes.

### Design

Source: authoritative payment/ledger events.

Projection:

```text
revenue_by_store_day
    key=(tenantId, storeId, businessDay)
    paidMinor
    refundedMinor
    netMinor
    sourceWatermark
```

Operations:

- Compute strictly from committed business events.
- Deduplicate by payment/operation ID.
- Shard contributions if a single aggregate key grows hot.
- Support recomputation from the ledger.
- Display the watermark alongside figures.
- Track refunds and chargebacks via dedicated events.
- Reconcile source vs. projection periodically.

### Dangerous mistake

Never compute `paidMinor` by counting all orders with `status=PAID` when the domain includes partial captures, refunds, or duplicate status events without formal revenue semantics.

## 72. Case Study: Product Search and Final Inventory

A storefront uses a search index for:

```text
Search "headphones"
Filter price, color, brand
```

The read model holds:

```text
productId, title, keywords, attributes, displayPrice
```

Yet search documents can trail the inventory source by a few seconds. A product may look "in stock" even though the last unit just sold.

Flow:

1. Search index returns candidate listings.
2. UI shows appropriate freshness/warnings if needed.
3. At checkout, call the **inventory authority**.
4. Use conditional reservation and idempotency to confirm.
5. If out of stock, return a clear business rejection.
6. Events update the read model afterward.

**Never treat a search index as the authority for selling the last unit of stock.**

## 73. Case Study: Customer Name Changes Across Many Orders

A read model denormalizes `customerDisplayName` so the UI avoids joins.

A user changes their name:

```text
Customer profile revision 9: "Minh"
Customer profile revision 10: "Minh Anh"
```

Two valid semantics exist:

**Snapshot semantics:** order cards show the buyer's name at the time of purchase. Older orders stay unchanged.

**Current-profile semantics:** every order card shows the current name. Updates/backfills are required, carrying high fan-out costs.

You cannot decide purely from "data is duplicated." Business requirements determine whether updating old orders is right or wrong.

For privacy erasure requests, both models still must respect retention and privacy obligations.

## 74. Diagnosing a Stale Dashboard When the Source Is Correct

An incident:

```text
Order service:
    Order O-501 = PAID, rev18.

Customer list:
    Order O-501 = PENDING, rev17.

Revenue dashboard:
    Missing O-501 contribution.

Search:
    O-501 missing.
```

Never run:

```text
UPDATE order SET status=PENDING
```

to "make everything match."

Proper procedure:

1. Verify the source commit and operation receipts.
2. Check whether the outbox holds event `e18`.
3. Inspect publisher and broker checkpoints.
4. Inspect projector errors, lag, and dead-letter queues per view.
5. Replay or rebuild the failing projections.
6. Apply conditional versions and deduplication.
7. Reconcile keysets, revisions, and aggregate contributions.
8. Monitor until freshness SLOs recover.

**All three read models can break in three different ways**, requiring per-pipeline observability.

## 75. Choosing Between Adding an Index and Creating a Projection

A decision matrix:

| Criterion | Add index | Create read projection |
| --- | --- | --- |
| Filtering/sorting on the same entity | Usually suitable | Often overkill |
| Full-text / search relevance | Depends on DB | Dedicated search index excels |
| Multi-record aggregations | Expensive scans | Precomputed aggregate |
| Joining multiple sources | Limited / costly | Enriched view helps |
| Very tight freshness | Easier within single authority | Complex if async |
| Write amplification | Each index adds overhead | Adds pipeline and separate writes |
| Rebuilding | Rebuild index | Recompute data + replay |
| Operational complexity | Usually lower | Higher |
| Independent scaling | Usually bound by source DB | Scales independently |
| Drift risk | Usually lower inside one engine | Projection drift possible |

Measure **query plans, write overhead, p99 latency, and freshness requirements before deciding**.

## 76. Do Not Split Just to Have Microservices

An architecture:

```text
OrderWriteService
OrderReadService
Kafka
Search
Redis
Analytics
Multiple databases
```

is not inherently better when the business handles a few thousand orders and a single index solves the problem.

New costs introduced:

- Service ownership and on-call rotation.
- Versioned events and contracts.
- Distributed tracing.
- Retries and dead-letter queues.
- Backfill/replay tooling.
- Storage duplication.
- Network and operational security.
- Consumer lag alerting.
- Schema migrations.
- Integration test matrices.
- Incident runbooks.
- Data deletion propagation.

The goal is **reducing complexity per critical business requirement**, not maximizing the number of moving parts.

## 77. Read/Write Separation Design Checklist

```text
[ ] Command and query access patterns are listed.
[ ] Authoritative source for every piece of data is identified.
[ ] Write model protects invariants and idempotency.
[ ] Projections are justified by measured bottlenecks or capabilities.
[ ] Query models have keys/indexes suited to filters, sorts, pagination.
[ ] Reads needing strong/RYW consistency have dedicated paths.
[ ] Every projection has an explicit freshness SLO.
[ ] Outbox/CDC/transactional updates share proper commit boundaries.
[ ] eventId, aggregateRevision, generation, and schemaVersion are explicit.
[ ] Consumers tolerate duplicate and out-of-order events.
[ ] Delta projections include gap detection or recomputation.
[ ] Markers/tombstones prevent late replays and delete resurrection.
[ ] Snapshot+CDC backfill and rebuild protocols exist.
[ ] Reconciliation checks keys, revisions, content, and aggregates.
[ ] Circuit breakers/fallbacks avoid flooding the source.
[ ] Tenant isolation, authorization, and privacy are preserved.
[ ] Metrics track lag, mismatches, and time-to-freshness.
[ ] Write amplification, storage, and ops costs are measured.
[ ] Failovers, projector crashes, poison events, and retention expiry are tested.
[ ] Cutover and rollback plans exist for new projection versions.
```

## 78. Reference Acceptance Criteria

| ID | Criterion | Evidence |
| --- | --- | --- |
| AC-01 | Commands protect atomic invariants | Concurrent write/CAS tests |
| AC-02 | Duplicate commands produce no second effect | Stable `operationId` tests |
| AC-03 | Source+outbox never loses event intent | Crash-after-commit tests |
| AC-04 | Projectors handle duplicates safely | Redelivery tests |
| AC-05 | Stale events never overwrite newer revisions | Out-of-order tests |
| AC-06 | Delta projectors detect event gaps | Missing-sequence tests |
| AC-07 | Read models rebuild from history/source | Full rebuild tests |
| AC-08 | Backfill and CDC never drop live mutations | Concurrent-update migration tests |
| AC-09 | Deletes are never resurrected | Tombstone/late-replay tests |
| AC-10 | Query filters/sorts have efficient routing/indexes | Query-plan and load tests |
| AC-11 | Read-your-writes meets contract | Immediate post-write query tests |
| AC-12 | Stale dashboards/search are clearly surfaced | Freshness API contract tests |
| AC-13 | Projector outages do not break source correctness | Dependency isolation tests |
| AC-14 | Reconciliation catches missing/divergent keys | Keyset/revision/hash comparisons |
| AC-15 | Revenue aggregates never double-count | Duplicate payment event tests |
| AC-16 | Permission/tenant boundaries never leak | Security integration tests |
| AC-17 | User deletions reach projections within SLA | Data-lifecycle tests |
| AC-18 | Projection v2 cutover/rollback is safe | Versioned read-model migration tests |
| AC-19 | Peak write p99 stays within budget | Mixed read/write load tests |
| AC-20 | Read p99 and freshness SLOs both pass | End-to-end benchmarks |
| AC-21 | When CDC retention expires, recovery fails safely | Stream-gap tests |
| AC-22 | Dashboards and alerts cover backlog/mismatches | Observability validation |

Specific thresholds must be set per project based on traffic, retention windows, RPO/RTO, database capabilities, and business risk.

## 79. Practice Exercise 1: Choosing Models for Two Query Paths

Given an application:

```text
Write:
    update order by (tenantId, orderId)
    conditional on version.

Read:
    list last 100 orders by customer.
    filter by status.
```

Tasks:

1. Identify source identity and the write partition key.
2. Propose partition/sort keys for the read model.
3. Decide whether to bucket by month/day based on volume metrics.
4. Describe the update event when an order moves `PENDING→PAID`.
5. Define freshness SLOs and read-your-writes behavior.
6. Design reconciliation if a consumer misses an event.

Hint: target the read model by customer + time; keep CAS/invariants on the write model. When status changes, the read model must update the right key or delete/move the corresponding entry.

## 80. Practice Exercise 2: Duplicate Revenue Events

Events:

```text
e18: OrderPaid O-501 +299800
e18: OrderPaid O-501 +299800 (redelivery)
e19: OrderRefunded O-501 -100000
```

A projector computes:

```text
dailyRevenue += amount
```

Tasks:

- Design deduplication by `eventId`/`chargeId`.
- Keep refunds as distinct events.
- Ensure aggregate updates and dedup markers are atomic or provide a recomputation strategy.
- Handle `e19` arriving before `e18`.
- Verify aggregated results against the ledger.
- Distinguish business day from processing day.

Hint: do not store only `lastEventId` when multiple orders/partitions feed the same aggregate; use a properly scoped dedup mechanism.

## 81. Practice Exercise 3: Backfill Overwritten by Stale State

Timeline:

```text
T0: Backfill snapshots O-501 rev17.
T1: Event O-501 rev18 arrives.
T2: Projector writes target rev18.
T3: Backfill writes target rev17.
```

Tasks:

1. Identify the bug.
2. Design a conditional upsert.
3. Explain why non-atomic read-check-write still fails.
4. If revision 18 is a delta, what else is needed?
5. What happens if `DELETE rev19` arrives right before T3?

Hint: generation/revision guards and tombstones; deltas require gap detection.

## 82. Practice Exercise 4: Queries Requiring Strong Consistency

A checkout screen uses:

```text
Product search view:
    SKU-42 available=1

Inventory source:
    SKU-42 available=0
```

Questions:

- Can the product keep appearing in search?
- Can an order be confirmed using search data?
- What operation is required against the authoritative store?
- How should the UI inform the user when out of stock?
- When the source is unavailable, should it accept `PENDING` or fail closed?
- Which event updates the search data?

Hint: the search view aids discovery; the inventory authority protects reservations.

## 83. Practice Exercise 5: Choosing the Level of Separation

Three systems:

**A.** 50,000 records, mostly ID lookups, light load.

**B.** 100 million orders, complex list/search queries, writes need strict invariants.

**C.** 5 million events/s, real-time dashboards, append-only ingest writes.

For each system:

1. Choose a single model, added indexes, or CQRS/projections.
2. Define write and read SLOs.
3. Estimate write amplification.
4. Specify event transport and lag contracts.
5. Plan recovery/rebuilds.
6. Assess the team's operational readiness.

Hint: A likely needs no split; B has strong justification for query projections; C requires evaluating stream processing/time windows and hot aggregates rather than assuming one summary table suffices.

## 84. Practice Exercise 6: Changing Customer Data

Prompt:

```text
Source profile:
    customerId, displayName, address, version.

Read order cards:
    denormalized displayName and address.
```

Questions:

1. Which fields should be snapshotted at order placement?
2. Which fields must always show the current value?
3. If a profile is erased under a privacy request, which projections must change?
4. Can order cards be rebuilt from an old profile backup?
5. If a user changes their delivery address, must a command update the order source?
6. How do you distinguish changing display data from the shipping address locked at checkout?

Hint: business semantics dictate how to denormalize; you cannot blindly propagate the newest field everywhere.

## 85. Step-by-Step Runbook for Deploying CQRS/Projections

### Phase 1 — Prove the need

1. Gather query inventory, p99 latencies, scan/fan-out counts, and write overhead.
2. Classify strong vs. eventual reads.
3. Define invariants and command authority.
4. Set throughput, freshness, correctness, and cost targets.
5. Compare adding indexes against introducing read projections.

### Phase 2 — Design

6. Pick primary keys and write atomic boundaries.
7. Pick read-model keys, sorting, pagination, and indexes.
8. Define `eventId`, revision, generation, and schema versions.
9. Choose transactional outbox, CDC, or synchronous transactions.
10. Design idempotency, out-of-order handling, and gap handling.
11. Define privacy/deletion and authorization contracts.

### Phase 3 — Build

12. Provision the dedicated target read model.
13. Configure durable event publishing and checkpoints.
14. Implement projectors with conditional apply.
15. Implement query services with explicit freshness handling.
16. Implement metrics, backlog alerts, and reconciliation.
17. Build backfill/rebuild workflows and the snapshot+CDC protocol.

### Phase 4 — Test

18. Run representative load and hot-key scenarios.
19. Inject broker failures, projector crashes, and stale events.
20. Compare source-to-target keys, revisions, and content.
21. Test deletes, TTLs, duplicates, and schema changes.
22. Verify strong requests never depend on stale projections.
23. Rehearse cutover, rollback, and source-fallback capacity.

### Phase 5 — Deploy

24. Backfill v2, replay the change stream, and catch up.
25. Shadow-query to compare results and latency.
26. Canary reads on controlled tenants/traffic.
27. Keep write authority unchanged during this phase.
28. Cut over query routing once SLO and correctness gates pass.
29. Observe across load, compaction, and failover cycles.
30. Retire the old read model after rollback/retention windows close.

## Conclusion

**Separating write and read models** is a valuable pattern when **the write side must protect invariants, concurrency, and accurate commits**, while **the read side requires diverse queries, search, sorting, aggregations, and independent scaling**. CQRS clarifies these responsibilities: read models optimize access patterns, while the write model acts as the **source of truth** for business decisions.

Yet separating models does not solve consistency by itself. Asynchronous projections require **reliable outbox/CDC, `eventId` and revisions, idempotent application, out-of-order handling, backfill/replay, deletes/tombstones, schema evolution, lag metrics, and periodic reconciliation**. Critical paths such as reservations, inventory confirmation, or payments must continue using **authoritative reads and conditional writes or transactions** per contract. Read-your-writes and freshness must be explicitly engineered so the UI never mistakes stale data for confirmed state.

Choose the right degree of separation: **one model with indexes** if it already meets demand; **a few read tables** when query patterns diverge; **specialized projections or search/analytics stores** when load and features genuinely demand them. The ultimate goal is not accumulating databases or event buses, but **keeping business data accurate, serving fast queries within promised freshness, and detecting and recovering from any divergence between the two sides**.
